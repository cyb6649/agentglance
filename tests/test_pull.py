import json
import tempfile
import unittest
from pathlib import Path

from icloud_ai_todo.config import Config
from icloud_ai_todo.remctl import Reminder
from icloud_ai_todo.sync import Syncer


class FakeRemCTL:
    def __init__(self):
        self.lists = {}
        self.seq = 500

    def ensure_list(self, name):
        self.lists.setdefault(name, [])

    def show_list(self, name, include_completed=False):
        # real remctl show/export omit notes; only info returns them
        rows = self.lists.get(name, [])
        return [
            Reminder(id=r.id, title=r.title, completed=r.completed, due=r.due)
            for r in rows
            if include_completed or not r.completed
        ]

    def get(self, reminder_id):
        for rows in self.lists.values():
            for row in rows:
                if row.id == str(reminder_id):
                    return row
        raise AssertionError(reminder_id)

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

    def delete(self, reminder_id):
        for name, rows in self.lists.items():
            self.lists[name] = [r for r in rows if r.id != str(reminder_id)]


class PullTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tasks_file = Path(self.tmp.name) / "tasks.json"
        self.tasks_file.write_text(json.dumps({"master": {"tasks": [], "metadata": {"taskCount": 0}}}), encoding="utf-8")
        self.config = Config(
            project_root=Path(self.tmp.name),
            tasks_file=self.tasks_file,
            tag="master",
            board_list="Board",
            remctl_bin="remctl",
            include_done=False,
            pull_enabled=True,
            notify_enabled=False,
        )
        self.remctl = FakeRemCTL()
        self.remctl.ensure_list("Board")

    def tearDown(self):
        self.tmp.cleanup()

    def tasks(self):
        return json.loads(self.tasks_file.read_text(encoding="utf-8"))["master"]["tasks"]

    def test_reminder_added_by_user_becomes_task(self):
        self.remctl.add("Pick a name", "Board", notes="something short")
        syncer = Syncer(self.config, self.remctl)
        stats = syncer.sync()
        self.assertEqual(stats["pulled"], 1)
        self.assertEqual(syncer.last_pulled, ["Pick a name"])

        tasks = self.tasks()
        self.assertEqual(len(tasks), 1)
        self.assertEqual(tasks[0]["title"], "Pick a name")
        self.assertEqual(tasks[0]["description"], "something short")
        self.assertEqual(tasks[0]["status"], "pending")
        self.assertEqual(len(self.remctl.lists["Board"]), 1)

    def test_second_sync_does_not_duplicate(self):
        self.remctl.add("Only once", "Board")
        Syncer(self.config, self.remctl).sync()
        Syncer(self.config, self.remctl).sync()

        self.assertEqual(len(self.tasks()), 1)
        self.assertEqual(len(self.remctl.lists["Board"]), 1)

    def test_completed_reminder_is_ignored(self):
        row = self.remctl.add("Already done", "Board")
        self.remctl.mark_done(row.id)
        Syncer(self.config, self.remctl).sync()
        self.assertEqual(self.tasks(), [])

    def test_same_title_links_instead_of_duplicating(self):
        self.tasks_file.write_text(json.dumps({"master": {"tasks": [
            {"id": 1, "title": "Write docs", "status": "pending", "priority": "medium"}
        ]}}), encoding="utf-8")
        self.remctl.add("Write docs", "Board")
        Syncer(self.config, self.remctl).sync()

        self.assertEqual(len(self.tasks()), 1)
        self.assertIn("reminder", self.tasks()[0])
        self.assertEqual(len(self.remctl.lists["Board"]), 1)


if __name__ == "__main__":
    unittest.main()
