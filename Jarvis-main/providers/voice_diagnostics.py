"""A checklist that says exactly which part of voice is working and which is missing."""
from __future__ import annotations

import importlib.util
import shutil
import sys
from pathlib import Path
from typing import Callable

from providers.speech_input import DATA_DIR, MODEL_NAME, model_installed
from providers.speech_output import choose_voice


def _default_module_available(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def _default_microphones() -> list[str]:
    import speech_recognition as sr
    return list(sr.Microphone.list_microphone_names())


def run_diagnostics(
    profile: str,
    voices: list[dict[str, str]],
    data_dir: Path = DATA_DIR,
    module_available: Callable[[str], bool] = _default_module_available,
    microphones: Callable[[], list[str]] = _default_microphones,
    platform: str = sys.platform,
    which: Callable[[str], str | None] = shutil.which,
) -> list[dict[str, object]]:
    checks: list[dict[str, object]] = []

    def check(name: str, ok: bool, detail: str) -> None:
        checks.append({"name": name, "ok": bool(ok), "detail": detail})

    check("Windows", platform == "win32",
          "Running on Windows." if platform == "win32" else "Speech output needs Windows; this computer is not Windows.")
    powershell = which("powershell.exe")
    check("PowerShell", bool(powershell),
          "Found." if powershell else "PowerShell wasn't found, so Arcana can't speak.")

    chosen = choose_voice(profile, voices)
    check("Installed voices", bool(voices),
          f"{len(voices)} voice(s) installed." if voices else
          "No speech voices were found. Add one in Windows Settings > Time & language > Speech.")
    check(f"Voice for {profile}", bool(chosen),
          f"Using '{chosen}'." if chosen else
          f"No male {profile.split()[0]} voice is installed. Add the matching language in Windows Settings.")

    packages = module_available("speech_recognition") and module_available("vosk")
    check("Speech input packages", packages,
          "Installed." if packages else "Missing. Run python -m pip install -r requirements-tauri.txt.")
    installed = model_installed(data_dir)
    check("Offline speech model", installed,
          f"{MODEL_NAME} is installed." if installed else
          "Not downloaded yet. It downloads once, the first time you use the microphone.")

    if packages:
        try:
            names = microphones()
            check("Microphone", bool(names),
                  f"{len(names)} input device(s) found." if names else "No microphone was found.")
        except Exception as exc:
            check("Microphone", False, f"Couldn't query microphones: {exc}")
    else:
        check("Microphone", False, "Needs the speech input packages first.")
    return checks
