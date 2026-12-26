"""Local API routes for permission-aware Windows integration."""
from __future__ import annotations

import asyncio
from typing import Any, Literal

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, Field

from windows import integration
from windows import system_controls

router = APIRouter()
actions = integration.IntegrationActions()


class ActionProposal(BaseModel):
    kind: Literal["launch_app", "window", "open_path", "system_action"]
    app_id: str | None = Field(default=None, max_length=64)
    window_id: int | None = None
    action: str | None = Field(default=None, max_length=40)
    path: str | None = Field(default=None, max_length=1000)
    percent: int | None = Field(default=None, ge=0, le=100)
    muted: bool | None = None


class ClipboardPermission(BaseModel):
    enabled: bool


class ClipboardText(BaseModel):
    text: str = Field(max_length=20000)


def _description(body: ActionProposal) -> str:
    if body.kind == "launch_app":
        return "Launch the selected Start Menu application?"
    if body.kind == "window":
        return f"{(body.action or 'change').capitalize()} the selected window?"
    if body.kind == "open_path":
        return "Open the selected file or folder?"
    labels = {"set_volume": "Change system volume", "set_mute": "Change mute state",
              "set_brightness": "Change screen brightness", "open_wifi_settings": "Open Wi-Fi settings",
              "open_bluetooth_settings": "Open Bluetooth settings",
              "open_notification_settings": "Open notification settings",
              "open_battery_settings": "Open battery settings"}
    return labels.get(body.action or "", "Perform a Windows action") + "?"


@router.get("/windows/system")
async def windows_system() -> dict[str, Any]:
    try:
        return await asyncio.to_thread(integration.system_status)
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/windows/apps")
async def windows_apps(q: str = Query(default="", max_length=80)) -> dict[str, Any]:
    return {"items": await asyncio.to_thread(integration.list_applications, q)}


@router.get("/windows/files")
async def windows_files(q: str = Query(default="", max_length=100),
                        limit: int = Query(default=40, ge=1, le=100)) -> dict[str, Any]:
    return {"items": await asyncio.to_thread(integration.search_files, q, limit)}


@router.get("/windows/windows")
async def windows_list() -> dict[str, Any]:
    try:
        return {"items": await asyncio.to_thread(integration.list_windows)}
    except Exception as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.get("/windows/controls/status")
async def windows_controls_status() -> dict[str, Any]:
    return await asyncio.to_thread(system_controls.controls_status)


@router.post("/windows/actions/propose")
async def propose_windows_action(body: ActionProposal) -> dict[str, Any]:
    payload: dict[str, Any] = {}
    if body.kind == "launch_app":
        if not body.app_id:
            raise HTTPException(status_code=422, detail="An application ID is required.")
        payload["app_id"] = body.app_id
    elif body.kind == "window":
        if body.window_id is None or body.action not in {"focus", "minimise", "maximise", "restore"}:
            raise HTTPException(status_code=422, detail="A valid window and action are required.")
        payload.update(window_id=body.window_id, action=body.action)
    elif body.kind == "open_path":
        if not body.path:
            raise HTTPException(status_code=422, detail="A file or folder path is required.")
        payload["path"] = body.path
    else:
        allowed = {"set_volume", "set_mute", "set_brightness", "open_wifi_settings",
                   "open_bluetooth_settings", "open_notification_settings", "open_battery_settings"}
        if body.action not in allowed:
            raise HTTPException(status_code=422, detail="Unsupported Windows control.")
        payload["action"] = body.action
        if body.percent is not None:
            payload["percent"] = body.percent
        if body.muted is not None:
            payload["muted"] = body.muted
    proposal = actions.propose(body.kind, payload)
    return {**proposal, "description": _description(body)}


@router.post("/windows/actions/{token}/confirm")
async def confirm_windows_action(token: str) -> dict[str, str]:
    try:
        return {"message": await asyncio.to_thread(actions.confirm, token)}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/windows/permissions/clipboard")
async def clipboard_permission(body: ClipboardPermission) -> dict[str, bool]:
    actions.clipboard_enabled = body.enabled
    return {"enabled": actions.clipboard_enabled}


@router.get("/windows/clipboard")
async def clipboard_read() -> dict[str, str]:
    if not actions.clipboard_enabled:
        raise HTTPException(status_code=403, detail="Enable clipboard permission for this session first.")
    try:
        return {"text": await asyncio.to_thread(integration.read_clipboard)}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.put("/windows/clipboard")
async def clipboard_write(body: ClipboardText) -> dict[str, bool]:
    if not actions.clipboard_enabled:
        raise HTTPException(status_code=403, detail="Enable clipboard permission for this session first.")
    try:
        await asyncio.to_thread(integration.write_clipboard, body.text)
        return {"updated": True}
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
