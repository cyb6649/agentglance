import unittest

from icloud_ai_todo.cli import hook_decision


class HookDecisionTest(unittest.TestCase):
    def test_blocks_when_new_tasks_arrived(self):
        decision = hook_decision(["写周报", "修环境"], False)
        self.assertEqual(decision["decision"], "block")
        self.assertIn("2 个任务", decision["reason"])
        self.assertIn("写周报", decision["reason"])

    def test_english_tasks_get_english_reason(self):
        decision = hook_decision(["Write the README", "Ship v1"], False)
        self.assertIn("2 new task(s)", decision["reason"])

    def test_silent_without_new_tasks(self):
        self.assertIsNone(hook_decision([], False))

    def test_silent_when_hook_already_blocked_once(self):
        self.assertIsNone(hook_decision(["写周报"], True))


if __name__ == "__main__":
    unittest.main()
