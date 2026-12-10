import unittest
from unittest.mock import patch

from icloud_ai_todo.remctl import RemCTL, RemCTLError


class RemCTLTest(unittest.TestCase):
    def test_parse_show_list(self):
        client = RemCTL(binary="remctl")
        payload = {"items": [{"id": 12, "title": "TM-1 Test", "notes": "x", "completed": False}]}
        with patch.object(client, "run", return_value=payload):
            rows = client.show_list("Agent Board")
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0].id, "12")
        self.assertEqual(rows[0].title, "TM-1 Test")

    def test_add_prefers_numeric_id(self):
        client = RemCTL(binary="remctl")
        with patch.object(client, "run", return_value={"id": "uuid", "numericId": 42, "title": "x"}):
            row = client.add("x", "Agent Board")
        self.assertEqual(row.id, "42")

    def test_get_reads_notes_from_info(self):
        client = RemCTL(binary="remctl")
        payload = {"id": 7, "title": "x", "notes": "line one\nline two", "dueDate": "2026-12-10T09:00:00"}
        with patch.object(client, "run", return_value=payload) as run:
            row = client.get("7")
        self.assertEqual(run.call_args.args[0], ["info", "7", "--json"])
        self.assertEqual(row.notes, "line one\nline two")
        self.assertEqual(row.due, "2026-12-10T09:00:00")

    def test_missing_binary(self):
        client = RemCTL(binary="definitely-not-a-real-binary")
        with self.assertRaises(RemCTLError):
            client.resolve()


if __name__ == "__main__":
    unittest.main()
