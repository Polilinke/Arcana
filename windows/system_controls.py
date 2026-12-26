"""Safe, bounded Windows controls. Commands are fixed; user text is never passed to a shell."""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tempfile
from html.parser import HTMLParser
from pathlib import Path
from typing import Any

IS_WINDOWS = sys.platform == "win32"


def _windows_only() -> None:
    if not IS_WINDOWS:
        raise RuntimeError("This control is available on Windows only.")


def _run(args: list[str], timeout: int = 8) -> str:
    _windows_only()
    try:
        result = subprocess.run(args, capture_output=True, text=True, encoding="utf-8",
                                errors="replace", timeout=timeout, check=False,
                                creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise RuntimeError("Windows did not respond to the system query.") from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip()
        raise RuntimeError(detail[:240] or "Windows rejected the system request.")
    return result.stdout.strip()


def _powershell(script: str, timeout: int = 8) -> str:
    # Only module-authored, constant scripts reach this function.
    return _run(["powershell.exe", "-NoLogo", "-NoProfile", "-NonInteractive",
                 "-ExecutionPolicy", "Bypass", "-Command", script], timeout)


def get_volume() -> dict[str, Any]:
    _windows_only()
    try:
        from comtypes import CoInitialize, CoUninitialize
        CoInitialize()
        try:
            from pycaw.pycaw import AudioUtilities
            endpoint = AudioUtilities.GetSpeakers().EndpointVolume
            return {"available": True, "percent": round(endpoint.GetMasterVolumeLevelScalar() * 100),
                    "muted": bool(endpoint.GetMute())}
        finally:
            CoUninitialize()
    except Exception:
        return {"available": False, "percent": None, "muted": None,
                "reason": "Windows audio endpoint control is unavailable."}


def set_volume(percent: int | None = None, muted: bool | None = None) -> str:
    _windows_only()
    if percent is not None and not 0 <= int(percent) <= 100:
        raise ValueError("Volume must be between 0 and 100.")
    if muted is not None and not isinstance(muted, bool):
        raise ValueError("Mute state must be true or false.")
    try:
        from comtypes import CoInitialize, CoUninitialize
        CoInitialize()
        try:
            from pycaw.pycaw import AudioUtilities
            endpoint = AudioUtilities.GetSpeakers().EndpointVolume
            if percent is not None:
                endpoint.SetMasterVolumeLevelScalar(int(percent) / 100.0, None)
            if muted is not None:
                endpoint.SetMute(muted, None)
            return "Audio settings updated."
        finally:
            CoUninitialize()
    except Exception as exc:
        raise RuntimeError("Windows audio control is unavailable on this device.") from exc


def get_brightness() -> dict[str, Any]:
    _windows_only()
    try:
        raw = _powershell("(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness | Select-Object -First 1 -ExpandProperty CurrentBrightness)")
        value = int(raw.splitlines()[-1])
        return {"available": True, "percent": max(0, min(100, value))}
    except Exception:
        return {"available": False, "percent": None, "reason": "Brightness control is not exposed by this display (external monitors may not support it)."}


def set_brightness(percent: int) -> str:
    _windows_only()
    value = int(percent)
    if not 0 <= value <= 100:
        raise ValueError("Brightness must be between 0 and 100.")
    script = f"(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods).WmiSetBrightness(1, {value})"
    try:
        _powershell(script)
        return f"Brightness set to {value}%."
    except Exception as exc:
        raise RuntimeError("Windows brightness control is unavailable for this display.") from exc


def _radio_info(kind_name: str, enabled: bool | None = None) -> dict[str, Any]:
    _windows_only()
    try:
        import asyncio
        from winsdk.windows.devices.radios import Radio, RadioState, RadioAccessStatus, RadioKind
        async def operation():
            radios=await Radio.get_radios_async()
            enum_name="WIFI" if kind_name=="wifi" else "BLUETOOTH"
            enum_title="WiFi" if kind_name=="wifi" else "Bluetooth"
            target_kind=getattr(RadioKind,enum_name,None) or getattr(RadioKind,enum_title,None)
            target=next((radio for radio in radios if (radio.kind==target_kind if target_kind is not None else kind_name in str(radio.kind).casefold())),None)
            if target is None:
                return {"available":False,"enabled":None,"reason":"No matching radio was found."}
            if enabled is None:
                return {"available":True,"enabled":str(target.state).casefold().endswith("on")}
            state=getattr(RadioState,"ON",None) or getattr(RadioState,"On",None)
            if not enabled: state=getattr(RadioState,"OFF",None) or getattr(RadioState,"Off",None)
            if state is None: raise RuntimeError("Windows radio state API is unavailable.")
            result=await target.set_state_async(state)
            if result != RadioAccessStatus.ALLOWED:
                raise RuntimeError("Windows denied permission to change this radio state.")
            return {"available":True,"enabled":enabled}
        return asyncio.run(operation())
    except ImportError:
        return {"available":False,"enabled":None,"reason":"Install the optional winsdk package to control the radio directly."}
    except Exception as exc:
        return {"available":False,"enabled":None,"reason":str(exc)[:200]}


def set_wifi_enabled(enabled: bool) -> str:
    result=_radio_info("wifi",bool(enabled))
    if not result.get("available"): raise RuntimeError(result.get("reason","Wi-Fi radio control is unavailable."))
    return "Wi-Fi radio enabled." if enabled else "Wi-Fi radio disabled."


def set_bluetooth_enabled(enabled: bool) -> str:
    result=_radio_info("bluetooth",bool(enabled))
    if not result.get("available"): raise RuntimeError(result.get("reason","Bluetooth radio control is unavailable."))
    return "Bluetooth radio enabled." if enabled else "Bluetooth radio disabled."


def get_wifi_status() -> dict[str, Any]:
    _windows_only()
    try:
        output = _run(["netsh.exe", "wlan", "show", "interfaces"])
        state = re.search(r"(?im)^\s*State\s*:\s*(.+)$", output)
        ssid = re.search(r"(?im)^\s*SSID\s*:\s*(.+)$", output)
        radio=_radio_info("wifi")
        return {"available": True, "connected": bool(state and state.group(1).strip().casefold() == "connected"),
                "ssid": ssid.group(1).strip()[:100] if ssid else None,"radio_enabled":radio.get("enabled"),
                "radio_control_available":radio.get("available",False)}
    except Exception:
        return {"available": False, "connected": None, "ssid": None,"radio_enabled":None,"radio_control_available":False}


def get_bluetooth_status() -> dict[str, Any]:
    _windows_only()
    try:
        raw = _powershell("$d = Get-PnpDevice -Class Bluetooth -ErrorAction SilentlyContinue | Where-Object { $_.Status -eq 'OK' } | Select-Object -First 1; if ($d) { $d.FriendlyName }")
        radio=_radio_info("bluetooth")
        return {"available": True, "adapter_present": bool(raw), "adapter": raw[:100] if raw else None,
                "radio_enabled":radio.get("enabled"),"radio_control_available":radio.get("available",False)}
    except Exception:
        return {"available": False, "adapter_present": None, "adapter": None,"radio_enabled":None,"radio_control_available":False}


def get_power_plan() -> dict[str, Any]:
    try:
        output = _run(["powercfg.exe", "/getactivescheme"])
        match = re.search(r"\((.*?)\)", output)
        return {"available": True, "name": match.group(1) if match else output[:160]}
    except Exception:
        return {"available": False, "name": None}


class _BatteryCells(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.cells: list[str] = []
        self.in_cell = False
        self.current = ""

    def handle_starttag(self, tag, attrs):
        if tag.lower() in {"td", "th"}:
            self.in_cell = True
            self.current = ""

    def handle_data(self, data):
        if self.in_cell:
            self.current += data

    def handle_endtag(self, tag):
        if tag.lower() in {"td", "th"} and self.in_cell:
            self.cells.append(" ".join(self.current.split()).upper())
            self.in_cell = False


def get_battery_health() -> dict[str, Any]:
    _windows_only()
    handle = None
    try:
        handle = tempfile.NamedTemporaryFile(prefix="arcana-battery-", suffix=".html", delete=False)
        report = Path(handle.name)
        handle.close()
        _run(["powercfg.exe", "/batteryreport", "/output", str(report)], timeout=15)
        parser = _BatteryCells()
        parser.feed(report.read_text(encoding="utf-8", errors="replace"))
        design = full = None
        for index, cell in enumerate(parser.cells[:-1]):
            if cell == "DESIGN CAPACITY":
                design = parser.cells[index + 1]
            elif cell == "FULL CHARGE CAPACITY":
                full = parser.cells[index + 1]
        def number(value: str | None) -> int | None:
            if not value:
                return None
            match = re.search(r"[\d,]+", value)
            return int(match.group(0).replace(",", "")) if match else None
        design_n, full_n = number(design), number(full)
        health = round(full_n / design_n * 100) if design_n and full_n else None
        return {"available": bool(health), "design_capacity_mwh": design_n,
                "full_charge_capacity_mwh": full_n, "health_percent": health}
    except Exception:
        return {"available": False, "design_capacity_mwh": None,
                "full_charge_capacity_mwh": None, "health_percent": None,
                "reason": "Battery health data is unavailable; some PCs do not expose a battery report."}
    finally:
        if handle is not None:
            try:
                Path(handle.name).unlink(missing_ok=True)
            except OSError:
                pass


def open_settings(page: str) -> str:
    _windows_only()
    pages = {"wifi": "ms-settings:network-wifi", "bluetooth": "ms-settings:bluetooth",
             "notifications": "ms-settings:notifications", "battery": "ms-settings:batterysaver"}
    if page not in pages:
        raise ValueError("Unsupported Windows Settings page.")
    os.startfile(pages[page])  # type: ignore[attr-defined]
    return f"Opened Windows {page} settings."


def open_search_result(path_value: str) -> str:
    _windows_only()
    from windows.integration import _search_roots
    try:
        candidate = Path(path_value).expanduser().resolve(strict=True)
    except OSError as exc:
        raise ValueError("That file or folder no longer exists.") from exc
    allowed = False
    for root in _search_roots():
        try:
            candidate.relative_to(root.resolve())
            allowed = True
            break
        except (ValueError, OSError):
            continue
    if not allowed or not (candidate.is_file() or candidate.is_dir()):
        raise ValueError("That item is outside Arcana's searchable folders or no longer exists.")
    os.startfile(str(candidate))  # type: ignore[attr-defined]
    return f"Opened {candidate.name or str(candidate)}."


def controls_status() -> dict[str, Any]:
    if not IS_WINDOWS:
        return {"available": False, "message": "Windows controls are available only on Windows."}
    return {"available": True, "volume": get_volume(), "brightness": get_brightness(),
            "wifi": get_wifi_status(), "bluetooth": get_bluetooth_status(),
            "battery_health": get_battery_health(), "power_plan": get_power_plan()}


def perform_action(action: str, payload: dict[str, Any]) -> str:
    if action == "set_volume" and payload.get("percent") is None:
        raise ValueError("A volume percentage is required.")
    if action == "set_mute" and payload.get("muted") is None:
        raise ValueError("A mute state is required.")
    if action == "set_brightness" and payload.get("percent") is None:
        raise ValueError("A brightness percentage is required.")
    if action in {"set_wifi_enabled","set_bluetooth_enabled"} and not isinstance(payload.get("enabled"),bool):
        raise ValueError("A radio enabled state is required.")
    actions = {
        "set_volume": lambda: set_volume(percent=payload.get("percent")),
        "set_mute": lambda: set_volume(muted=payload.get("muted")),
        "set_brightness": lambda: set_brightness(payload.get("percent")),
        "set_wifi_enabled": lambda: set_wifi_enabled(bool(payload.get("enabled"))),
        "set_bluetooth_enabled": lambda: set_bluetooth_enabled(bool(payload.get("enabled"))),
        "open_wifi_settings": lambda: open_settings("wifi"),
        "open_bluetooth_settings": lambda: open_settings("bluetooth"),
        "open_notification_settings": lambda: open_settings("notifications"),
        "open_battery_settings": lambda: open_settings("battery"),
        "open_path": lambda: open_search_result(str(payload.get("path", ""))),
    }
    if action not in actions:
        raise ValueError("Unsupported Windows control.")
    return actions[action]()
