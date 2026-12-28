"""Windows DPAPI-backed storage for external plugin credentials.

Secrets are encrypted for the current Windows user and machine. This module never
returns ciphertext to API clients and never writes plaintext credentials to disk.
"""
from __future__ import annotations

import base64
import ctypes
import os
from ctypes import wintypes


class CredentialProtectionError(RuntimeError):
    pass


class _DataBlob(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _dpapi(data: bytes, *, protect: bool) -> bytes:
    if os.name != "nt":
        raise CredentialProtectionError("Plugin API keys can only be stored on Windows using the Windows DPAPI credential vault.")
    if not data:
        raise CredentialProtectionError("Credential data cannot be empty.")

    source = ctypes.create_string_buffer(data)
    in_blob = _DataBlob(len(data), ctypes.cast(source, ctypes.POINTER(ctypes.c_byte)))
    out_blob = _DataBlob()
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    crypt32.CryptProtectData.argtypes = [ctypes.POINTER(_DataBlob), wintypes.LPCWSTR, ctypes.POINTER(_DataBlob), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_DataBlob)]
    crypt32.CryptProtectData.restype = wintypes.BOOL
    crypt32.CryptUnprotectData.argtypes = [ctypes.POINTER(_DataBlob), ctypes.POINTER(wintypes.LPWSTR), ctypes.POINTER(_DataBlob), ctypes.c_void_p, ctypes.c_void_p, wintypes.DWORD, ctypes.POINTER(_DataBlob)]
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    kernel32.LocalFree.restype = ctypes.c_void_p
    description = wintypes.LPWSTR()
    if protect:
        ok = crypt32.CryptProtectData(ctypes.byref(in_blob), "Arcana plugin credential", None, None, None, 0x1, ctypes.byref(out_blob))
    else:
        ok = crypt32.CryptUnprotectData(ctypes.byref(in_blob), ctypes.byref(description), None, None, None, 0x1, ctypes.byref(out_blob))
    if not ok:
        raise CredentialProtectionError(f"Windows credential protection failed (error {ctypes.get_last_error()}).")
    try:
        return ctypes.string_at(out_blob.pbData, out_blob.cbData)
    finally:
        kernel32.LocalFree(out_blob.pbData)
        if description:
            kernel32.LocalFree(ctypes.cast(description, ctypes.c_void_p))


def encrypt_secret(secret: str) -> bytes:
    if not isinstance(secret, str) or not secret.strip() or len(secret) > 4096:
        raise ValueError("API key must contain between 1 and 4096 characters.")
    return b"ARCANA-DPAPI-V1:" + base64.b64encode(_dpapi(secret.encode("utf-8"), protect=True))


def decrypt_secret(blob: bytes) -> str:
    prefix = b"ARCANA-DPAPI-V1:"
    if not isinstance(blob, (bytes, bytearray)) or not bytes(blob).startswith(prefix):
        raise CredentialProtectionError("Credential format is not recognised.")
    try:
        encrypted = base64.b64decode(bytes(blob)[len(prefix):], validate=True)
        return _dpapi(encrypted, protect=False).decode("utf-8")
    except (ValueError, UnicodeDecodeError) as exc:
        raise CredentialProtectionError("Stored credential could not be decoded.") from exc


def credential_status(store, plugin_id: str) -> bool:
    row = store.one("SELECT secret_blob FROM external_plugin_credentials WHERE plugin_id=?", (plugin_id,))
    return bool(row and row.get("secret_blob"))
