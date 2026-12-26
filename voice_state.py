"""Thread-safe record of whether Arcana is speaking or listening, for the UI."""
from __future__ import annotations

import threading
import time


class VoiceState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._speaking = False
        self._listening = False
        self._speak_started = 0.0
        self._last_error = ""

    def set_speaking(self, value: bool, error: str = "") -> None:
        with self._lock:
            self._speaking = value
            if value:
                self._speak_started = time.monotonic()
                self._last_error = ""
            else:
                # Finishing a reply records its outcome, so a successful reply clears an old error.
                self._last_error = error

    def set_listening(self, value: bool) -> None:
        with self._lock:
            self._listening = value

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            return {
                "speaking": self._speaking,
                "listening": self._listening,
                "speaking_seconds": round(time.monotonic() - self._speak_started, 2) if self._speaking else 0.0,
                "last_error": self._last_error,
            }
