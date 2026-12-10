import json
import tempfile
import unittest
from pathlib import Path

from icloud_ai_todo.config import Config
from icloud_ai_todo.global_view import global_items, item_title
from icloud_ai_todo.remctl import Reminder
from icloud_ai_todo.sync import Syncer


class FakeRemCTL:
    def __init__(self):
        self.lists = {}
        self.seq = 500

    def ensure_list(self, name):
        self.lists.setdefault(name, [])

    def show_list(self, name, include_completed=False):
        return [r for r in self.lists.get(name, []) if include_completed or not r.completed]

    def add(self, title, list_name, notes="", due=None, alarm=None):
        self.seq += 1
        row = Reminder(id=str(self.seq), title=title, notes=notes, due=str(due or ""))
        self.lists.setdefault(list_name, []).append(row)
        return row

    def edit(self, reminder_id, title=None, notes=None, due=None, alarm=None):
        for rows in self.lists.values():
            for row in rows:
                if row.id == str(reminder_id):
                    if title is not None:
                        row.title = title
                    if notes is not None:
                        row.notes = notes
                    if due is not None:
                        row.due = due

    def delete(self, reminder_id):
        for name, rows in self.lists.items():
            self.lists[name] = [r for r in rows if r.id != str(reminder_id)]

    def mark_done(self, reminder_id):
        for rows in self.lists.values():
            for row in rows:
                if row.id == str(reminder_id):
                    row.completed = True

    def mark_undone(self, reminder_id):
        for rows in self.lists.values():
            for row in rows:
                if row.id == str(reminder_id):
                    row.completed = False


class GlobalViewTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.config = Config(
            project_root=self.root,
            tasks_file=self.root / "tasks.json",
            tag="master",
            board_list="Board",
            remctl_bin="remctl",
            include_done=False,
            pull_enabled=False,
            notify_enabled=False,
            global_enabled=True,
            global_list="Today",
            global_projects=[str(self.root / "proj-a"), str(self.root / "proj-b")],
        )
        for name in ("proj-a", "proj-b"):
            p = self.root / name / ".taskmaster" / "tasks"
            p.mkdir(parents=True)
            (p / "tasks.json").write_text(json.dumps({"master": {"tasks": []}}), encoding="utf-8")
        self.config.tasks_file.write_text(json.dumps({"master": {"tasks": []}}), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, project, tasks):
        p = self.root / project / ".taskmaster" / "tasks" / "tasks.json"
        p.write_text(json.dumps({"master": {"tasks": tasks}}), encoding="utf-8")

    def test_collects_and_sorts_active_tasks(self):
        self.write("proj-a", [{"id": 1, "title": "Low", "status": "pending", "priority": "low"}])
        self.write("proj-b", [{"id": 2, "title": "High", "status": "in-progress", "priority": "high"}])
        items = global_items(self.config.global_projects, "master")
        self.assertEqual([item_title(p, t) for p, t, _ in items], ["proj-b: High", "proj-a: Low"])

    def test_sync_writes_global_list_once(self):
        self.write("proj-a", [{"id": 1, "title": "One", "status": "pending", "priority": "medium"}])
        remctl = FakeRemCTL()
        Syncer(self.config, remctl).sync()
        Syncer(self.config, remctl).sync()
        self.assertEqual([r.title for r in remctl.lists["Today"]], ["proj-a: One"])

    def test_manually_checked_global_item_is_left_alone(self):
        self.write("proj-a", [{"id": 1, "title": "One", "status": "pending", "priority": "medium"}])
        remctl = FakeRemCTL()
        remctl.ensure_list("Today")
        row = remctl.add("proj-a: One", "Today")
        remctl.mark_done(row.id)
        Syncer(self.config, remctl).sync()
        self.assertTrue(remctl.lists["Today"][0].completed)
        self.assertEqual(len(remctl.lists["Today"]), 1)


if __name__ == "__main__":
    unittest.main()
