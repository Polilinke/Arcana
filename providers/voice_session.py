"""Opt-in, local wake-word and continuous voice session.

SpeechRecognition supplies phrase-level voice activity detection; Vosk transcribes locally.
The microphone is opened only after the user explicitly starts a voice session.
"""
from __future__ import annotations

import queue
import re
import threading
import time
from typing import Callable, Any

from providers.speech_input import SAMPLE_RATE, load_model, transcribe_pcm
from providers.wake_word import transcribe_wake_phrase


WAKE_PATTERN = re.compile(r"^(?:hey\s+)?arcana\b[\s,.:;!?-]*", re.IGNORECASE)
STOP_PHRASES = {"stop", "stop speaking", "be quiet", "quiet arcana", "cancel speech"}
END_PHRASES = {"end voice session", "stop listening", "goodbye arcana"}
SESSION_TIMEOUT_SECONDS = 30
MAX_EVENTS = 64


def normalise_phrase(value: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", value.lower()).split())


class VoiceSession:
    """Background wake-word listener with a bounded event queue for the desktop UI."""

    def __init__(self, voice_state: Any, on_interrupt: Callable[[], None] | None = None) -> None:
        self.voice_state = voice_state
        self.on_interrupt = on_interrupt or (lambda: None)
        self._events: queue.Queue[dict[str, str]] = queue.Queue(MAX_EVENTS)
        self._stop = threading.Event()
        self._ready = threading.Event()
        self._thread: threading.Thread | None = None
        self._stop_listening: Callable[..., Any] | None = None
        self._lock = threading.Lock()
        self._running = False
        self._active = False
        self._last_activity = 0.0
        self._error = ""

    def _emit(self, kind: str, text: str = "") -> None:
        item = {"type": kind, "text": text}
        try:
            self._events.put_nowait(item)
        except queue.Full:
            try:
                self._events.get_nowait()
            except queue.Empty:
                pass
            try:
                self._events.put_nowait(item)
            except queue.Full:
                pass

    def start(self) -> None:
        with self._lock:
            if self._running:
                return
            # Drop events from a previous run (especially its "stopped" event).
            while True:
                try:
                    self._events.get_nowait()
                except queue.Empty:
                    break
            self._stop.clear()
            self._ready.clear()
            self._error = ""
            self._running = True
            self._thread = threading.Thread(target=self._run, name="arcana-wake-word", daemon=True)
            self._emit("starting")
            self._thread.start()

    def stop(self) -> None:
        with self._lock:
            if not self._running:
                return
            self._stop.set()
            stopper = self._stop_listening
            thread = self._thread
        if stopper:
            try:
                stopper(wait_for_stop=False)
            except Exception:
                pass
        if thread and thread is not threading.current_thread():
            thread.join(timeout=3)
        with self._lock:
            self._running = False
            self._active = False
            self._stop_listening = None
        self.voice_state.set_listening(False)
        self._emit("stopped")

    def status(self) -> dict[str, Any]:
        with self._lock:
            return {"running": self._running, "active": self._active, "error": self._error}

    def drain_events(self, limit: int = 12) -> list[dict[str, str]]:
        items: list[dict[str, str]] = []
        for _ in range(max(1, min(limit, 32))):
            try:
                items.append(self._events.get_nowait())
            except queue.Empty:
                break
        return items

    def process_text(self, text: str) -> None:
        """Process recognised text; separated from audio so wake/session behaviour is testable."""
        clean = normalise_phrase(text)
        if not clean:
            return
        with self._lock:
            active = self._active

        if not active:
            match = WAKE_PATTERN.match(text.strip())
            if not match:
                return
            remainder = text.strip()[match.end():].lstrip(" ,.:;!?-")
            with self._lock:
                self._active = True
                self._last_activity = time.monotonic()
            self._emit("wake")
            if remainder:
                self._emit("transcript", remainder)
            return

        if clean in STOP_PHRASES:
            self.on_interrupt()
            self._emit("interrupted")
            with self._lock:
                self._last_activity = time.monotonic()
            return
        if clean in END_PHRASES:
            with self._lock:
                self._active = False
            self._emit("session_end")
            return

        # Ignore the assistant speaker being picked up by the microphone. Explicit stop
        # phrases are handled above so the user can still interrupt spoken replies.
        if self.voice_state.snapshot().get("speaking"):
            return

        with self._lock:
            self._last_activity = time.monotonic()
        self._emit("transcript", text.strip())

    def _run(self) -> None:
        try:
            import speech_recognition as sr

            # Model setup and microphone access happen only after the explicit Start action.
            model = load_model()
            if self._stop.is_set():
                return
            recognizer = sr.Recognizer()
            recognizer.dynamic_energy_threshold = True
            recognizer.pause_threshold = 0.5
            recognizer.non_speaking_duration = 0.3
            recognizer.phrase_threshold = 0.25
            microphone = sr.Microphone(sample_rate=SAMPLE_RATE)
            with microphone as source:
                recognizer.adjust_for_ambient_noise(source, duration=0.5)
                if self._stop.is_set():
                    return

                def callback(_recognizer: Any, audio: Any) -> None:
                    if self._stop.is_set():
                        return
                    try:
                        pcm = audio.get_raw_data(convert_rate=SAMPLE_RATE, convert_width=2)
                        with self._lock:
                            active = self._active
                        # Do not let Arcana wake itself from its own spoken response.
                        if not active and self.voice_state.snapshot().get("speaking"):
                            return
                        phrase = transcribe_pcm(pcm, model) if active else transcribe_wake_phrase(pcm, model)
                        if phrase:
                            self.process_text(phrase)
                    except Exception as exc:
                        self._emit("error", f"Speech recognition failed: {exc}")

                self._stop_listening = recognizer.listen_in_background(
                    source, callback, phrase_time_limit=5
                )
                self.voice_state.set_listening(True)
                self._emit("ready")
                self._ready.set()

                while not self._stop.wait(0.25):
                    with self._lock:
                        expired = self._active and time.monotonic() - self._last_activity >= SESSION_TIMEOUT_SECONDS
                        if expired:
                            self._active = False
                    if expired:
                        self._emit("session_end")
        except Exception as exc:
            message = str(exc) or "The microphone could not be started."
            with self._lock:
                self._error = message
                self._running = False
                self._active = False
            self.voice_state.set_listening(False)
            self._emit("error", message)
        finally:
            stopper = self._stop_listening
            self._stop_listening = None
            if stopper:
                try:
                    stopper(wait_for_stop=False)
                except Exception:
                    pass
            self.voice_state.set_listening(False)
            with self._lock:
                self._running = False
                self._active = False
