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
    enabled: bool | None = None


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
              "set_brightness": "Change screen brightness", "set_wifi_enabled": "Change Wi-Fi radio state",
              "set_bluetooth_enabled": "Change Bluetooth radio state", "open_wifi_settings": "Open Wi-Fi settings",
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
        allowed = {"set_volume", "set_mute", "set_brightness", "set_wifi_enabled", "set_bluetooth_enabled", "open_wifi_settings",
                   "open_bluetooth_settings", "open_notification_settings", "open_battery_settings"}
        if body.action not in allowed:
            raise HTTPException(status_code=422, detail="Unsupported Windows control.")
        payload["action"] = body.action
        if body.percent is not None:
            payload["percent"] = body.percent
        if body.muted is not None:
            payload["muted"] = body.muted
        if body.enabled is not None:
            payload["enabled"] = body.enabled
        if body.action in {"set_wifi_enabled","set_bluetooth_enabled"} and body.enabled is None:
            raise HTTPException(status_code=422,detail="A radio enabled state is required.")
    proposal = actions.propose(body.kind, payload)
    return {**proposal, "description": _description(body)}


@router.post("/windows/actions/{token}/cancel")
async def cancel_windows_action(token: str) -> dict[str, bool]:
    return {"cancelled": actions.cancel(token)}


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


@router.post("/windows/intelligence/route")
async def route_intelligence_intent(body: dict[str, Any]) -> dict[str, Any]:
    """Understand a bounded natural-language request and propose a safe local action."""
    from intelligence.action_engine import understand

    text = str(body.get("text", "")).strip()
    if not text or len(text) > 300:
        raise HTTPException(status_code=422, detail="Enter a request of up to 300 characters.")
    intent = understand(text)
    if intent is None:
        return {"matched": False}
    if intent.kind == "invalid":
        return {"matched": True, "type": "message", "message": intent.summary}
    if intent.kind == "status":
        status = await asyncio.to_thread(system_controls.controls_status)
        target = intent.params["target"]
        if target == "battery":
            result = {"battery": (await asyncio.to_thread(integration.system_status)).get("battery"),
                      "battery_health": status.get("battery_health"), "power_plan": status.get("power_plan")}
        else:
            result = status.get(target, {"available": False})
        return {"matched": True, "type": "status", "summary": intent.summary, "result": result}
    if intent.kind == "file_search":
        items = await asyncio.to_thread(integration.search_files, intent.params["query"], 8)
        return {"matched": True, "type": "search", "summary": intent.summary, "items": items}
    if intent.kind == "launch_app":
        items = await asyncio.to_thread(integration.list_applications, intent.params["query"])
        if items:
            exact = [item for item in items if item.get("name", "").casefold() == intent.params["query"].casefold()]
            chosen = exact[0] if exact else items[0]
            proposal = actions.propose("launch_app", {"app_id": chosen["id"]})
            return {"matched": True, "type": "action", **proposal, "label": f"Open {chosen['name']}",
                    "description": f"Open the {chosen['name']} application?"}
        files = await asyncio.to_thread(integration.search_files, intent.params["query"], 5)
        if files:
            chosen_file = files[0]
            proposal = actions.propose("open_path", {"path": chosen_file["path"]})
            return {"matched": True, "type": "action", **proposal,
                    "label": f"Open {chosen_file['name']}",
                    "description": f"Open this {chosen_file['kind']}: {chosen_file['name']}?"}
        return {"matched": True, "type": "message",
                "message": "I couldn't find that application or a matching file in the searchable folders."}
    if intent.kind == "system_action":
        action = intent.params["action"]
        allowed = {"set_volume", "set_mute", "set_brightness", "open_wifi_settings",
                   "open_bluetooth_settings", "open_notification_settings", "open_battery_settings"}
        if action not in allowed:
            raise HTTPException(status_code=422, detail="Unsupported action.")
        proposal = actions.propose("system_action", intent.params)
        return {"matched": True, "type": "action", **proposal, "label": intent.summary,
                "description": intent.summary + " Continue?"}
    return {"matched": False}


class TaskPlanRequest(BaseModel):
    task: str = Field(min_length=1, max_length=500)


@router.post("/intelligence/plan/prepare")
async def prepare_intelligence_plan(body: TaskPlanRequest) -> dict[str, Any]:
    """Retrieve task-relevant local memories before a planner constructs its steps."""
    from arcana_service import settings, store

    if store is None:
        raise HTTPException(status_code=503, detail="Arcana's local memory store is not ready.")
    from intelligence.memory_context import prepare_task_plan

    try:
        return await asyncio.to_thread(
            prepare_task_plan,
            body.task,
            store,
            bool(settings.get("local_memory_planning", True)),
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


class TaskCreateRequest(BaseModel):
    task: str = Field(min_length=1, max_length=500)


@router.post("/intelligence/tasks")
async def create_intelligence_task(body: TaskCreateRequest) -> dict[str, Any]:
    """Create a persisted task plan using bounded local context and optional cloud reasoning."""
    from arcana_service import assistant, settings, store
    from intelligence.task_engine import TaskManager, TaskError, ai_plan, deterministic_plan
    from intelligence.memory_context import prepare_task_plan

    if store is None:
        raise HTTPException(status_code=503, detail="Arcana's local memory store is not ready.")
    clean = " ".join(body.task.split())
    memory_enabled = bool(settings.get("local_memory_planning", True))
    context_bundle = await asyncio.to_thread(prepare_task_plan, clean, store, memory_enabled)
    context = context_bundle.get("context", "")
    policy = settings.get("cloud_ai_policy", "selective")
    complex_task = any(word in clean.casefold() for word in (
        " and ", " then ", " after ", " before ", "summarise", "summarize",
        "organise", "organize", "compare", "multiple", "step", "workflow",
    ))
    use_cloud = policy == "always" or (policy == "selective" and complex_task)
    planner = "local"
    steps = None
    if use_cloud and assistant is not None:
        try:
            steps = await asyncio.to_thread(ai_plan, clean, context, assistant)
            planner = "cloud-validated"
        except Exception:
            # A failed or malformed model plan never blocks safe local planning.
            steps = None
    if steps is None:
        steps = deterministic_plan(clean, context)
    manager = TaskManager(store)
    try:
        task = manager.create(clean, steps, context)
    except TaskError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    task["planner"] = planner
    task["memory_context_items"] = context_bundle.get("item_count", 0)
    return task


@router.get("/intelligence/tasks")
async def list_intelligence_tasks(limit: int = Query(default=30, ge=1, le=100)) -> dict[str, Any]:
    from arcana_service import store
    from intelligence.task_engine import TaskManager
    if store is None:
        raise HTTPException(status_code=503, detail="Arcana's local memory store is not ready.")
    return {"items": await asyncio.to_thread(TaskManager(store).list, limit)}


@router.get("/intelligence/tasks/{task_id}")
async def get_intelligence_task(task_id: str) -> dict[str, Any]:
    from arcana_service import store
    from intelligence.task_engine import TaskManager
    if store is None:
        raise HTTPException(status_code=503, detail="Arcana's local memory store is not ready.")
    task = await asyncio.to_thread(TaskManager(store).get, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    return task


@router.post("/intelligence/tasks/{task_id}/execute")
async def execute_intelligence_task(task_id: str) -> dict[str, Any]:
    from arcana_service import assistant, settings, store, _knowledge
    from intelligence.task_engine import TaskManager, TaskError, execute_task
    if store is None:
        raise HTTPException(status_code=503, detail="Arcana's local memory store is not ready.")
    try:
        return await asyncio.to_thread(
            execute_task, TaskManager(store), task_id, store, integration, actions,
            _knowledge(), assistant.provider if assistant is not None else None,
            bool(settings.get("cloud_document_processing", False)),
        )
    except TaskError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc


@router.post("/intelligence/tasks/{task_id}/cancel")
async def cancel_intelligence_task(task_id: str) -> dict[str, bool]:
    from arcana_service import store
    from intelligence.task_engine import TaskManager
    if store is None:
        raise HTTPException(status_code=503, detail="Arcana's local memory store is not ready.")
    manager = TaskManager(store)
    task = await asyncio.to_thread(manager.get, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    for step in task.get("steps", []):
        result = step.get("result")
        if isinstance(result, dict) and result.get("requires_confirmation") and not result.get("confirmed") and result.get("id"):
            actions.cancel(result["id"])
    return {"cancelled": await asyncio.to_thread(manager.cancel, task_id)}


@router.post("/intelligence/tasks/{task_id}/actions/{token}/confirm")
async def confirm_intelligence_task_action(task_id: str, token: str) -> dict[str, Any]:
    from arcana_service import store
    from intelligence.task_engine import TaskManager
    if store is None:
        raise HTTPException(status_code=503, detail="Arcana's local memory store is not ready.")
    task = await asyncio.to_thread(TaskManager(store).get, task_id)
    if task is None:
        raise HTTPException(status_code=404, detail="Task not found.")
    if task.get("status") == "cancelled":
        raise HTTPException(status_code=409, detail="This task was cancelled.")
    belongs_to_task = any(
        isinstance(step.get("result"), dict)
        and step["result"].get("id") == token
        and step["result"].get("requires_confirmation")
        for step in task.get("steps", [])
    )
    if not belongs_to_task:
        raise HTTPException(status_code=403, detail="That confirmation does not belong to this task.")
    try:
        message = await asyncio.to_thread(actions.confirm, token)
        for step in task.get("steps", []):
            result = step.get("result")
            if isinstance(result, dict) and result.get("id") == token:
                result["confirmed"] = True
                manager = TaskManager(store)
                await asyncio.to_thread(manager.step_state, task_id, step["position"], "completed", result)
                updated = await asyncio.to_thread(manager.get, task_id)
                if updated and all(item["status"] == "completed" for item in updated["steps"]):
                    await asyncio.to_thread(manager.run_state, task_id, "completed")
                break
        return {"confirmed": True, "message": message}
    except ValueError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@router.post("/intelligence/tasks/{task_id}/steps/{position}/complete")
async def complete_intelligence_manual_step(task_id: str, position: int) -> dict[str, Any]:
    from arcana_service import store
    from intelligence.task_engine import TaskManager
    if store is None:
        raise HTTPException(status_code=503, detail="Arcana's local memory store is not ready.")
    result = await asyncio.to_thread(TaskManager(store).complete_manual_step, task_id, position)
    if result is None:
        raise HTTPException(status_code=404, detail="Manual step not found or already completed.")
    return result
