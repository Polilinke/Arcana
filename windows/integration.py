"""Permission-aware Windows integration primitives.

All discovery is read-only. Launching applications and manipulating windows require
short-lived confirmation tokens. No user text is ever executed as a command.
"""
from __future__ import annotations

import os
import re
import sys
import time
import ctypes
from ctypes import wintypes
from dataclasses import dataclass
from pathlib import Path
from typing import Any
import uuid

try:
    import psutil
except ImportError:  # pragma: no cover - packaged builds include psutil
    psutil = None

IS_WINDOWS = sys.platform == "win32"
MAX_RESULTS = 100
TOKEN_TTL = 90
SKIP_DIRS = {"appdata", "windows", "$recycle.bin", "programdata", "system volume information",
             "node_modules", ".git", "__pycache__", "venv", ".venv"}


def system_status() -> dict[str, Any]:
    """Return lightweight machine telemetry; never exposes process command lines."""
    if psutil is None:
        raise RuntimeError("System monitoring dependency is unavailable.")
    memory = psutil.virtual_memory()
    try:
        battery = psutil.sensors_battery()
    except (AttributeError, OSError, RuntimeError):
        battery = None
    try:
        disk = psutil.disk_usage(str(Path.home().anchor or "/"))
    except OSError:
        disk = None
    return {
        "platform": sys.platform,
        "machine": os.environ.get("COMPUTERNAME") or os.environ.get("HOSTNAME") or "Windows PC",
        "processor": os.environ.get("PROCESSOR_IDENTIFIER", "Unknown processor"),
        "cpu_percent": psutil.cpu_percent(interval=0.15),
        "memory": {"total": memory.total, "available": memory.available,
                   "used": memory.used, "percent": memory.percent},
        "battery": None if battery is None else {
            "percent": round(battery.percent), "plugged_in": bool(battery.power_plugged),
            "seconds_left": battery.secsleft if battery.secsleft >= 0 else None,
        },
        "disk": None if disk is None else {"total": disk.total, "free": disk.free, "percent": disk.percent},
        "uptime_seconds": max(0, int(time.time() - psutil.boot_time())),
    }


def _start_menu_roots() -> list[Path]:
    roots = [
        Path(os.environ["APPDATA"]) / "Microsoft/Windows/Start Menu/Programs" if os.environ.get("APPDATA") else Path("__missing_appdata__"),
        Path(os.environ["PROGRAMDATA"]) / "Microsoft/Windows/Start Menu/Programs" if os.environ.get("PROGRAMDATA") else Path("__missing_programdata__"),
    ]
    return [p for p in roots if str(p) and p.is_dir()]


def list_applications(query: str = "") -> list[dict[str, str]]:
    """Discover Start Menu shortcuts; return opaque IDs rather than executable commands."""
    if not IS_WINDOWS:
        return []
    needle = query.strip().casefold()[:80]
    found: list[dict[str, str]] = []
    seen: set[str] = set()
    for root in _start_menu_roots():
        try:
            for path in root.rglob("*.lnk"):
                try:
                    if any(part.casefold() in SKIP_DIRS for part in path.parts):
                        continue
                    name = path.stem
                    key = str(path.resolve()).casefold()
                    if key in seen or (needle and needle not in name.casefold()):
                        continue
                    seen.add(key)
                    found.append({"id": uuid.uuid5(uuid.NAMESPACE_URL, key).hex,
                                  "name": name[:100], "source": "Start Menu"})
                    if len(found) >= MAX_RESULTS:
                        return sorted(found, key=lambda item: item["name"].casefold())
                except OSError:
                    continue
        except OSError:
            continue
    return sorted(found, key=lambda item: item["name"].casefold())


def _find_shortcut(app_id: str) -> Path | None:
    if not re.fullmatch(r"[a-f0-9]{32}", app_id):
        return None
    for root in _start_menu_roots():
        try:
            for path in root.rglob("*.lnk"):
                try:
                    if any(part.casefold() in SKIP_DIRS for part in path.parts):
                        continue
                    if uuid.uuid5(uuid.NAMESPACE_URL, str(path.resolve()).casefold()).hex == app_id:
                        return path
                except OSError:
                    continue
        except OSError:
            continue
    return None


def launch_application(app_id: str) -> str:
    if not IS_WINDOWS:
        raise RuntimeError("Application launching is supported on Windows only.")
    path = _find_shortcut(app_id)
    if path is None:
        raise ValueError("That application is no longer available in the Start Menu.")
    os.startfile(str(path))  # type: ignore[attr-defined]
    return f"Opened {path.stem}."


def _windows_api():
    if not IS_WINDOWS:
        raise RuntimeError("Window management is supported on Windows only.")
    return ctypes.windll.user32


def list_windows() -> list[dict[str, Any]]:
    """List visible top-level windows, excluding Arcana and untitled windows."""
    user32 = _windows_api()
    rows: list[dict[str, Any]] = []
    enum_proc = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

    @enum_proc
    def callback(hwnd, _):
        if not user32.IsWindowVisible(hwnd):
            return True
        length = user32.GetWindowTextLengthW(hwnd)
        if length <= 0 or length > 500:
            return True
        buffer = ctypes.create_unicode_buffer(length + 1)
        user32.GetWindowTextW(hwnd, buffer, length + 1)
        title = buffer.value.strip()
        if not title or title.casefold() == "arcana":
            return True
        rows.append({"id": int(hwnd), "title": title[:200], "minimised": bool(user32.IsIconic(hwnd))})
        return len(rows) < MAX_RESULTS

    user32.EnumWindows(callback, 0)
    return rows


def control_window(window_id: int, action: str) -> str:
    if not IS_WINDOWS:
        raise RuntimeError("Window management is supported on Windows only.")
    if action not in {"minimise", "maximise", "restore", "focus"}:
        raise ValueError("Unsupported window action.")
    hwnd = wintypes.HWND(window_id)
    user32 = _windows_api()
    if not user32.IsWindow(hwnd) or not user32.IsWindowVisible(hwnd):
        raise ValueError("That window is no longer available.")
    commands = {"minimise": 6, "maximise": 3, "restore": 9}
    if action == "focus":
        user32.ShowWindow(hwnd, 9)
        user32.SetForegroundWindow(hwnd)
    else:
        user32.ShowWindow(hwnd, commands[action])
    return f"Window {action} completed."


def _search_roots() -> list[Path]:
    home = Path.home()
    names = ("Desktop", "Documents", "Downloads", "Pictures", "Music", "Videos")
    return [home / name for name in names if (home / name).is_dir()]


def search_files(query: str, limit: int = 40) -> list[dict[str, Any]]:
    """Search common user folders by filename only; never reads file contents."""
    if not query.strip():
        return []
    needle = query.strip().casefold()[:100]
    limit = max(1, min(int(limit), MAX_RESULTS))
    results: list[dict[str, Any]] = []
    visited = 0
    for root in _search_roots():
        for current, dirs, filenames in os.walk(root, topdown=True):
            dirs[:] = [d for d in dirs if not d.startswith(".") and d.casefold() not in SKIP_DIRS]
            matching_dirs = [name for name in dirs if needle in name.casefold()]
            for dirname in matching_dirs:
                visited += 1
                if visited > 25000:
                    return results
                path = Path(current) / dirname
                try:
                    results.append({"name": dirname[:200], "path": str(path),
                                    "size": 0, "modified": path.stat().st_mtime, "kind": "folder"})
                except OSError:
                    continue
                if len(results) >= limit:
                    return results
            for filename in filenames:
                visited += 1
                if visited > 25000:
                    return results
                if needle not in filename.casefold():
                    continue
                path = Path(current) / filename
                try:
                    stat = path.stat()
                    results.append({"name": filename[:200], "path": str(path),
                                    "size": stat.st_size, "modified": stat.st_mtime, "kind": "file"})
                except OSError:
                    continue
                if len(results) >= limit:
                    return results
    return results


def _clipboard_api():
    if not IS_WINDOWS:
        raise RuntimeError("Clipboard integration is supported on Windows only.")
    return ctypes.windll.user32, ctypes.windll.kernel32


def read_clipboard() -> str:
    """Read text only. Caller must have explicitly enabled clipboard permission."""
    user32, kernel32 = _clipboard_api()
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    user32.GetClipboardData.restype = wintypes.HANDLE
    user32.GetClipboardData.argtypes = [wintypes.UINT]
    if not user32.OpenClipboard(None):
        raise RuntimeError("Windows clipboard is busy. Try again.")
    try:
        handle = user32.GetClipboardData(13)  # CF_UNICODETEXT
        if not handle:
            return ""
        pointer = kernel32.GlobalLock(handle)
        if not pointer:
            return ""
        try:
            return ctypes.wstring_at(pointer)[:20000]
        finally:
            kernel32.GlobalUnlock(handle)
    finally:
        user32.CloseClipboard()


def write_clipboard(value: str) -> None:
    """Replace clipboard text with user-supplied text; caller must have permission."""
    user32, kernel32 = _clipboard_api()
    kernel32.GlobalAlloc.restype = wintypes.HGLOBAL
    kernel32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    kernel32.GlobalFree.restype = wintypes.HGLOBAL
    user32.SetClipboardData.restype = wintypes.HANDLE
    user32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    encoded = (value[:20000] + "\\0").encode("utf-16-le")
    handle = kernel32.GlobalAlloc(0x0002, len(encoded))  # GMEM_MOVEABLE
    if not handle:
        raise RuntimeError("Windows couldn't allocate clipboard memory.")
    pointer = kernel32.GlobalLock(handle)
    if not pointer:
        kernel32.GlobalFree(handle)
        raise RuntimeError("Windows couldn't access clipboard memory.")
    ctypes.memmove(pointer, encoded, len(encoded))
    kernel32.GlobalUnlock(handle)
    if not user32.OpenClipboard(None):
        kernel32.GlobalFree(handle)
        raise RuntimeError("Windows clipboard is busy. Try again.")
    try:
        user32.EmptyClipboard()
        if not user32.SetClipboardData(13, handle):
            kernel32.GlobalFree(handle)
            raise RuntimeError("Windows couldn't update the clipboard.")
    finally:
        user32.CloseClipboard()


@dataclass
class PendingAction:
    id: str
    kind: str
    payload: dict[str, Any]
    created: float


class IntegrationActions:
    """One-time, expiring confirmation tokens for Windows-changing operations."""
    def __init__(self) -> None:
        self._pending: dict[str, PendingAction] = {}
        self.clipboard_enabled = False

    def propose(self, kind: str, payload: dict[str, Any]) -> dict[str, str]:
        if kind not in {"launch_app", "window", "open_path", "system_action"}:
            raise ValueError("Unsupported Windows action.")
        now = time.monotonic()
        self._pending = {key: item for key, item in self._pending.items() if now - item.created <= TOKEN_TTL}
        token = uuid.uuid4().hex
        self._pending[token] = PendingAction(token, kind, payload, now)
        if len(self._pending) > 30:
            self._pending.pop(next(iter(self._pending)))
        return {"id": token, "expires_in": str(TOKEN_TTL)}

    def cancel(self, token: str) -> bool:
        """Discard a pending proposal without executing it."""
        return self._pending.pop(token, None) is not None

    def confirm(self, token: str) -> str:
        item = self._pending.pop(token, None)
        if item is None or time.monotonic() - item.created > TOKEN_TTL:
            raise ValueError("That confirmation expired. Please request the action again.")
        if item.kind == "launch_app":
            return launch_application(str(item.payload["app_id"]))
        if item.kind == "window":
            return control_window(int(item.payload["window_id"]), str(item.payload["action"]))
        if item.kind == "open_path":
            from windows.system_controls import open_search_result
            return open_search_result(str(item.payload["path"]))
        if item.kind == "system_action":
            from windows.system_controls import perform_action
            return perform_action(str(item.payload["action"]), item.payload)
        raise ValueError("Unknown Windows action.")
