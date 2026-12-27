"""Windows DPAPI-backed storage for Arcana API credentials.

Secrets are encrypted for the current Windows user and stored in the app data
folder. The app never writes credentials entered in its setup screen to .env.
"""
from __future__ import annotations

import ctypes
import json
import os
import tempfile
from ctypes import wintypes
from pathlib import Path
from typing import Any

KEY_NAMES = {
    "GEMINI_API_KEY", "GROQ_API_KEY", "YOUTUBE_API_KEY",
    "LASTFM_API_KEY", "LASTFM_SHARED_SECRET",
}


class KeyError_(ValueError):
    pass


class SecureStoreError(RuntimeError):
    pass


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _blob(data: bytes):
    buffer = ctypes.create_string_buffer(data)
    return _DATA_BLOB(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte))), buffer


def _protect(data: bytes) -> bytes:
    if os.name != "nt":
        raise SecureStoreError("Secure API-key storage requires Windows DPAPI.")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    source, keepalive = _blob(data)
    target = _DATA_BLOB()
    crypt32.CryptProtectData.argtypes = [ctypes.POINTER(_DATA_BLOB), wintypes.LPCWSTR,
        ctypes.POINTER(_DATA_BLOB), wintypes.LPVOID, wintypes.LPVOID, wintypes.DWORD,
        ctypes.POINTER(_DATA_BLOB)]
    crypt32.CryptProtectData.restype = wintypes.BOOL
    if not crypt32.CryptProtectData(ctypes.byref(source), "Arcana API credentials",
                                    None, None, None, 0, ctypes.byref(target)):
        raise SecureStoreError("Windows could not encrypt the API credentials.")
    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        kernel32.LocalFree(target.pbData)


def _unprotect(data: bytes) -> bytes:
    if os.name != "nt":
        raise SecureStoreError("Secure API-key storage requires Windows DPAPI.")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    source, keepalive = _blob(data)
    target = _DATA_BLOB()
    crypt32.CryptUnprotectData.argtypes = [ctypes.POINTER(_DATA_BLOB), ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(_DATA_BLOB), wintypes.LPVOID, wintypes.LPVOID, wintypes.DWORD,
        ctypes.POINTER(_DATA_BLOB)]
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    if not crypt32.CryptUnprotectData(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(target)):
        raise SecureStoreError("Windows could not decrypt the saved API credentials.")
    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        kernel32.LocalFree(target.pbData)


def validate(name: str, value: str) -> str:
    if name not in KEY_NAMES:
        raise KeyError_("Unknown API key name.")
    value = (value or "").strip()
    if not value:
        return ""
    if len(value) < 10 or len(value) > 400 or any(ch.isspace() or ch == "\\\\" for ch in value):
        raise KeyError_("Enter a valid key without spaces, backslashes or line breaks.")
    return value


def read_keys(path: Path) -> dict[str, str]:
    path = Path(path)
    if not path.exists():
        return {}
    try:
        raw = _unprotect(path.read_bytes())
        payload = json.loads(raw.decode("utf-8"))
        if not isinstance(payload, dict):
            raise ValueError("Invalid credential payload.")
        return {
            name: cleaned
            for name, value in payload.items()
            if name in KEY_NAMES and isinstance(value, str)
            for cleaned in [validate(name, value)]
            if cleaned
        }
    except (OSError, UnicodeError, ValueError, json.JSONDecodeError) as exc:
        raise SecureStoreError("Saved API credentials could not be read. Re-enter them in setup.") from exc


def write_keys(path: Path, values: dict[str, str]) -> None:
    cleaned = {}
    for name, value in values.items():
        validated = validate(name, value)
        if validated:
            cleaned[name] = validated
    payload = cleaned
    encrypted = _protect(json.dumps(payload, separators=(",", ":")).encode("utf-8"))
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    handle, temp_name = tempfile.mkstemp(dir=path.parent, prefix=".credentials-", suffix=".tmp")
    try:
        with os.fdopen(handle, "wb") as stream:
            stream.write(encrypted)
        os.replace(temp_name, path)
    except BaseException:
        Path(temp_name).unlink(missing_ok=True)
        raise


def hint(value: str) -> str:
    return value[-4:] if len(value) >= 8 else ""
