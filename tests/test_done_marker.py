import json
import tempfile
import unittest
from pathlib import Path

from icloud_ai_todo.done_marker import parse_done_ids
from icloud_ai_todo.taskmaster import mark_tasks_done


class DoneMarkerTest(unittest.TestCase):
    def test_parses_only_explicit_marker(self):
        self.assertEqual(parse_done_ids("I think we finished task 3.\nTASK_DONE: 3, 4"), ["3", "4"])
        self.assertEqual(parse_done_ids("任务完成了"), [])

    def test_marks_existing_unfinished_tasks_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "tasks.json"
            path.write_text(json.dumps({"master": {"tasks": [
                {"id": 1, "status": "pending"},
                {"id": 2, "status": "done"},
            ]}}), encoding="utf-8")
            changed = mark_tasks_done(path, "master", ["1", "2", "99"])
            self.assertEqual(changed, ["1"])
            tasks = json.loads(path.read_text(encoding="utf-8"))["master"]["tasks"]
            self.assertEqual([t["status"] for t in tasks], ["done", "done"])


if __name__ == "__main__":
    unittest.main()
