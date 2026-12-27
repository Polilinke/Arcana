"""Thread-safe voice and expressive-companion state shared with the desktop UI."""
from __future__ import annotations

import threading
import time

COMPANION_EMOTIONS = {
    "neutral", "happy", "sad", "angry", "surprised", "curious", "confused",
    "concerned", "proud", "excited", "playful", "focused", "sleepy",
    "empathetic", "relieved", "amused", "determined", "skeptical", "grateful", "calm",
}
COMPANION_GESTURES = {
    "wave", "nod", "bounce", "shrug", "cheer", "thank-you", "ok", "shake", "point",
}


class VoiceState:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._speaking = False
        self._listening = False
        self._speak_started = 0.0
        self._last_error = ""
        self._speech_phase = "idle"
        self._emotion = "neutral"
        self._emotion_intensity = 0.9
        self._gesture = ""
        self._gesture_sequence = 0
        self._viseme = "sil"
        self._viseme_duration_ms = 0
        self._viseme_sequence = 0

    def set_speaking(self, value: bool, error: str = "") -> None:
        with self._lock:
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

    def set_speech_phase(self, phase: str) -> None:
        """Publish the synthesis lifecycle: starting, speaking or idle."""
        if phase not in {"starting", "speaking", "idle"}:
            phase = "idle"
        with self._lock:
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

    def set_viseme(self, viseme: str, duration_ms: int = 100) -> None:
        safe_viseme = viseme if viseme in {
            "sil", "PP", "FF", "TH", "DD", "kk", "CH", "SS", "nn",
            "RR", "aa", "E", "I", "O", "U",
        } else "sil"
        with self._lock:
            self._viseme = safe_viseme
            self._viseme_duration_ms = max(40, min(650, int(duration_ms)))
            self._viseme_sequence += 1

    def set_emotion(self, emotion: str, intensity: float = 0.9) -> None:
        safe_emotion = emotion if emotion in COMPANION_EMOTIONS else "neutral"
        with self._lock:
            self._emotion = safe_emotion
            self._emotion_intensity = max(0.0, min(1.0, float(intensity)))

    def set_gesture(self, gesture: str) -> None:
        if gesture not in COMPANION_GESTURES:
            return
        with self._lock:
            self._gesture = gesture
            self._gesture_sequence += 1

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
                "emotion": self._emotion,
                "emotion_intensity": self._emotion_intensity,
                "gesture": self._gesture,
                "gesture_sequence": self._gesture_sequence,
                "viseme": self._viseme,
                "viseme_duration_ms": self._viseme_duration_ms,
                "viseme_sequence": self._viseme_sequence,
            }
