"""Deterministic intent routing for Arcana's first unified action engine.

This module never executes user text. It converts a small, explicit set of
natural-language patterns into typed intents that the Windows API validates
and turns into expiring confirmation proposals.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class Intent:
    kind: str
    params: dict[str, Any]
    summary: str


def understand(text: str) -> Intent | None:
    value = " ".join(text.strip().lower().split())
    if not value or len(value) > 300:
        return None

    if re.fullmatch(r"(what is my )?(system )?(volume|sound level)(\?|)", value) or value in {
        "check my volume", "how loud is my laptop"
    }:
        return Intent("status", {"target": "volume"}, "Check the current system volume.")
    if re.fullmatch(r"(what is my )?(screen )?brightness(\?|)", value) or value == "check brightness":
        return Intent("status", {"target": "brightness"}, "Check the current screen brightness.")
    if value in {"what is my battery", "check battery", "battery status", "how much battery do i have"}:
        return Intent("status", {"target": "battery"}, "Check battery and power information.")
    if value in {"check wifi", "wifi status", "am i connected to wifi", "what network am i on"}:
        return Intent("status", {"target": "wifi"}, "Check the Wi-Fi connection.")
    if value in {"check bluetooth", "bluetooth status", "is bluetooth available"}:
        return Intent("status", {"target": "bluetooth"}, "Check Bluetooth adapter status.")

    radio_match=re.fullmatch(r"(?:turn|switch|enable|disable) (wi-?fi|bluetooth) (on|off)",value)
    if radio_match:
        radio="wifi" if radio_match.group(1) in {"wifi","wi-fi"} else "bluetooth"
        enabled=radio_match.group(2)=="on"
        return Intent("system_action",{"action":"set_"+radio+"_enabled","enabled":enabled},
                      ("Enable " if enabled else "Disable ")+radio.upper()+" radio?")

    radio_match=re.fullmatch(r"(enable|disable) (wi-?fi|bluetooth)",value)
    if radio_match:
        radio="wifi" if radio_match.group(2) in {"wifi","wi-fi"} else "bluetooth"
        enabled=radio_match.group(1)=="enable"
        return Intent("system_action",{"action":"set_"+radio+"_enabled","enabled":enabled},
                      ("Enable " if enabled else "Disable ")+radio.upper()+" radio?")

    radio_match=re.fullmatch(r"turn (on|off) (wi-?fi|bluetooth)",value)
    if radio_match:
        radio="wifi" if radio_match.group(2) in {"wifi","wi-fi"} else "bluetooth"
        enabled=radio_match.group(1)=="on"
        return Intent("system_action",{"action":"set_"+radio+"_enabled","enabled":enabled},
                      ("Enable " if enabled else "Disable ")+radio.upper()+" radio?")

    match = re.fullmatch(r"(?:set )?(?:the )?(?:volume|sound)(?: to)? (\d{1,3})\s*%?", value)
    if match:
        percent = int(match.group(1))
        if 0 <= percent <= 100:
            return Intent("system_action", {"action": "set_volume", "percent": percent},
                          f"Set system volume to {percent}%.")
        return Intent("invalid", {}, "Volume must be between 0 and 100%.")
    if value in {"mute", "mute my laptop", "mute the volume", "mute sound"}:
        return Intent("system_action", {"action": "set_mute", "muted": True}, "Mute system audio.")
    if value in {"unmute", "unmute my laptop", "unmute the volume", "unmute sound"}:
        return Intent("system_action", {"action": "set_mute", "muted": False}, "Unmute system audio.")

    match = re.fullmatch(r"(?:set )?(?:screen )?brightness(?: to)? (\d{1,3})\s*%?", value)
    if match:
        percent = int(match.group(1))
        if 0 <= percent <= 100:
            return Intent("system_action", {"action": "set_brightness", "percent": percent},
                          f"Set screen brightness to {percent}%.")
        return Intent("invalid", {}, "Brightness must be between 0 and 100%.")

    settings_match = re.fullmatch(r"(?:open|show|go to|manage) (?:the )?(wifi|wi-fi|bluetooth|notification|notifications|battery)(?: settings| settings page)?", value)
    if settings_match:
        page = settings_match.group(1).replace("wi-fi", "wifi")
        action = {"wifi": "open_wifi_settings", "bluetooth": "open_bluetooth_settings",
                  "notification": "open_notification_settings", "notifications": "open_notification_settings",
                  "battery": "open_battery_settings"}[page]
        return Intent("system_action", {"action": action}, f"Open Windows {page} settings.")

    match = re.fullmatch(r"(?:open|launch|start) ([a-z0-9][a-z0-9 ._+-]{0,70})", value)
    if match:
        name = match.group(1).strip()
        if name not in {"settings", "downloads", "notes", "notepad", "calculator"}:
            return Intent("launch_app", {"query": name}, f"Find the {name} application.")
        return None

    match = re.fullmatch(r"(?:find|search for) (?:my )?(.{2,80})", value)
    if match:
        query = match.group(1).strip()
        return Intent("file_search", {"query": query}, f"Search filenames for {query}.")

    return None
