import unittest

from icloud_ai_todo.models import Task, detect_locale, normalize_status, is_done


class ModelsTest(unittest.TestCase):
    def test_status_normalization(self):
        self.assertEqual(normalize_status("in_progress"), "in-progress")
        self.assertTrue(is_done("done"))
        self.assertFalse(is_done("in-progress"))

    def test_auto_locale(self):
        zh = Task(id="12", title="写 PRD", status="in-progress", priority="")
        en = Task(id="13", title="Write PRD", status="in-progress", priority="")
        self.assertEqual(detect_locale(zh.title), "zh")
        self.assertEqual(detect_locale(en.title), "en")


if __name__ == "__main__":
    unittest.main()
