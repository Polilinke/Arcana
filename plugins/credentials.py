"""Per-plugin secret storage encrypted with the current Windows user's DPAPI key."""
from __future__ import annotations

import json
import os
import re
import tempfile
from pathlib import Path

from keys import SecureStoreError, _protect, _unprotect

_PLUGIN_ID = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9.-]{2,99}$")
_SECRET_NAME = re.compile(r"^[A-Za-z][A-Za-z0-9_.-]{0,63}$")


class PluginCredentialError(ValueError):
    pass


def _read(path: Path) -> dict:
    if not path.exists():
        return {}
    try:
        value = json.loads(_unprotect(path.read_bytes()).decode("utf-8"))
    except (OSError, UnicodeError, ValueError) as exc:
        raise SecureStoreError("Plugin credentials could not be decrypted.") from exc
    if not isinstance(value, dict):
        raise SecureStoreError("Plugin credential store is invalid.")
    return value


def save(path: Path, plugin_id: str, credentials: dict[str, str]) -> None:
    if not _PLUGIN_ID.fullmatch(plugin_id) or not isinstance(credentials, dict) or len(credentials) > 12:
        raise PluginCredentialError("Plugin identity or credential set is invalid.")
    if any(not isinstance(k, str) or not _SECRET_NAME.fullmatch(k) or not isinstance(v, str) or not v or len(v) > 8000
           for k, v in credentials.items()):
        raise PluginCredentialError("Credential names or values are invalid.")
    current = _read(path)
    current[plugin_id] = credentials
    encrypted = _protect(json.dumps(current, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=path.parent, prefix=".plugin-credentials-", suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(encrypted)
        os.replace(temporary, path)
    except BaseException:
        Path(temporary).unlink(missing_ok=True)
        raise


def load(path: Path, plugin_id: str) -> dict[str, str]:
    if not _PLUGIN_ID.fullmatch(plugin_id):
        raise PluginCredentialError("Plugin identity is invalid.")
    value = _read(path).get(plugin_id, {})
    return value if isinstance(value, dict) else {}


def delete(path: Path, plugin_id: str) -> None:
    if not _PLUGIN_ID.fullmatch(plugin_id):
        raise PluginCredentialError("Plugin identity is invalid.")
    current = _read(path)
    current.pop(plugin_id, None)
    encrypted = _protect(json.dumps(current, separators=(",", ":"), ensure_ascii=False).encode("utf-8"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(encrypted)
