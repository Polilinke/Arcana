"""WASI-only third-party plugin execution with bounded resources.

Plugins receive one JSON request on stdin and return one JSON response on stdout.
They have no preopened filesystem, network imports, environment variables or host
process access. Returned actions are validated and executed by Arcana, never by
plugin-supplied code.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

MAX_INPUT = 64_000
MAX_OUTPUT = 64_000
MAX_ACTIONS = 8
FUEL_LIMIT = 5_000_000
MEMORY_LIMIT = 64 * 1024 * 1024


class PluginRuntimeError(ValueError):
    pass


def _wasmtime():
    try:
        import wasmtime
        return wasmtime
    except ImportError as exc:
        raise PluginRuntimeError(
            "The secure WebAssembly runtime is not installed. Install Arcana's optional plugin runtime."
        ) from exc


def run_wasm(module_path: Path, request: dict[str, Any]) -> dict[str, Any]:
    """Run a WASI Preview 1 module with no filesystem preopens or network."""
    if not isinstance(request, dict):
        raise PluginRuntimeError("Plugin input must be a JSON object.")
    payload = json.dumps(request, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(payload) > MAX_INPUT:
        raise PluginRuntimeError("Plugin input exceeds the 64 KB limit.")
    module_path = Path(module_path).resolve()
    if not module_path.is_file() or module_path.suffix.lower() != ".wasm":
        raise PluginRuntimeError("The plugin WebAssembly module is missing or invalid.")

    wasmtime = _wasmtime()
    import tempfile
    config = wasmtime.Config()
    config.consume_fuel = True
    engine = wasmtime.Engine(config)
    module = wasmtime.Module.from_file(engine, str(module_path))
    for imported in module.imports:
        if imported.module != "wasi_snapshot_preview1":
            raise PluginRuntimeError("Plugin imports are restricted to WASI Preview 1; host and network imports are denied.")

    with tempfile.TemporaryDirectory(prefix="arcana-plugin-") as folder:
        root = Path(folder)
        stdin_path, stdout_path, stderr_path = root / "in", root / "out", root / "err"
        stdin_path.write_bytes(payload)
        stdout_path.write_bytes(b"")
        stderr_path.write_bytes(b"")

        wasi = wasmtime.WasiConfig()
        wasi.argv = ["arcana-plugin"]
        wasi.stdin_file = str(stdin_path)
        wasi.stdout_file = str(stdout_path)
        wasi.stderr_file = str(stderr_path)
        store = wasmtime.Store(engine)
        store.set_wasi(wasi)
        store.set_fuel(FUEL_LIMIT)
        store.set_limits(memory_size=MEMORY_LIMIT, table_elements=10_000, instances=4, tables=4, memories=1)
        linker = wasmtime.Linker(engine)
        linker.define_wasi()
        instance = linker.instantiate(store, module)
        exports = instance.exports(store)
        entry = exports.get("_start")
        if entry is None:
            raise PluginRuntimeError("Plugin module must export the WASI _start entry point.")
        entry(store)

        output = stdout_path.read_bytes()
        if len(output) > MAX_OUTPUT:
            raise PluginRuntimeError("Plugin output exceeds the 64 KB limit.")
        try:
            result = json.loads(output.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError) as exc:
            raise PluginRuntimeError("Plugin must return one valid UTF-8 JSON object on stdout.") from exc
        if not isinstance(result, dict):
            raise PluginRuntimeError("Plugin response must be a JSON object.")
        actions = result.get("actions", [])
        if not isinstance(actions, list) or len(actions) > MAX_ACTIONS:
            raise PluginRuntimeError("Plugin response may contain at most eight actions.")
        return result


_ACTIONS = {
    "tasks.list": ("tasks.read",),
    "tasks.create": ("tasks.write",),
    "notes.search": ("notes.read",),
    "notes.create": ("notes.write",),
    "calendar.list": ("calendar.read",),
}


def execute_actions(store: Any, plugin: dict[str, Any], actions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Execute only fixed, validated Arcana operations under granted permissions."""
    import uuid
    from productivity.store import now_iso
    granted = set(plugin.get("granted_permissions", []))
    results: list[dict[str, Any]] = []
    for action in actions[:MAX_ACTIONS]:
        if not isinstance(action, dict):
            raise PluginRuntimeError("Each plugin action must be an object.")
        name = action.get("name")
        args = action.get("arguments", {})
        if name not in _ACTIONS or not isinstance(args, dict):
            raise PluginRuntimeError("Plugin requested an unsupported action.")
        permission = _ACTIONS[name][0]
        if permission not in granted:
            raise PluginRuntimeError(f"Permission denied: {permission}.")
        if name == "tasks.list":
            rows = store.rows("SELECT id,title,priority,due_at,status FROM todos ORDER BY created_at DESC LIMIT 50")
            results.append({"name": name, "items": rows})
        elif name == "tasks.create":
            title = args.get("title")
            if not isinstance(title, str) or not title.strip() or len(title) > 180:
                raise PluginRuntimeError("Task title must contain 1–180 characters.")
            ident, now = uuid.uuid4().hex, now_iso()
            store.write("INSERT INTO todos VALUES(?,?,?,?,?,?,?,?)",
                        (ident, title.strip(), "", "normal", None, "open", now, now))
            results.append({"name": name, "id": ident, "created": True})
        elif name == "notes.search":
            query = args.get("query", "")
            if not isinstance(query, str) or len(query) > 100:
                raise PluginRuntimeError("Note search query is too long.")
            rows = store.rows("SELECT id,title,body,updated_at FROM notes WHERE title LIKE ? OR body LIKE ? ORDER BY updated_at DESC LIMIT 20",
                              (f"%{query}%", f"%{query}%"))
            results.append({"name": name, "items": rows})
        elif name == "notes.create":
            title, body = args.get("title"), args.get("body", "")
            if not isinstance(title, str) or not title.strip() or len(title) > 180 or not isinstance(body, str) or len(body) > 30_000:
                raise PluginRuntimeError("Note title or body is invalid.")
            ident, now = uuid.uuid4().hex, now_iso()
            store.write("INSERT INTO notes VALUES(?,?,?,?,?)", (ident, title.strip(), body, "[]", now))
            results.append({"name": name, "id": ident, "created": True})
        elif name == "calendar.list":
            rows = store.rows("SELECT id,title,start_at,end_at,all_day FROM events ORDER BY start_at LIMIT 50")
            results.append({"name": name, "items": rows})
    return results
