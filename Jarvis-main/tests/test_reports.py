import tempfile
import unittest
from pathlib import Path

from diagnostics.reports import ErrorReports, redact


class RedactionTests(unittest.TestCase):
    def test_gemini_style_key_is_removed(self):
        self.assertNotIn("AIzaSyC8EqGxLOabcdefghijklmnop", redact("key AIzaSyC8EqGxLOabcdefghijklmnop here"))

    def test_env_assignment_is_removed(self):
        self.assertEqual(redact("GEMINI_API_KEY=secret123"), "GEMINI_API_KEY=[removed]")

    def test_long_token_is_removed_but_normal_words_stay(self):
        text = redact("hello " + "x" * 50 + " world")
        self.assertIn("hello", text)
        self.assertNotIn("x" * 50, text)

    def test_bearer_header_is_removed(self):
        self.assertNotIn("abc123", redact("Authorization: Bearer abc123"))


class ReportStoreTests(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.reports = ErrorReports(Path(self._dir.name) / "logs")

    def tearDown(self):
        self._dir.cleanup()

    def test_record_then_read_back(self):
        self.reports.record("speech", "No voice installed")
        entries = self.reports.entries()
        self.assertEqual(entries[0]["source"], "speech")
        self.assertIn("No voice installed", self.reports.as_text())

    def test_secrets_are_not_stored(self):
        self.reports.record("chat", "failed with GEMINI_API_KEY=supersecret")
        self.assertNotIn("supersecret", self.reports.path.read_text(encoding="utf-8"))

    def test_clear_removes_everything(self):
        self.reports.record("x", "y")
        self.reports.clear()
        self.assertEqual(self.reports.summary()["count"], 0)
        self.assertEqual(self.reports.as_text(), "No error reports.")

    def test_file_is_trimmed_to_newest_entries(self):
        small = ErrorReports(Path(self._dir.name) / "small", max_bytes=2000)
        for index in range(100):
            small.record("loop", f"entry {index}")
        entries = small.entries()
        self.assertLess(len(entries), 100)
        self.assertEqual(entries[-1]["message"], "entry 99")


class ReportEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import os
        from fastapi.testclient import TestClient
        cls._dir = tempfile.TemporaryDirectory()
        os.environ["ARCANA_DATA_DIR"] = cls._dir.name
        import arcana_service
        cls.service = arcana_service
        cls.client = TestClient(arcana_service.app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls._dir.cleanup()

    def test_client_report_is_saved_and_summarised(self):
        self.client.delete("/reports")
        response = self.client.post("/reports/client", json={"message": "Window error", "trace": "at line 3"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/reports").json()["count"], 1)
        self.assertIn("Window error", self.client.get("/reports/text").text)

    def test_clear_endpoint(self):
        self.client.post("/reports/client", json={"message": "to clear"})
        self.client.delete("/reports")
        self.assertEqual(self.client.get("/reports").json()["count"], 0)

    def test_oversized_client_report_is_rejected(self):
        self.assertEqual(self.client.post("/reports/client", json={"message": "x" * 3000}).status_code, 422)
