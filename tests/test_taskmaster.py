import json
import tempfile
import unittest
from pathlib import Path

from icloud_ai_todo.taskmaster import attach_reminder, read_tasks_file, write_tasks_file
from icloud_ai_todo.notes import task_notes
from icloud_ai_todo.taskmaster import task_from_raw


class TaskMasterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "tasks.json"
        self.data = {
            "master": {
                "tasks": [
                    {"id": 1, "title": "Alpha", "status": "pending", "priority": "high"},
                    {"id": "2", "title": "Beta", "status": "in-progress", "priority": "low"},
                ]
            }
        }
        self.path.write_text(json.dumps(self.data), encoding="utf-8")

    def tearDown(self):
        self.tmp.cleanup()

    def test_ids_normalized_to_strings(self):
        _, tasks = read_tasks_file(self.path, "master")
        self.assertEqual([t.id for t in tasks], ["1", "2"])

    def test_attach_and_roundtrip_reminder_field(self):
        data, _ = read_tasks_file(self.path, "master")
        self.assertTrue(attach_reminder(data, "master", "1", {"id": 42, "list": "Agent Board"}))
        write_tasks_file(self.path, data)
        reread, tasks = read_tasks_file(self.path, "master")
        self.assertEqual(tasks[0].reminder["id"], 42)
        self.assertEqual(reread["master"]["tasks"][0]["reminder"]["list"], "Agent Board")

    def test_notes_locale(self):
        zh = task_from_raw({"id": 1, "title": "中文任务", "status": "in-progress", "priority": "high"})
        en = task_from_raw({"id": 2, "title": "English task", "status": "in-progress", "priority": "high"})
        self.assertEqual(task_notes(zh), "进行中")
        self.assertEqual(task_notes(en), "in-progress")

    def test_compact_notes_are_one_line(self):
        task = task_from_raw({"id": 1, "title": "中文任务", "status": "in-progress", "priority": "high"})
        self.assertEqual(len(task_notes(task).splitlines()), 1)


if __name__ == "__main__":
    unittest.main()
