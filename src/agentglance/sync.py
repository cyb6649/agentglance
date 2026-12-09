from __future__ import annotations

from datetime import datetime
from typing import Iterable

from .config import Config
from .due import alert_time, alarm_arg, due_arg, suggested_due
from .log import Logger, NULL_LOGGER
from .models import Task, is_done
from .notes import task_notes
from .remctl import RemCTL, Reminder
from .taskmaster import attach_reminder, read_tasks_file, write_tasks_file


class Syncer:
    def __init__(self, config: Config, remctl: RemCTL, logger: Logger | None = None):
        self.config = config
        self.remctl = remctl
        self.log = logger or NULL_LOGGER

    def sync(self) -> dict[str, int]:
        data, tasks = read_tasks_file(self.config.tasks_file, self.config.tag)
        by_id = {r.id: r for r in self.remctl.show_list(self.config.board_list, include_completed=True) if r.id}

        stats = {"created": 0, "updated": 0, "completed": 0}
        done_titles: list[str] = []

        # A task that just became done is marked completed once, then drops out.
        for task in tasks:
            if not is_done(task.status):
                continue
            reminder = self._find_reminder(task, by_id)
            previous_status = str((task.reminder or {}).get("last_status") or "")
            if reminder is not None and previous_status and previous_status != task.status and not reminder.completed:
                self.remctl.mark_done(reminder.id)
                stats["completed"] += 1
                done_titles.append(task.title)

        visible = tasks if self.config.include_done else [t for t in tasks if not is_done(t.status)]
        self.remctl.ensure_list(self.config.board_list)

        board = self.remctl.show_list(self.config.board_list, include_completed=True)
        by_id = {r.id: r for r in board if r.id}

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
                    stats["completed"] += 1
                    done_titles.append(task.title)
            else:
                if reminder.title != title or reminder.notes != notes:
                    self.remctl.edit(reminder.id, title=title, notes=notes, due=due, alarm="15m")
                    stats["updated"] += 1
                if reminder.completed and not is_done(task.status):
                    self.remctl.mark_undone(reminder.id)
                if not reminder.completed and is_done(task.status):
                    self.remctl.mark_done(reminder.id)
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
        return stats

    def _notify(self, done_titles: list[str], tasks: list[Task]) -> None:
        """Ring once when a batch finishes; drop the previous ring first."""
        if self.config.notify_list == self.config.board_list:
            return
        try:
            self.remctl.ensure_list(self.config.notify_list)
            for old in self.remctl.show_list(self.config.notify_list, include_completed=True):
                if old.id:
                    self.remctl.delete(old.id)

            count = len(done_titles)
            project_done = bool(tasks) and all(is_done(t.status) for t in tasks)
            if count == 0 or (count < self.config.notify_min_done and not project_done):
                return

            when = alert_time()
            title = f"项目完成 · {count} 个任务" if project_done else f"本轮完成 {count} 个任务"
            self.remctl.add(
                title,
                self.config.notify_list,
                notes="\n".join(done_titles[:10]),
                due=due_arg(when),
                alarm=alarm_arg(when),
            )
        except Exception as exc:  # notifications must never break the sync
            self.log.log("warn", "notify failed", error=str(exc))

    def _find_reminder(self, task: Task, by_id: dict[str, Reminder]) -> Reminder | None:
        reminder_id = str((task.reminder or {}).get("id") or "")
        return by_id.get(reminder_id) if reminder_id else None
