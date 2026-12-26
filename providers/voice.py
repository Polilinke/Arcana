"""Compatibility facade for the Qt app and the legacy API.

The real work lives in speech_output.py (speaking) and speech_input.py (listening).
These names are kept so existing imports keep working.
"""
from __future__ import annotations

from pathlib import Path

from providers.speech_input import DATA_DIR, listen_once
from providers.speech_output import SpeechOutput
from voice_state import VoiceState

__all__ = ["speak", "listen_once", "default_output"]

_output: SpeechOutput | None = None


def default_output() -> SpeechOutput:
    global _output
    if _output is None:
        _output = SpeechOutput(VoiceState(), Path(DATA_DIR) / "voice")
    return _output


def speak(text: str, voice_name: str = "", rate: int = 0, volume: int = 100) -> None:
    """Speak and wait until finished. Raises RuntimeError with a clear message on failure."""
    if not text.strip():
        return
    error = default_output().speak_blocking(text, voice_name, rate, volume)
    if error:
        raise RuntimeError(error)
