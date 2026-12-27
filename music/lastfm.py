"""Last.fm desktop authentication and free-tier scrobbling support.

The API key and shared secret are supplied by the app owner through environment
variables. User session data is protected with Windows DPAPI on this Windows app.
"""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
from ctypes import wintypes
from pathlib import Path
from typing import Any

import httpx

API_URL = "https://ws.audioscrobbler.com/2.0/"
AUTH_URL = "https://www.last.fm/api/auth/"


class LastFmError(RuntimeError):
    pass


class _DATA_BLOB(ctypes.Structure):
    _fields_ = [("cbData", wintypes.DWORD), ("pbData", ctypes.POINTER(ctypes.c_byte))]


def _blob(data: bytes) -> tuple[_DATA_BLOB, Any]:
    buffer = ctypes.create_string_buffer(data)
    return _DATA_BLOB(len(data), ctypes.cast(buffer, ctypes.POINTER(ctypes.c_byte))), buffer


def _protect(data: bytes) -> bytes:
    if os.name != "nt":
        raise LastFmError("Secure Last.fm session storage is available in the Windows desktop app.")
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
    if not crypt32.CryptProtectData(ctypes.byref(source), "Arcana Last.fm session",
                                    None, None, None, 0, ctypes.byref(target)):
        raise LastFmError("Windows could not protect the Last.fm session.")
    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        kernel32.LocalFree(target.pbData)


def _unprotect(data: bytes) -> bytes:
    if os.name != "nt":
        raise LastFmError("Secure Last.fm session storage is available in the Windows desktop app.")
    crypt32 = ctypes.WinDLL("crypt32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    source, keepalive = _blob(data)
    target = _DATA_BLOB()
    crypt32.CryptUnprotectData.argtypes = [ctypes.POINTER(_DATA_BLOB), ctypes.POINTER(wintypes.LPWSTR),
        ctypes.POINTER(_DATA_BLOB), wintypes.LPVOID, wintypes.LPVOID, wintypes.DWORD,
        ctypes.POINTER(_DATA_BLOB)]
    crypt32.CryptUnprotectData.restype = wintypes.BOOL
    if not crypt32.CryptUnprotectData(ctypes.byref(source), None, None, None, None, 0, ctypes.byref(target)):
        raise LastFmError("The saved Last.fm session is unavailable; reconnect your account.")
    try:
        return ctypes.string_at(target.pbData, target.cbData)
    finally:
        kernel32.LocalFree(target.pbData)


class LastFmClient:
    def __init__(self, data_dir: Path, api_key: str | None = None, shared_secret: str | None = None):
        self.data_dir = Path(data_dir)
        self.session_file = self.data_dir / "lastfm_session.bin"
        self.api_key = (api_key if api_key is not None else os.getenv("LASTFM_API_KEY", "")).strip()
        self.shared_secret = (shared_secret if shared_secret is not None else os.getenv("LASTFM_SHARED_SECRET", "")).strip()

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.shared_secret)

    def _require_config(self) -> None:
        missing = []
        if not self.api_key:
            missing.append("LASTFM_API_KEY")
        if not self.shared_secret:
            missing.append("LASTFM_SHARED_SECRET")
        if missing:
            names = " and ".join(missing)
            raise LastFmError(
                f"{names} is missing. Add the Last.fm API credentials in Arcana Settings → Manage API keys."
            )

    def _signature(self, params: dict[str, Any]) -> str:
        values = "".join(f"{key}{params[key]}" for key in sorted(params) if key not in {"format", "callback", "api_sig"})
        return hashlib.md5((values + self.shared_secret).encode("utf-8")).hexdigest()

    def _request(self, params: dict[str, Any], *, signed: bool = False) -> dict[str, Any]:
        self._require_config()
        payload = {**params, "api_key": self.api_key, "format": "json"}
        if signed:
            payload["api_sig"] = self._signature(payload)
        try:
            response = httpx.post(API_URL, data=payload, headers={"User-Agent": "Arcana/0.1 (Windows desktop music client)"}, timeout=15.0, follow_redirects=True)
            response.raise_for_status()
            data = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise LastFmError("Last.fm could not be reached. Check your connection and try again.") from exc
        if "error" in data:
            code = data.get("error")
            messages = {9: "Last.fm rejected the session. Reconnect your account.",
                        10: "Last.fm rejected the API key.", 13: "Last.fm rejected the request signature.",
                        29: "Last.fm rate limit reached. Try again later."}
            raise LastFmError(messages.get(code, str(data.get("message") or "Last.fm request failed.")))
        return data

    def start_auth(self) -> dict[str, str]:
        data = self._request({"method": "auth.getToken"}, signed=True)
        token = str(data.get("token") or "")
        if not token:
            raise LastFmError("Last.fm did not return an authorisation token.")
        return {"token": token, "url": f"{AUTH_URL}?api_key={self.api_key}&token={token}"}

    def finish_auth(self, token: str) -> dict[str, str]:
        token = token.strip()
        if not token or len(token) > 512:
            raise LastFmError("The Last.fm authorisation token is invalid.")
        data = self._request({"method": "auth.getSession", "token": token}, signed=True)
        session = data.get("session") or {}
        key, username = str(session.get("key") or ""), str(session.get("name") or "")
        if not key or not username:
            raise LastFmError("Last.fm did not return a valid account session.")
        self.data_dir.mkdir(parents=True, exist_ok=True)
        encrypted = _protect(json.dumps({"key": key, "username": username}).encode("utf-8"))
        self.session_file.write_bytes(encrypted)
        return {"connected": True, "username": username}

    def _session(self) -> dict[str, str] | None:
        if not self.session_file.exists():
            return None
        try:
            value = json.loads(_unprotect(self.session_file.read_bytes()).decode("utf-8"))
            if value.get("key") and value.get("username"):
                return {"key": str(value["key"]), "username": str(value["username"])}
        except (OSError, ValueError, LastFmError):
            return None
        return None

    def status(self) -> dict[str, Any]:
        session = self._session()
        return {"configured": self.configured, "connected": bool(session and self.configured),
                "username": session["username"] if session else None,
                "features": ["now_playing", "scrobbling"] if self.configured else [],
                "note": "Free API keys support scrobbling and Now Playing. New API key creation and history-reading methods require Last.fm Pro under the December 2026 policy."}

    def disconnect(self) -> None:
        try:
            self.session_file.unlink(missing_ok=True)
        except OSError as exc:
            raise LastFmError("Arcana could not remove the saved Last.fm session.") from exc

    def update_now_playing(self, track: dict[str, Any]) -> None:
        session = self._session()
        if not session:
            return
        params = {"method": "track.updateNowPlaying", "artist": track["artist"],
                  "track": track["title"], "duration": int(track.get("duration") or 0),
                  "sk": session["key"]}
        if track.get("album"):
            params["album"] = str(track["album"])[:200]
        self._request(params, signed=True)

    def scrobble(self, track: dict[str, Any], timestamp: int) -> None:
        session = self._session()
        if not session:
            return
        params = {"method": "track.scrobble", "artist": track["artist"],
                  "track": track["title"], "timestamp": int(timestamp),
                  "duration": int(track.get("duration") or 0), "sk": session["key"]}
        if track.get("album"):
            params["album"] = str(track["album"])[:200]
        self._request(params, signed=True)
