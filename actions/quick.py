"""Quick actions with confirmation.

Safety rules:
- Only the actions in ACTIONS can run. Your text never becomes a command.
- Every action is proposed first and runs only when you confirm it.
- A proposal expires after two minutes, so an old card can't fire later.
- Programs are started with fixed paths and argument lists, never through a shell.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

PROPOSAL_LIFETIME = 120.0
MIN_TIMER_SECONDS = 1
MAX_TIMER_SECONDS = 24 * 60 * 60
MAX_PENDING = 20

Launcher = Callable[[list[str]], None]
Scheduler = Callable[[float, Callable[[], None]], Any]


def _windows_launch(command: list[str]) -> None:
    subprocess.Popen(command, close_fds=True)  # fixed program, argument list, no shell


def _folder_open(path: Path) -> None:
    os.startfile(str(path))  # type: ignore[attr-defined]


def _default_scheduler(seconds: float, callback: Callable[[], None]) -> Any:
    timer = threading.Timer(seconds, callback)
    timer.daemon = True
    timer.start()
    return timer


@dataclass
class Proposal:
    id: str
    key: str
    label: str
    description: str
    params: dict[str, Any]
    created: float = field(default_factory=time.monotonic)


def _duration_seconds(amount: int, unit: str) -> int:
    if unit.startswith("h"):
        return amount * 3600
    if unit.startswith("m"):
        return amount * 60
    return amount


class QuickActions:
    def __init__(self, launch: Launcher | None = None, schedule: Scheduler | None = None,
                 on_timer_done: Callable[[str], None] | None = None, platform: str = sys.platform,
                 downloads: Path | None = None) -> None:
        self._launch = launch or _windows_launch
        self._open_folder = _folder_open
        self._schedule = schedule or _default_scheduler
        self._on_timer_done = on_timer_done or (lambda label: None)
        self._platform = platform
        self._downloads = downloads or Path.home() / "Downloads"
        self._pending: dict[str, Proposal] = {}
        self._lock = threading.Lock()
        self.timers: list[Any] = []

    # Matching ------------------------------------------------------------
    @staticmethod
    def match(text: str) -> tuple[str, dict[str, Any]] | None:
        """Return (action key, params) for a recognised request, or None for ordinary chat."""
        phrase = re.sub(r"[^a-z0-9 ]", " ", text.lower())
        phrase = " ".join(phrase.split())
        if re.fullmatch(r"(open|launch|start) (the )?(notes|notepad)( app)?", phrase):
            return "open_notes", {}
        if re.fullmatch(r"(open|launch|start) (the )?calculator( app)?", phrase):
            return "open_calculator", {}
        if re.fullmatch(r"(open|launch|show) (the )?settings", phrase):
            return "open_settings", {}
        if re.fullmatch(r"(open|show) (my |the )?downloads( folder)?", phrase):
            return "open_downloads", {}
        timer = re.fullmatch(r"set (a |an )?timer (for )?(\d{1,5}) ?(seconds?|secs?|minutes?|mins?|hours?|hrs?)", phrase)
        if timer:
            seconds = _duration_seconds(int(timer.group(3)), timer.group(4))
            if MIN_TIMER_SECONDS <= seconds <= MAX_TIMER_SECONDS:
                return "set_timer", {"seconds": seconds}
            return "set_timer_invalid", {}
        return None

    LABELS = {
        "open_notes": ("Open Notes", "Open the Notepad app."),
        "open_calculator": ("Open Calculator", "Open the Calculator app."),
        "open_settings": ("Open Settings", "Open Windows Settings."),
        "open_downloads": ("Open Downloads", "Open your Downloads folder."),
    }

    # Proposals -----------------------------------------------------------
    def propose(self, text: str) -> dict[str, Any] | None:
        """Describe what would happen. Nothing runs here."""
        matched = self.match(text)
        if matched is None:
            return None
        key, params = matched
        if key == "set_timer_invalid":
            return {"matched": True, "invalid": True,
                    "message": "Timers must be between 1 second and 24 hours."}
        if key == "set_timer":
            minutes = params["seconds"] / 60
            label = "Set a timer"
            description = f"Set a timer for {params['seconds']} seconds ({minutes:g} minutes). Arcana will say when it's done."
        else:
            label, description = self.LABELS[key]
        proposal = Proposal(id=uuid.uuid4().hex, key=key, label=label, description=description, params=params)
        with self._lock:
            self._expire()
            if len(self._pending) >= MAX_PENDING:
                self._pending.pop(next(iter(self._pending)))
            self._pending[proposal.id] = proposal
        return {"matched": True, "invalid": False, "id": proposal.id, "label": label,
                "description": description, "expires_in": int(PROPOSAL_LIFETIME)}

    def _expire(self) -> None:
        now = time.monotonic()
        for key in [k for k, p in self._pending.items() if now - p.created > PROPOSAL_LIFETIME]:
            del self._pending[key]

    def cancel(self, proposal_id: str) -> bool:
        with self._lock:
            return self._pending.pop(proposal_id, None) is not None

    def confirm(self, proposal_id: str) -> str:
        """Run a confirmed proposal once. Raises ValueError with a plain message if it can't run."""
        with self._lock:
            self._expire()
            proposal = self._pending.pop(proposal_id, None)
        if proposal is None:
            raise ValueError("That action has expired or was already handled. Ask again to see it.")
        if self._platform != "win32":
            raise ValueError("Quick actions only work on Windows.")
        if proposal.key == "open_notes":
            self._launch(["notepad.exe"])
            return "Opened Notes."
        if proposal.key == "open_calculator":
            self._launch(["calc.exe"])
            return "Opened Calculator."
        if proposal.key == "open_settings":
            self._launch(["explorer.exe", "ms-settings:"])
            return "Opened Settings."
        if proposal.key == "open_downloads":
            self._open_folder(self._downloads)
            return "Opened your Downloads folder."
        if proposal.key == "set_timer":
            seconds = float(proposal.params["seconds"])
            self.timers.append(self._schedule(seconds, lambda: self._on_timer_done("Your timer is done.")))
            return f"Timer set for {int(seconds)} seconds. I'll let you know when it's done."
        raise ValueError("Unknown action.")
