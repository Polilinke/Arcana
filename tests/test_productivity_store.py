import tempfile
import unittest
from pathlib import Path

from productivity.store import ProductivityStore


class ProductivityStoreTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.store = ProductivityStore(Path(self.temp.name) / "productivity.db")

    def tearDown(self):
        self.store.close()
        self.temp.cleanup()

    def test_builtin_capability_plugins_are_registered(self):
        plugins = self.store.rows("SELECT id,enabled FROM plugins")
        ids = {item["id"] for item in plugins}
        self.assertIn("calendar.local", ids)
        self.assertIn("tasks.local", ids)
        self.assertIn("notes.local", ids)
        self.assertIn("calendar.google", ids)

    def test_dashboard_widgets_are_seeded_and_customisable(self):
        widgets = self.store.rows("SELECT id,visible,position FROM dashboard_widgets ORDER BY position")
        self.assertGreaterEqual(len(widgets), 5)
        self.store.write("UPDATE dashboard_widgets SET visible=0 WHERE id='calendar'")
        self.assertEqual(self.store.one("SELECT visible FROM dashboard_widgets WHERE id='calendar'")["visible"], 0)

    def test_productivity_data_is_persistent(self):
        self.store.write("INSERT INTO todos VALUES(?,?,?,?,?,?,?,?)",
            ("t1","Revise biology","","high",None,"open","2026-12-26T10:00:00+00:00","2026-12-26T10:00:00+00:00"))
        self.assertEqual(self.store.one("SELECT title FROM todos WHERE id='t1'")["title"], "Revise biology")


if __name__ == "__main__":
    unittest.main()
