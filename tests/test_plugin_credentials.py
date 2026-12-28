import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import zipfile

from plugins.credentials import CredentialProtectionError, credential_status, decrypt_secret, encrypt_secret
from plugins.registry import validate_package
from productivity.store import ProductivityStore


def package(manifest):
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w") as archive:
        archive.writestr("manifest.json", json.dumps(manifest))
    return stream.getvalue()


BASE = {
    "id": "example.weather",
    "name": "Example Weather",
    "version": "1.0.0",
    "description": "Weather data plugin",
    "publisher": "Example",
    "capabilities": ["web.search"],
    "permissions": ["web.search"],
}


class PluginCredentialTests(unittest.TestCase):
    def test_manifest_accepts_api_key_requirements(self):
        manifest = {**BASE, "authentication": {
            "type": "api_key", "provider": "Example Weather",
            "help_url": "https://developer.example.com/keys", "key_name": "API key"
        }}
        result = validate_package(package(manifest))
        self.assertEqual(result["authentication"]["type"], "api_key")

    def test_manifest_rejects_insecure_key_help_url(self):
        manifest = {**BASE, "authentication": {
            "type": "api_key", "provider": "Example Weather",
            "help_url": "http://example.com/keys", "key_name": "API key"
        }}
        with self.assertRaises(ValueError):
            validate_package(package(manifest))

    def test_secret_round_trip_through_protection_boundary(self):
        with patch("plugins.credentials._dpapi", side_effect=lambda data, protect: data):
            encrypted = encrypt_secret("test-secret-value")
            self.assertNotIn(b"test-secret-value", encrypted)
            self.assertEqual(decrypt_secret(encrypted), "test-secret-value")

    def test_empty_or_oversized_secrets_are_rejected(self):
        with self.assertRaises(ValueError):
            encrypt_secret(" ")
        with self.assertRaises(ValueError):
            encrypt_secret("x" * 4097)

    def test_credential_status_never_needs_plaintext(self):
        with tempfile.TemporaryDirectory() as folder:
            store = ProductivityStore(Path(folder) / "test.db")
            store.write("INSERT INTO external_plugins(id,name,version,description,publisher,manifest,created_at) VALUES(?,?,?,?,?,?,?)",
                        ("example.weather", "Weather", "1.0.0", "Test", "Example", "{}", "2026-12-28"))
            self.assertFalse(credential_status(store, "example.weather"))
            store.write("INSERT INTO external_plugin_credentials(plugin_id,secret_blob,updated_at) VALUES(?,?,?)",
                        ("example.weather", b"encrypted", "2026-12-28"))
            self.assertTrue(credential_status(store, "example.weather"))
            store.close()


if __name__ == "__main__":
    unittest.main()
