import json
from pathlib import Path

import pytest

from plugins import credentials


def test_plugin_credentials_are_namespaced_and_redacted_by_default(tmp_path, monkeypatch):
    stored = {}

    monkeypatch.setattr(credentials, "_protect", lambda raw: b"encrypted:" + raw)
    monkeypatch.setattr(credentials, "_unprotect", lambda raw: raw.removeprefix(b"encrypted:"))
    path = tmp_path / "plugin-secrets.bin"

    credentials.save(path, "example.plugin", {"access_token": "secret-token-value"})
    assert credentials.load(path, "example.plugin") == {"access_token": "secret-token-value"}
    assert credentials.load(path, "another.plugin") == {}
    assert path.read_bytes().startswith(b"encrypted:")
    assert b"secret-token-value" not in path.read_bytes()


def test_plugin_credentials_reject_invalid_names_and_oversized_values(tmp_path):
    with pytest.raises(credentials.PluginCredentialError):
        credentials.save(tmp_path / "secrets.bin", "../escape", {"token": "secret"})
    with pytest.raises(credentials.PluginCredentialError):
        credentials.save(tmp_path / "secrets.bin", "example.plugin", {"bad name": "secret"})
    with pytest.raises(credentials.PluginCredentialError):
        credentials.save(tmp_path / "secrets.bin", "example.plugin", {"token": "x" * 8001})


def test_delete_plugin_credentials_keeps_other_plugins(tmp_path, monkeypatch):
    monkeypatch.setattr(credentials, "_protect", lambda raw: b"encrypted:" + raw)
    monkeypatch.setattr(credentials, "_unprotect", lambda raw: raw.removeprefix(b"encrypted:"))
    path = tmp_path / "secrets.bin"
    credentials.save(path, "first.plugin", {"token": "first-secret"})
    credentials.save(path, "second.plugin", {"token": "second-secret"})
    credentials.delete(path, "first.plugin")
    assert credentials.load(path, "first.plugin") == {}
    assert credentials.load(path, "second.plugin") == {"token": "second-secret"}
