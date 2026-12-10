import json
import tempfile
import unittest
from datetime import datetime
from pathlib import Path

from icloud_ai_todo.config import Config
from icloud_ai_todo.due import alert_time
from icloud_ai_todo.remctl import Reminder
from icloud_ai_todo.sync import Syncer


class FakeRemCTL:
    def __init__(self):
        self.lists = {}
        self.seq = 100

    def ensure_list(self, name):
        self.lists.setdefault(name, [])

    def show_list(self, name, include_completed=False):
        rows = self.lists.get(name, [])
        return [r for r in rows if include_completed or not r.completed]

    def add(self, title, list_name, notes="", due=None, alarm=None):
        self.seq += 1
        row = Reminder(id=str(self.seq), title=title, notes=notes, due=str(due or ""))
        self.lists.setdefault(list_name, []).append(row)
        return row

    def edit(self, reminder_id, title=None, notes=None, due=None, alarm=None):
        pass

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


class NotifyTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.tasks_file = Path(self.tmp.name) / "tasks.json"
        self.config = Config(
            project_root=Path(self.tmp.name),
            tasks_file=self.tasks_file,
            tag="master",
            board_list="Board",
            remctl_bin="remctl",
            include_done=False,
            notify_enabled=True,
            notify_list="iCloud AI Todo",
            notify_min_done=2,
        )
        self.remctl = FakeRemCTL()

    def tearDown(self):
        self.tmp.cleanup()

    def write_tasks(self, tasks):
        self.tasks_file.write_text(json.dumps({"master": {"tasks": tasks}}), encoding="utf-8")

    def set_status(self, ids, status):
        data = json.loads(self.tasks_file.read_text(encoding="utf-8"))
        for task in data["master"]["tasks"]:
            if task["id"] in ids:
                task["status"] = status
        self.tasks_file.write_text(json.dumps(data), encoding="utf-8")

    def test_two_done_in_one_run_notify_once(self):
        self.write_tasks([
            {"id": 1, "title": "Alpha", "status": "pending"},
            {"id": 2, "title": "Beta", "status": "pending"},
        ])
        Syncer(self.config, self.remctl).sync()
        self.set_status([1, 2], "done")
        Syncer(self.config, self.remctl).sync()

        alerts = self.remctl.lists["iCloud AI Todo"]
        self.assertEqual(len(alerts), 1)
        self.assertIn("2", alerts[0].title)
        self.assertIn("Alpha", alerts[0].notes)

    def test_chinese_tasks_get_chinese_alert(self):
        self.write_tasks([{"id": 1, "title": "写完文档", "status": "pending"}])
        Syncer(self.config, self.remctl).sync()
        self.set_status([1], "done")
        Syncer(self.config, self.remctl).sync()
        titles = [r.title for r in self.remctl.lists["iCloud AI Todo"]]
        self.assertTrue(any("项目完成" in t for t in titles), titles)

    def test_alert_survives_a_sync_before_its_alarm(self):
        self.write_tasks([
            {"id": 1, "title": "Alpha", "status": "pending"},
            {"id": 2, "title": "Beta", "status": "pending"},
        ])
        Syncer(self.config, self.remctl).sync()
        self.set_status([1, 2], "done")
        Syncer(self.config, self.remctl).sync()
        Syncer(self.config, self.remctl).sync()

        alerts = [r for r in self.remctl.lists["iCloud AI Todo"] if r.title.startswith("Done") or r.title.startswith("Project")]
        self.assertEqual(len(alerts), 1)

    def test_single_done_stays_quiet(self):
        self.write_tasks([
            {"id": 1, "title": "Alpha", "status": "pending"},
            {"id": 2, "title": "Beta", "status": "pending"},
        ])
        Syncer(self.config, self.remctl).sync()
        self.set_status([1], "done")
        Syncer(self.config, self.remctl).sync()
        self.assertEqual(self.remctl.lists.get("iCloud AI Todo"), [])

    def test_project_done_notifies_even_for_one_task(self):
        self.write_tasks([{"id": 1, "title": "Only", "status": "pending"}])
        Syncer(self.config, self.remctl).sync()
        self.set_status([1], "done")
        Syncer(self.config, self.remctl).sync()
        alerts = self.remctl.lists["iCloud AI Todo"]
        self.assertEqual(len(alerts), 1)
        self.assertIn("Project finished", alerts[0].title)

    def test_previous_alert_is_removed_on_next_sync(self):
        self.remctl.lists.setdefault("iCloud AI Todo", []).append(Reminder(id="999", title="给猫喂药"))
        self.write_tasks([
            {"id": 1, "title": "Alpha", "status": "pending"},
            {"id": 2, "title": "Beta", "status": "pending"},
        ])
        Syncer(self.config, self.remctl).sync()
        self.set_status([1, 2], "done")
        Syncer(self.config, self.remctl).sync()
        alerts = [r for r in self.remctl.lists["iCloud AI Todo"] if r.title != "给猫喂药"]
        self.assertEqual(len(alerts), 1)
        alerts[0].due = "2020-01-01T00:00"
        Syncer(self.config, self.remctl).sync()
        self.assertEqual([r.title for r in self.remctl.lists["iCloud AI Todo"]], ["给猫喂药"])


class AlertTimeTest(unittest.TestCase):
    def test_daytime_rings_a_minute_later(self):
        now = datetime(2026, 12, 9, 15, 30, tzinfo=None)
        self.assertEqual(alert_time(now).strftime("%H:%M"), "15:31")

    def test_night_waits_for_morning(self):
        now = datetime(2026, 12, 9, 2, 10, tzinfo=None)
        self.assertEqual(alert_time(now).strftime("%Y-%m-%d %H:%M"), "2026-12-09 09:00")
        late = datetime(2026, 12, 9, 23, 40, tzinfo=None)
        self.assertEqual(alert_time(late).strftime("%Y-%m-%d %H:%M"), "2026-12-10 09:00")


if __name__ == "__main__":
    unittest.main()
