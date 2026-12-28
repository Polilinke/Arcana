"""Speech output through Windows System.Speech, run by one queued worker.

Design:
- Replies are played one at a time by a single worker thread, so they never overlap.
- A new reply supersedes the current one: anything waiting is dropped and the current
  playback is stopped. The newest answer is the one that matters.
- The text is written to a temporary UTF-8 file and read by PowerShell. It never goes on
  the command line, so long replies and special characters are safe.
- Every failure is reported with a specific message (missing PowerShell, missing voice,
  playback error), not swallowed.
"""
from __future__ import annotations

import json
import subprocess
import threading
import time
import uuid
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

from voice_state import VoiceState

PROFILE_CULTURES = {"British Male": ("en-GB", "Male"), "Russian Male": ("ru-RU", "Male")}
VOICE_NOT_FOUND_EXIT = 3
VOICE_CACHE_SECONDS = 60.0
SAPI_VISEME_MAP = {
    0: "sil", 1: "aa", 2: "aa", 3: "O", 4: "E", 5: "RR",
    6: "I", 7: "U", 8: "O", 9: "aa", 10: "O", 11: "aa",
    12: "TH", 13: "RR", 14: "nn", 15: "SS", 16: "CH",
    17: "TH", 18: "FF", 19: "DD", 20: "kk", 21: "PP",
}

MAX_UTTERANCE_CHARS = 4000
SCRIPT_NAME = "speak_text.ps1"

SPEAK_SCRIPT = r"""param([string]$TextPath, [string]$VoiceName, [int]$Rate, [int]$Volume, [string]$StatePath, [string]$ProgressPath)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$text = [System.IO.File]::ReadAllText($TextPath, [System.Text.Encoding]::UTF8)
$speaker = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $speaker.Volume = $Volume
    $speaker.Rate = $Rate
    if ($VoiceName -ne '') {
        try { $speaker.SelectVoice($VoiceName) } catch { exit 3 }
    }
    $speaker.add_SpeakStarted({ [System.IO.File]::WriteAllText($StatePath, 'speaking') })
    $speaker.add_VisemeReached({
        param($sender, $e)
        $event = @{
            viseme = [int]$e.Viseme
            durationMs = [int]$e.Duration.TotalMilliseconds
            audioPositionMs = [int]$e.AudioPosition.TotalMilliseconds
        }
        [System.IO.File]::AppendAllText($ProgressPath, (($event | ConvertTo-Json -Compress) + [Environment]::NewLine), [System.Text.Encoding]::UTF8)
    })
    $speaker.add_SpeakCompleted({ [System.IO.File]::WriteAllText($StatePath, 'completed') })
    $speaker.Speak($text)
} finally {
    $speaker.Dispose()
}
exit 0
"""

VOICE_LIST_SCRIPT = (
    "Add-Type -AssemblyName System.Speech; "
    "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer; "
    "$v=@($s.GetInstalledVoices() | ForEach-Object { "
    "[PSCustomObject]@{name=$_.VoiceInfo.Name; culture=$_.VoiceInfo.Culture.Name; "
    "gender=$_.VoiceInfo.Gender.ToString()} }); "
    "$s.Dispose(); ConvertTo-Json -InputObject $v -Compress"
)


def choose_voice(profile: str, voices: list[dict[str, str]]) -> str:
    """Return the installed voice that matches the profile's language and gender, or ''."""
    culture, gender = PROFILE_CULTURES.get(profile, PROFILE_CULTURES["British Male"])
    for voice in voices:
        if (voice.get("culture", "").lower().startswith(culture.lower())
                and voice.get("gender", "").lower() == gender.lower()
                and voice.get("name")):
            return voice["name"]
    return ""


def parse_voice_list(output: str) -> list[dict[str, str]]:
    """Parse PowerShell's JSON voice list. Bad output yields an empty list, never an exception."""
    try:
        value = json.loads(output) if output.strip() else []
    except ValueError:
        return []
    if isinstance(value, dict):
        value = [value]
    if not isinstance(value, list):
        return []
    return [
        {"name": str(item.get("name", "")), "culture": str(item.get("culture", "")), "gender": str(item.get("gender", ""))}
        for item in value if isinstance(item, dict) and item.get("name")
    ]


def query_installed_voices(powershell: str = "powershell.exe") -> list[dict[str, str]]:
    """Ask Windows which speech voices are installed. Returns [] anywhere this cannot run."""
    import sys
    if sys.platform != "win32":
        return []
    try:
        result = subprocess.run(
            [powershell, "-NoLogo", "-NoProfile", "-NonInteractive", "-Command", VOICE_LIST_SCRIPT],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
            timeout=8, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0),
        )
    except (OSError, subprocess.SubprocessError):
        return []
    if result.returncode != 0:
        return []
    return parse_voice_list(result.stdout)


def clamp(value: int, low: int, high: int) -> int:
    return max(low, min(high, int(value)))


def run_process(command: list[str], timeout: float, cancel: threading.Event) -> tuple[int, str]:
    """Run PowerShell, killing it if it is cancelled or runs past the timeout."""
    import sys
    creationflags = getattr(subprocess, "CREATE_NO_WINDOW", 0) if sys.platform == "win32" else 0
    process = subprocess.Popen(command, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, creationflags=creationflags)
    deadline = time.monotonic() + timeout
    while True:
        try:
            process.wait(timeout=0.1)
            break
        except subprocess.TimeoutExpired:
            if cancel.is_set():
                process.kill()
                process.wait()
                return -1, ""
            if time.monotonic() > deadline:
                process.kill()
                process.wait()
                return -2, "Speech took longer than expected and was stopped."
    stderr = process.stderr.read().decode("utf-8", "replace").strip() if process.stderr else ""
    return process.returncode, stderr


Runner = Callable[[list[str], float, threading.Event], tuple[int, str]]


@dataclass
class Utterance:
    text: str
    voice: str
    rate: int
    volume: int
    done: threading.Event = field(default_factory=threading.Event)
    error: str = ""


class SpeechOutput:
    def __init__(self, state: VoiceState, workdir: Path, runner: Runner = run_process,
                 query_voices: Callable[[], list[dict[str, str]]] | None = None,
                 powershell: str = "powershell.exe") -> None:
        self._state = state
        self._workdir = workdir
        self._runner = runner
        self._query_voices = query_voices or (lambda: query_installed_voices(powershell))
        self._powershell = powershell
        self._pending: deque[Utterance] = deque()
        self._condition = threading.Condition()
        self._cancel = threading.Event()
        self._busy = False
        self._worker: threading.Thread | None = None
        self._voices_lock = threading.Lock()
        self._voices: tuple[float, list[dict[str, str]]] | None = None

    # Voice lookup -------------------------------------------------------
    def installed_voices(self, refresh: bool = False) -> list[dict[str, str]]:
        with self._voices_lock:
            fresh = self._voices and time.monotonic() - self._voices[0] < VOICE_CACHE_SECONDS
            if fresh and not refresh:
                return self._voices[1]
        voices = self._query_voices()
        with self._voices_lock:
            self._voices = (time.monotonic(), voices)
        return voices

    def voice_for_profile(self, profile: str) -> str:
        return choose_voice(profile, self.installed_voices())

    # Queue --------------------------------------------------------------
    def enqueue(self, text: str, voice: str, rate: int = 0, volume: int = 100) -> Utterance:
        """Queue a reply. Returns at once; item.done is set when speech has finished or been replaced."""
        item = Utterance(
            text=text.strip()[:MAX_UTTERANCE_CHARS], voice=voice,
            rate=clamp(rate, -10, 10), volume=clamp(volume, 0, 100),
        )
        with self._condition:
            for waiting in self._pending:
                waiting.done.set()  # superseded before it was spoken
            self._pending.clear()
            if self._busy:
                self._cancel.set()  # stop the reply that is currently playing
            self._pending.append(item)
            if self._worker is None or not self._worker.is_alive():
                self._worker = threading.Thread(target=self._run, name="arcana-speech", daemon=True)
                self._worker.start()
            self._condition.notify()
        return item

    def speak_blocking(self, text: str, voice: str, rate: int = 0, volume: int = 100, timeout: float = 300) -> str:
        """Queue a reply and wait for it. Returns an error message, or '' on success."""
        item = self.enqueue(text, voice, rate, volume)
        item.done.wait(timeout)
        return item.error

    def stop(self) -> None:
        with self._condition:
            for waiting in self._pending:
                waiting.done.set()
            self._pending.clear()
            self._cancel.set()

    # Worker -------------------------------------------------------------
    def _run(self) -> None:
        while True:
            with self._condition:
                while not self._pending:
                    self._condition.wait()
                item = self._pending.popleft()
                self._busy = True
                self._cancel.clear()
            self._state.set_speech_phase("starting")
            try:
                item.error = self._play(item)
            except FileNotFoundError:
                item.error = "PowerShell isn't available on this computer, so Arcana can't speak."
            except Exception as exc:  # keep the worker alive whatever happens
                item.error = str(exc) or "Speech failed."
            finally:
                with self._condition:
                    self._busy = False
                self._state.set_speaking(False, error=item.error)
                item.done.set()

    def _play(self, item: Utterance) -> str:
        script = self._ensure_script()
        self._workdir.mkdir(parents=True, exist_ok=True)
        text_file = self._workdir / f"utterance-{uuid.uuid4().hex}.txt"
        text_file.write_text(item.text, encoding="utf-8")
        state_file = self._workdir / f"speech-state-{uuid.uuid4().hex}.txt"
        progress_file = self._workdir / f"speech-viseme-{uuid.uuid4().hex}.json"
        monitor_stop = threading.Event()

        def monitor_synthesis() -> None:
            last_phase = ""
            progress_offset = 0
            pending_progress = ""
            while not monitor_stop.wait(0.02):
                try:
                    phase = state_file.read_text(encoding="utf-8").strip()
                except OSError:
                    phase = ""
                if phase == "speaking" and last_phase != "speaking":
                    self._state.set_speaking(True)
                    last_phase = phase
                elif phase == "completed" and last_phase != "completed":
                    self._state.set_speaking(False)
                    last_phase = phase
                try:
                    progress_content = progress_file.read_text(encoding="utf-8-sig")
                    new_progress = progress_content[progress_offset:]
                    progress_offset = len(progress_content)
                except OSError:
                    new_progress = ""
                if new_progress:
                    pending_progress += new_progress
                    while "\n" in pending_progress:
                        progress_line, pending_progress = pending_progress.split("\n", 1)
                        if not progress_line.strip():
                            continue
                        try:
                            event = json.loads(progress_line)
                            viseme_id = int(event.get("viseme", 0))
                            duration_ms = int(event.get("durationMs", 100))
                            self._state.set_viseme(SAPI_VISEME_MAP.get(viseme_id, "sil"), duration_ms)
                        except (TypeError, ValueError, json.JSONDecodeError):
                            pass

        monitor = threading.Thread(target=monitor_synthesis, name="arcana-speech-state", daemon=True)
        monitor.start()
        try:
            command = [
                self._powershell, "-NoLogo", "-NoProfile", "-NonInteractive",
                "-ExecutionPolicy", "Bypass", "-File", str(script),
                "-TextPath", str(text_file), "-VoiceName", item.voice,
                "-Rate", str(item.rate), "-Volume", str(item.volume),
                "-StatePath", str(state_file), "-ProgressPath", str(progress_file),
            ]
            timeout = 30 + len(item.text) / 8
            code, stderr = self._runner(command, timeout, self._cancel)
        finally:
            monitor_stop.set()
            monitor.join(timeout=0.2)
            state_file.unlink(missing_ok=True)
            progress_file.unlink(missing_ok=True)
            text_file.unlink(missing_ok=True)
        if self._cancel.is_set():
            return ""  # replaced by a newer reply: not an error
        if code == 0:
            return ""
        if code == VOICE_NOT_FOUND_EXIT:
            return f"Windows couldn't select the voice '{item.voice or 'default'}'. Check the voice in Windows Settings."
        return stderr or f"Windows speech stopped with exit code {code}."

    def _ensure_script(self) -> Path:
        self._workdir.mkdir(parents=True, exist_ok=True)
        path = self._workdir / SCRIPT_NAME
        if not path.exists() or path.read_text(encoding="utf-8") != SPEAK_SCRIPT:
            path.write_text(SPEAK_SCRIPT, encoding="utf-8")
        return path
