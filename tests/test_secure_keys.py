import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from keys import KeyError_, hint, validate, read_keys, write_keys


class KeyValidationTests(unittest.TestCase):
    def test_known_key_names(self):
        self.assertEqual(validate("GEMINI_API_KEY", "AIzaExample12345"), "AIzaExample12345")
        with self.assertRaises(KeyError_):
            validate("PATH", "SomeLongValue123")

    def test_rejects_whitespace_and_short_values(self):
        for value in ("short", "contains spaces 123", "line\\nbreak123"):
            with self.subTest(value=value), self.assertRaises(KeyError_):
                validate("GROQ_API_KEY", value)

    def test_hint_only_exposes_last_four(self):
        self.assertEqual(hint("secret-ending-1234"), "1234")
        self.assertEqual(hint("short"), "")


class SecureStorageTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.path = Path(self.temp.name) / "credentials.bin"

    def tearDown(self):
        self.temp.cleanup()

    def test_round_trip_uses_encrypted_payload(self):
        with patch("keys._protect", side_effect=lambda value: b"ENCRYPTED:" + value), \
             patch("keys._unprotect", side_effect=lambda value: value.removeprefix(b"ENCRYPTED:")):
            write_keys(self.path, {"GEMINI_API_KEY": "GeminiExample12345", "GROQ_API_KEY": ""})
            self.assertTrue(self.path.read_bytes().startswith(b"ENCRYPTED:"))
            self.assertEqual(read_keys(self.path), {"GEMINI_API_KEY": "GeminiExample12345"})

    def test_empty_values_remove_credentials(self):
        with patch("keys._protect", side_effect=lambda value: b"ENCRYPTED:" + value), \
             patch("keys._unprotect", side_effect=lambda value: value.removeprefix(b"ENCRYPTED:")):
            write_keys(self.path, {"GEMINI_API_KEY": "GeminiExample12345"})
            write_keys(self.path, {"GEMINI_API_KEY": ""})
            self.assertEqual(read_keys(self.path), {})


if __name__ == "__main__":
    unittest.main()
