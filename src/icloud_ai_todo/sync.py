from __future__ import annotations

import re
from datetime import datetime

from .config import Config
from .due import alert_time, alarm_arg, due_arg, suggested_due
from .global_view import global_items, item_notes, item_title
from .log import Logger, NULL_LOGGER
from .models import Task, detect_locale, is_done
from .notes import task_notes
from .remctl import RemCTL, RemCTLError, Reminder
from .taskmaster import attach_reminder, read_tasks_file, task_from_raw, write_tasks_file

ALERT_RE = re.compile(
    r"^(本轮完成 \d+ 个任务|项目完成 · \d+ 个任务|Done: \d+ tasks|Project finished · \d+ tasks)$"
)


class Syncer:
    def __init__(self, config: Config, remctl: RemCTL, logger: Logger | None = None):
        self.config = config
        self.remctl = remctl
        self.log = logger or NULL_LOGGER
        self.last_pulled: list[str] = []

    def sync(self) -> dict[str, int]:
        data, tasks = read_tasks_file(self.config.tasks_file, self.config.tag)
        self.remctl.ensure_list(self.config.board_list)
        by_id = {r.id: r for r in self.remctl.show_list(self.config.board_list, include_completed=True) if r.id}

        stats = {"created": 0, "updated": 0, "completed": 0, "pulled": 0}
        done_titles: list[str] = []
        self.last_pulled = []
        if self.config.pull_enabled:
            tasks, pulled = self._pull(data, tasks, by_id)
            stats["pulled"] = len(pulled)
            self.last_pulled = pulled

        # A task that just became done is marked completed once, then drops out.
        for task in tasks:
            if not is_done(task.status):
                continue
            reminder = self._find_reminder(task, by_id)
            previous_status = str((task.reminder or {}).get("last_status") or "")
            if reminder is not None and previous_status and previous_status != task.status and not reminder.completed:
                self.remctl.mark_done(reminder.id)
                reminder.completed = True
                stats["completed"] += 1
                done_titles.append(task.title)

        visible = tasks if self.config.include_done else [t for t in tasks if not is_done(t.status)]

        for task in visible:
            reminder = self._find_reminder(task, by_id)
            title = task.title
            notes = task_notes(task)
            due = str((task.reminder or {}).get("due_at") or "") or due_arg(suggested_due(task))

            if reminder is None:
                reminder = self.remctl.add(
                    title,
                    self.config.board_list,
                    notes=notes,
                    due=due,
                    alarm="15m",
                )
                stats["created"] += 1
                if is_done(task.status):
                    self.remctl.mark_done(reminder.id)
                    reminder.completed = True
                    stats["completed"] += 1
                    done_titles.append(task.title)
            else:
                # show --json omits notes; comparing them re-arms the alarm every sync.
                if reminder.title != title:
                    self.remctl.edit(reminder.id, title=title, notes=notes, due=due, alarm="15m")
                    stats["updated"] += 1
                if reminder.completed and not is_done(task.status):
                    self.remctl.mark_undone(reminder.id)
                if not reminder.completed and is_done(task.status):
                    self.remctl.mark_done(reminder.id)
                    reminder.completed = True
                    stats["completed"] += 1
                    done_titles.append(task.title)

            reminder_data = {
                "list": self.config.board_list,
                "id": reminder.id,
                "synced_at": datetime.now().astimezone().isoformat(timespec="seconds"),
                "last_status": task.status,
                "due_at": due,
            }
            attach_reminder(data, self.config.tag, task.id, reminder_data)

        write_tasks_file(self.config.tasks_file, data)
        self.log.log("info", "sync finished", **stats)
        if self.config.notify_enabled:
            self._notify(done_titles, tasks)
        if self.config.global_enabled:
            self._sync_global()
        return stats

    def _sync_global(self) -> None:
        """Read-only daily list across configured projects."""
        try:
            self.remctl.ensure_list(self.config.global_list)
            wanted = {
                item_title(project, task): (item_notes(project, task), due)
                for project, task, due in global_items(self.config.global_projects or [], self.config.tag)
            }
            current = {r.title: r for r in self.remctl.show_list(self.config.global_list, include_completed=True) if r.title}
            for title, reminder in current.items():
                if title not in wanted and not reminder.completed:
                    self.remctl.delete(reminder.id)
            for title, (notes, due) in wanted.items():
                reminder = current.get(title)
                if reminder is None:
                    self.remctl.add(title, self.config.global_list, notes=notes, due=due, alarm="15m")
                elif not reminder.completed and reminder.due != due:
                    self.remctl.edit(reminder.id, notes=notes, due=due, alarm="15m")
        except Exception as exc:
            self.log.log("warn", "global view failed", error=str(exc))

    def _pull(self, data: dict, tasks: list[Task], board: dict[str, Reminder]) -> tuple[list[Task], list[str]]:
        """Turn reminders the user added to the board into tasks."""
        context = data.setdefault(self.config.tag, {})
        raw_tasks = context.setdefault("tasks", [])
        linked = {str((t.reminder or {}).get("id") or "") for t in tasks}
        unlinked = {t.title: t for t in tasks if not str((t.reminder or {}).get("id") or "")}
        next_id = max([int(t.id) for t in tasks if str(t.id).isdigit()] or [0]) + 1
        stamp = datetime.now().astimezone().isoformat(timespec="seconds")
        pulled: list[str] = []

        for reminder in board.values():
            rid = str(reminder.id or "")
            if not rid or rid in linked or reminder.completed or not reminder.title.strip():
                continue
            existing = unlinked.pop(reminder.title, None)
            if existing is None:
                try:
                    notes = self.remctl.get(rid).notes
                except RemCTLError:
                    notes = reminder.notes
                raw = {
                    "id": str(next_id),
                    "title": reminder.title,
                    "description": notes,
                    "details": "",
                    "testStrategy": "",
                    "priority": "medium",
                    "dependencies": [],
                    "status": "pending",
                    "subtasks": [],
                }
                next_id += 1
                raw_tasks.append(raw)
                existing = task_from_raw(raw)
                tasks.append(existing)
                pulled.append(reminder.title)
            link = {"list": self.config.board_list, "id": rid, "synced_at": stamp, "last_status": existing.status}
            attach_reminder(data, self.config.tag, existing.id, link)
            existing.reminder = link
            self.log.log("info", "pulled reminder", title=reminder.title, id=rid)
        return tasks, pulled

    def _notify(self, done_titles: list[str], tasks: list[Task]) -> None:
        """Ring once when a batch finishes; drop the previous ring first."""
        if self.config.notify_list == self.config.board_list:
            return
        try:
            self.remctl.ensure_list(self.config.notify_list)
            for old in self.remctl.show_list(self.config.notify_list, include_completed=True):
                if old.id and ALERT_RE.match(old.title) and self._alert_has_rung(old.due):
                    self.remctl.delete(old.id)

            count = len(done_titles)
            project_done = bool(tasks) and all(is_done(t.status) for t in tasks)
            if count == 0 or (count < self.config.notify_min_done and not project_done):
                return

            when = alert_time()
            zh = detect_locale(" ".join(done_titles)) == "zh"
            if project_done:
                title = f"项目完成 · {count} 个任务" if zh else f"Project finished · {count} tasks"
            else:
                title = f"本轮完成 {count} 个任务" if zh else f"Done: {count} tasks"
            self.remctl.add(
                title,
                self.config.notify_list,
                notes="\n".join(done_titles[:10]),
                due=due_arg(when),
                alarm=alarm_arg(when),
            )
        except Exception as exc:  # notifications must never break the sync
            self.log.log("warn", "notify failed", error=str(exc))

    @staticmethod
    def _alert_has_rung(due: str) -> bool:
        """Keep an alert until its alarm time passed; a fast follow-up sync must not eat it."""
        if not due:
            return False
        try:
            when = datetime.fromisoformat(due.replace("Z", "+00:00"))
        except ValueError:
            return False
        if when.tzinfo is None:
            when = when.astimezone()
        return when <= datetime.now().astimezone()

    def _find_reminder(self, task: Task, by_id: dict[str, Reminder]) -> Reminder | None:
        reminder_id = str((task.reminder or {}).get("id") or "")
        return by_id.get(reminder_id) if reminder_id else None
