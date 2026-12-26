"""Error reports saved on this computer, with keys and token-like strings removed."""
from __future__ import annotations

import json
import re
import threading
from datetime import datetime
from pathlib import Path
from typing import Any

MAX_FILE_BYTES = 512 * 1024
MAX_MESSAGE = 2000
MAX_TRACE = 6000
FILE_NAME = "arcana-errors.jsonl"

_REDACTIONS = [
    (re.compile(r"AIza[0-9A-Za-z_\-]{20,}"), "[key removed]"),
    (re.compile(r"(GEMINI_API_KEY|YOUTUBE_API_KEY)\s*[=:]\s*\S+"), r"\1=[removed]"),
    (re.compile(r"(?i)(authorization|bearer)\s+\S+"), r"\1 [removed]"),
    (re.compile(r"\b[A-Za-z0-9_\-]{40,}\b"), "[long token removed]"),
]


def redact(text: str) -> str:
    """Remove anything that looks like an API key or a long token."""
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


def _clip(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + "\n[shortened]"


class ErrorReports:
    def __init__(self, directory: Path, max_bytes: int = MAX_FILE_BYTES) -> None:
        self.path = directory / FILE_NAME
        self._max_bytes = max_bytes
        self._lock = threading.Lock()

    def record(self, source: str, message: str, trace: str = "") -> None:
        entry = {
            "time": datetime.now().isoformat(timespec="seconds"),
            "source": _clip(redact(source), 60),
            "message": _clip(redact(message), MAX_MESSAGE),
            "trace": _clip(redact(trace), MAX_TRACE),
        }
        line = json.dumps(entry, ensure_ascii=False)
        with self._lock:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(line + "\n")
            self._trim_locked()

    def _trim_locked(self) -> None:
        """Keep the newest half once the file grows past its limit."""
        if not self.path.exists() or self.path.stat().st_size <= self._max_bytes:
            return
        lines = self.path.read_text(encoding="utf-8").splitlines()
        self.path.write_text("\n".join(lines[len(lines) // 2:]) + "\n", encoding="utf-8")

    def entries(self) -> list[dict[str, Any]]:
        with self._lock:
            if not self.path.exists():
                return []
            lines = self.path.read_text(encoding="utf-8").splitlines()
        result = []
        for line in lines:
            try:
                result.append(json.loads(line))
            except ValueError:
                continue
        return result

    def summary(self) -> dict[str, Any]:
        size = self.path.stat().st_size if self.path.exists() else 0
        return {"count": len(self.entries()), "size_bytes": size, "max_bytes": self._max_bytes}

    def as_text(self) -> str:
        blocks = []
        for entry in self.entries():
            blocks.append(f"[{entry.get('time', '')}] {entry.get('source', '')}\n{entry.get('message', '')}"
                          + (f"\n{entry['trace']}" if entry.get("trace") else ""))
        return redact("\n\n".join(blocks)) or "No error reports."

    def clear(self) -> None:
        with self._lock:
            if self.path.exists():
                self.path.unlink()
