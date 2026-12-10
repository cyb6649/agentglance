import unittest
from datetime import datetime

from icloud_ai_todo.due import due_arg, suggested_due
from icloud_ai_todo.models import Task


def task(priority: str, complexity_text: str = "", dependencies=None) -> Task:
    return Task(
        id="1",
        title=complexity_text or "task",
        status="pending",
        priority=priority,
        description=complexity_text,
        dependencies=dependencies or [],
    )


class DueTest(unittest.TestCase):
    def test_high_today(self):
        morning = datetime(2026, 12, 9, 9, 0)
        self.assertEqual(due_arg(suggested_due(task("high"), morning)), "2026-12-09 18:00")

    def test_medium_next_business_day(self):
        wed = datetime(2026, 12, 9, 9, 0)
        self.assertEqual(due_arg(suggested_due(task("medium"), wed)), "2026-12-10 18:00")

    def test_low_complex_uses_next_business_day(self):
        wed = datetime(2026, 12, 9, 9, 0)
        complex_task = task("low", "x" * 400, dependencies=["2"])
        self.assertEqual(due_arg(suggested_due(complex_task, wed)), "2026-12-10 18:00")

    def test_low_simple_uses_next_friday(self):
        wed = datetime(2026, 12, 9, 9, 0)
        self.assertEqual(due_arg(suggested_due(task("low"), wed)), "2026-12-11 18:00")


if __name__ == "__main__":
    unittest.main()
