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
        self._speech_phase = "idle"

    def set_speaking(self, value: bool, error: str = "") -> None:
        with self._lock:
            self._speaking = value
            self._speech_phase = "speaking" if value else "idle"
            if value:
                self._speak_started = time.monotonic()
                self._last_error = ""
            else:
                # Finishing a reply records its outcome, so a successful reply clears an old error.
                self._last_error = error

    def set_speech_phase(self, phase: str) -> None:
        """Publish the synthesis lifecycle: starting, speaking or idle."""
        if phase not in {"starting", "speaking", "idle"}:
            phase = "idle"
        with self._lock:
            self._speech_phase = phase
            self._speaking = phase == "speaking"

    def set_listening(self, value: bool) -> None:
        with self._lock:
            self._listening = value

    def snapshot(self) -> dict[str, object]:
        with self._lock:
            return {
                "speaking": self._speaking,
                "speech_phase": self._speech_phase,
                "listening": self._listening,
                "speaking_seconds": round(time.monotonic() - self._speak_started, 2) if self._speaking else 0.0,
                "last_error": self._last_error,
            }
