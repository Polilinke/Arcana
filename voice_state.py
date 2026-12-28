"""Thread-safe voice and expressive-companion state shared with the desktop UI."""
from __future__ import annotations

import math
import threading
import time

COMPANION_EMOTIONS = {
    "neutral", "happy", "sad", "angry", "surprised", "curious", "confused",
    "concerned", "proud", "excited", "playful", "focused", "sleepy",
    "empathetic", "relieved", "amused", "determined", "skeptical", "grateful", "calm",
    "bored", "embarrassed", "nervous", "confident", "delighted", "frustrated",
    "thoughtful", "suspicious", "triumphant", "worried", "shy", "uncertain",
}
COMPANION_GESTURES = {
    "wave", "wave-left", "raise-hand", "raise-hand-left", "point", "point-left",
    "cheer", "shrug", "ok", "ok-left", "ng", "thank-you", "nod", "shake", "bounce",
}


class VoiceState:
    def __init__(self) -> None:
        self._condition = threading.Condition()
        self._version = 0
        self._speaking = False
        self._thinking = False
        self._listening = False
        self._speak_started = 0.0
        self._last_error = ""
        self._speech_phase = "idle"
        self._emotion = "neutral"
        self._emotion_intensity = 0.9
        self._gesture = ""
        self._gesture_sequence = 0
        self._gesture_started = 0.0
        self._viseme = "sil"
        self._viseme_duration_ms = 0
        self._viseme_sequence = 0
        self._viseme_started = 0.0

    def set_speaking(self, value: bool, error: str = "") -> None:
        with self._condition:
            self._speaking = value
            self._speech_phase = "speaking" if value else "idle"
            if value:
                self._speak_started = time.monotonic()
                self._last_error = ""
            else:
                self._last_error = error
                self._viseme = "sil"
                self._viseme_duration_ms = 0
                self._viseme_sequence += 1
            self._version += 1
            self._condition.notify_all()

    def set_speech_phase(self, phase: str) -> None:
        """Publish the synthesis lifecycle: starting, speaking or idle."""
        if phase not in {"starting", "speaking", "idle"}:
            phase = "idle"
        with self._condition:
            self._speech_phase = phase
            self._speaking = phase == "speaking"
            if phase == "starting":
                self._viseme = "sil"
                self._viseme_duration_ms = 0
                self._viseme_sequence += 1
            elif phase == "idle":
                self._viseme = "sil"
                self._viseme_duration_ms = 0
                self._viseme_sequence += 1
            self._version += 1
            self._condition.notify_all()

    def set_viseme(self, viseme: str, duration_ms: int = 100) -> None:
        safe_viseme = viseme if viseme in {
            "sil", "PP", "FF", "TH", "DD", "kk", "CH", "SS", "nn",
            "RR", "aa", "E", "I", "O", "U",
        } else "sil"
        with self._condition:
            self._viseme = safe_viseme
            self._viseme_duration_ms = max(40, min(650, int(duration_ms)))
            self._viseme_sequence += 1
            self._viseme_started = time.monotonic()
            self._version += 1
            self._condition.notify_all()

    def set_emotion(self, emotion: str, intensity: float = 0.9) -> None:
        safe_emotion = emotion if emotion in COMPANION_EMOTIONS else "neutral"
        try:
            amount = float(intensity)
        except (TypeError, ValueError):
            amount = 0.9
        if not math.isfinite(amount):
            amount = 0.9
        with self._condition:
            self._emotion = safe_emotion
            self._emotion_intensity = max(0.0, min(1.0, amount))
            self._version += 1
            self._condition.notify_all()

    def set_gesture(self, gesture: str) -> None:
        if gesture not in COMPANION_GESTURES:
            return
        with self._condition:
            self._gesture = gesture
            self._gesture_sequence += 1
            self._gesture_started = time.monotonic()
            self._version += 1
            self._condition.notify_all()

    def set_listening(self, value: bool) -> None:
        with self._condition:
            if self._listening != bool(value):
                self._listening = bool(value)
                self._version += 1
                self._condition.notify_all()

    def set_thinking(self, value: bool) -> None:
        with self._condition:
            if self._thinking != bool(value):
                self._thinking = bool(value)
                self._version += 1
                self._condition.notify_all()

    def wait_for_update(self, version: int, timeout: float = 15.0) -> tuple[int, dict[str, object]] | None:
        """Wait for a state change for the companion event stream."""
        with self._condition:
            if self._version == version:
                self._condition.wait(timeout=max(0.1, min(30.0, timeout)))
            if self._version == version:
                return None
            return self._version, self._snapshot_locked()

    def snapshot(self) -> dict[str, object]:
        with self._condition:
            return self._snapshot_locked()

    def _snapshot_locked(self) -> dict[str, object]:
        return {
                "speaking": self._speaking,
                "thinking": self._thinking,
                "speech_phase": self._speech_phase,
                "listening": self._listening,
                "speaking_seconds": round(time.monotonic() - self._speak_started, 2) if self._speaking else 0.0,
                "last_error": self._last_error,
                "emotion": self._emotion,
                "emotion_intensity": self._emotion_intensity,
                "gesture": self._gesture,
                "gesture_sequence": self._gesture_sequence,
                "gesture_age_ms": int(max(0.0, time.monotonic() - self._gesture_started) * 1000) if self._gesture_sequence else 999999,
                "viseme": self._viseme,
                "viseme_duration_ms": self._viseme_duration_ms,
                "viseme_sequence": self._viseme_sequence,
                "viseme_age_ms": int(max(0.0, time.monotonic() - self._viseme_started) * 1000) if self._viseme_sequence else 0,
                "version": self._version,
        }
