"""Strict, two-pass local wake-word verification using Vosk.

The first pass uses a tiny phrase grammar; only a likely wake phrase triggers a
second unrestricted decode. No audio leaves the device.
"""
from __future__ import annotations

import json
import re
from typing import Any, Callable

from providers.speech_input import SAMPLE_RATE, transcribe_pcm

# [unk] lets the grammar tolerate words spoken immediately after the wake phrase.
# The unrestricted second pass must independently confirm the leading wake phrase.
WAKE_GRAMMAR = json.dumps(["arcana", "hey arcana", "[unk]"])
WAKE_PATTERN = re.compile(r"^(?:hey\s+)?arcana(?:\b|$)", re.IGNORECASE)


def normalise_wake_text(value: str) -> str:
    return " ".join(re.sub(r"[^a-z0-9 ]", " ", value.lower()).split())


def is_wake_candidate(value: str) -> bool:
    return bool(WAKE_PATTERN.match(normalise_wake_text(value)))


def transcribe_wake_phrase(
    pcm: bytes,
    model: Any,
    recognizer_factory: Callable[..., Any] | None = None,
    full_transcriber: Callable[[bytes, Any], str] = transcribe_pcm,
    rate: int = SAMPLE_RATE,
) -> str:
    """Return a full transcript only when grammar and full decoding agree on the wake word."""
    if recognizer_factory is None:
        try:
            from vosk import KaldiRecognizer
        except ImportError as exc:
            raise RuntimeError("Vosk is required for local wake-word detection.") from exc
        recognizer_factory = KaldiRecognizer

    candidate_recognizer = recognizer_factory(model, rate, WAKE_GRAMMAR)
    candidate_recognizer.AcceptWaveform(pcm)
    candidate = json.loads(candidate_recognizer.FinalResult()).get("text", "")
    if not is_wake_candidate(candidate):
        return ""

    # A constrained grammar can overfit ambiguous sounds. Confirm with the full
    # language model before activating the assistant or forwarding any transcript.
    try:
        confirmed = full_transcriber(pcm, model)
    except Exception:
        return ""
    return confirmed if is_wake_candidate(confirmed) else ""
