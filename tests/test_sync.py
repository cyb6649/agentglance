import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock

from icloud_ai_todo.config import Config
from icloud_ai_todo.remctl import Reminder
from icloud_ai_todo.sync import Syncer


class FakeRemCTL:
    def __init__(self):
        self.reminders = {}
        self.next_id = 100
        self.done_calls = []

    def ensure_list(self, name):
        pass

    def show_list(self, name, include_completed=False):
        return list(self.reminders.values())

    def add(self, title, list_name, notes="", due=None, alarm=None):
        rid = str(self.next_id)
        self.next_id += 1
        reminder = Reminder(id=rid, title=title, notes=notes, completed=False)
        self.reminders[rid] = reminder
        return reminder

    def edit(self, reminder_id, title=None, notes=None, due=None, alarm=None):
        self.edit_calls = getattr(self, "edit_calls", 0) + 1
        r = self.reminders[str(reminder_id)]
        if title is not None:
            r.title = title
        if notes is not None:
            r.notes = notes

    def mark_done(self, reminder_id):
        self.reminders[str(reminder_id)].completed = True
        self.done_calls.append(str(reminder_id))

    def mark_undone(self, reminder_id):
        self.reminders[str(reminder_id)].completed = False


class SyncerTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tasks_file = Path(self.tmp.name) / "tasks.json"
        self.tasks_file.write_text(json.dumps({
            "master": {"tasks": [
                {"id": 1, "title": "Alpha", "status": "pending", "priority": "high"},
                {"id": 2, "title": "Beta", "status": "pending", "priority": "medium"},
            ]}
        }), encoding="utf-8")
        self.config = Config(
            project_root=Path(self.tmp.name),
            tasks_file=self.tasks_file,
            tag="master",
            board_list="Agent Board",
            remctl_bin="remctl",
            include_done=False,
        )
        self.remctl = FakeRemCTL()

    def tearDown(self):
        self.tmp.cleanup()

    def test_two_syncs_are_idempotent(self):
        first = Syncer(self.config, self.remctl).sync()
        second = Syncer(self.config, self.remctl).sync()
        self.assertEqual(first["created"], 2)
        self.assertEqual(second["created"], 0)
        self.assertEqual(len(self.remctl.reminders), 2)

    def test_done_is_marked_once_then_dropped(self):
        Syncer(self.config, self.remctl).sync()
        data = json.loads(self.tasks_file.read_text())
        data["master"]["tasks"][0]["status"] = "done"
        self.tasks_file.write_text(json.dumps(data), encoding="utf-8")
        stats = Syncer(self.config, self.remctl).sync()
        self.assertEqual(stats["completed"], 1)
        self.assertEqual(len(self.remctl.done_calls), 1)
        self.assertTrue(self.remctl.reminders["100"].completed)
        stats2 = Syncer(self.config, self.remctl).sync()
        self.assertEqual(stats2["created"], 0)
        self.assertEqual(len(self.remctl.done_calls), 1)

    def test_repeated_sync_does_not_rearm_alarm(self):
        Syncer(self.config, self.remctl).sync()
        self.remctl.edit_calls = 0
        Syncer(self.config, self.remctl).sync()
        self.assertEqual(getattr(self.remctl, "edit_calls", 0), 0)


if __name__ == "__main__":
    unittest.main()
