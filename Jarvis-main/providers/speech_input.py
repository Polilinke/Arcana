"""Offline speech recognition with Vosk. Audio is processed on this computer.

The recogniser and the audio source are passed in, so the logic can be tested without a
microphone or the real model. Only the offline model is downloaded, once, from the
official Vosk site, and extracted through a safety check.
"""
from __future__ import annotations

import json
import os
import shutil
import tempfile
import threading
import urllib.request
import zipfile
from pathlib import Path, PurePosixPath
from typing import Any

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("ARCANA_DATA_DIR", PROJECT_DIR / "data")).expanduser()
MODEL_NAME = "vosk-model-small-en-in-0.4"
MODEL_URL = f"https://alphacephei.com/vosk/models/{MODEL_NAME}.zip"
MODEL_DOWNLOAD_LIMIT = 100 * 1024 * 1024
MODEL_EXTRACT_LIMIT = 300 * 1024 * 1024
SAMPLE_RATE = 16000
INSTALL_HINT = ("Voice recognition packages are missing. Reinstall with "
                "python -m pip install -r requirements-tauri.txt (Tauri) or requirements.txt (Qt).")

_model: Any = None
_model_lock = threading.Lock()


def model_dir(data_dir: Path = DATA_DIR) -> Path:
    return data_dir / MODEL_NAME


def model_installed(data_dir: Path = DATA_DIR) -> bool:
    return (model_dir(data_dir) / "conf").is_dir()


def extract_model_archive(archive_path: Path, staging: Path, limit: int = MODEL_EXTRACT_LIMIT) -> Path:
    """Extract the model zip safely and return the unpacked folder."""
    root = staging.resolve()
    with zipfile.ZipFile(archive_path) as archive:
        if sum(item.file_size for item in archive.infolist()) > limit:
            raise RuntimeError("The speech model archive is larger than expected.")
        for item in archive.infolist():
            member = PurePosixPath(item.filename)
            destination = (staging / Path(*member.parts)).resolve()
            if member.is_absolute() or ".." in member.parts or not destination.is_relative_to(root):
                raise RuntimeError("The speech model archive contains an unsafe path.")
        archive.extractall(staging)
    unpacked = staging / MODEL_NAME
    if not (unpacked / "conf").is_dir():
        raise RuntimeError("The downloaded speech model is incomplete.")
    return unpacked


def download_model(url: str, target: Path, limit: int = MODEL_DOWNLOAD_LIMIT) -> None:
    request = urllib.request.Request(url, headers={"User-Agent": "Arcana/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=30) as response, target.open("wb") as handle:
            total = 0
            while True:
                chunk = response.read(1024 * 1024)
                if not chunk:
                    break
                total += len(chunk)
                if total > limit:
                    raise RuntimeError("The voice model download was larger than expected.")
                handle.write(chunk)
    except RuntimeError:
        raise
    except Exception as exc:
        raise RuntimeError(f"Couldn't download the offline speech model: {exc}") from exc


def ensure_model(data_dir: Path = DATA_DIR, url: str = MODEL_URL) -> Path:
    """Return the model folder, downloading and extracting it first if needed."""
    target = model_dir(data_dir)
    if (target / "conf").is_dir():
        return target
    data_dir.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="arcana-vosk-", dir=data_dir) as temp:
        temp_dir = Path(temp)
        archive = temp_dir / "model.zip"
        download_model(url, archive)
        staging = temp_dir / "extracted"
        staging.mkdir()
        unpacked = extract_model_archive(archive, staging)
        if target.exists():
            shutil.rmtree(target)
        shutil.move(str(unpacked), str(target))
    return target


def load_model(data_dir: Path = DATA_DIR) -> Any:
    global _model
    with _model_lock:
        if _model is not None:
            return _model
        try:
            from vosk import Model
        except ImportError as exc:
            raise RuntimeError(INSTALL_HINT) from exc
        path = ensure_model(data_dir)
        try:
            _model = Model(str(path))
        except Exception as exc:
            raise RuntimeError(f"Couldn't load the offline speech model: {exc}") from exc
        return _model


def transcribe_pcm(pcm: bytes, model: Any, decoder_factory: Any = None, rate: int = SAMPLE_RATE) -> str:
    """Turn 16-bit mono PCM into text. Returns '' when nothing was recognised."""
    if decoder_factory is None:
        try:
            from vosk import KaldiRecognizer
        except ImportError as exc:
            raise RuntimeError(INSTALL_HINT) from exc
        decoder_factory = KaldiRecognizer
    decoder = decoder_factory(model, rate)
    decoder.AcceptWaveform(pcm)
    return json.loads(decoder.FinalResult()).get("text", "").strip()


def listen_once(timeout: float = 8, phrase_limit: float = 25) -> str:
    """Record one phrase from the microphone and return what was said."""
    try:
        import speech_recognition as sr
    except ImportError as exc:
        raise RuntimeError(INSTALL_HINT) from exc
    model = load_model()
    recognizer = sr.Recognizer()
    try:
        with sr.Microphone(sample_rate=SAMPLE_RATE) as source:
            recognizer.adjust_for_ambient_noise(source, duration=0.4)
            audio = recognizer.listen(source, timeout=timeout, phrase_time_limit=phrase_limit)
    except sr.WaitTimeoutError:
        raise RuntimeError("I didn't hear a phrase. Press Listen and try again.") from None
    except OSError as exc:
        raise RuntimeError(f"Couldn't open the microphone: {exc}") from exc
    text = transcribe_pcm(audio.get_raw_data(convert_rate=SAMPLE_RATE, convert_width=2), model)
    if not text:
        raise RuntimeError("I couldn't make out those words. Please try again.")
    return text
