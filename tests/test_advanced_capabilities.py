import io
import json
import zipfile

import pytest

from plugins.registry import validate_package, install, grant
from productivity.store import ProductivityStore


def plugin_zip(manifest=None, extra=None):
    value=manifest or {
        "id":"example.notes",
        "name":"Example Notes",
        "version":"1.0.0",
        "description":"A declarative sample integration.",
        "publisher":"Example",
        "capabilities":["notes.read"],
        "permissions":["notes.read"],
    }
    buffer=io.BytesIO()
    with zipfile.ZipFile(buffer,"w") as archive:
        archive.writestr("manifest.json",json.dumps(value))
        for name,data in (extra or {}).items():
            archive.writestr(name,data)
    return buffer.getvalue()


def test_declarative_plugin_package_is_validated_and_installed_disabled(tmp_path):
    store=ProductivityStore(tmp_path/"productivity.db")
    try:
        result=install(store,plugin_zip())
        assert result["enabled"] is False
        row=store.one("SELECT enabled FROM external_plugins WHERE id='example.notes'")
        assert row["enabled"]==0
        granted=grant(store,"example.notes",True,["notes.read"])
        assert granted["enabled"] is True
    finally:
        store.close()


def test_plugin_package_rejects_executable_payloads():
    with pytest.raises(ValueError,match="Executable code"):
        validate_package(plugin_zip(extra={"payload.py":"print('no')"}))


def test_plugin_package_rejects_unrequested_capabilities():
    manifest={
        "id":"example.notes","name":"Example Notes","version":"1.0.0",
        "description":"A declarative sample integration.","publisher":"Example",
        "capabilities":["notes.read"],"permissions":["calendar.write"]
    }
    with pytest.raises(ValueError,match="unknown or undeclared"):
        validate_package(plugin_zip(manifest))


def test_plugin_permissions_cannot_be_granted_without_user_approval(tmp_path):
    store=ProductivityStore(tmp_path/"productivity.db")
    try:
        install(store,plugin_zip())
        with pytest.raises(ValueError,match="explicitly requested"):
            grant(store,"example.notes",True,["calendar.write"])
    finally:
        store.close()


def test_task_engine_can_create_a_productivity_task(tmp_path):
    from memory.store import MemoryStore
    from intelligence.task_engine import TaskManager, execute_task
    memory=MemoryStore(":memory:")
    productivity=ProductivityStore(tmp_path/"productivity.db")
    class Windows: pass
    class Actions: pass
    try:
        manager=TaskManager(memory)
        task=manager.create("Add biology revision",[
            {"tool":"productivity.create_todo","title":"Create a biology task","arguments":{"title":"Revise biology"}}
        ])
        result=execute_task(manager,task["id"],memory,Windows(),Actions(),productivity=productivity)
        assert result["status"]=="completed"
        assert productivity.one("SELECT title FROM todos")["title"]=="Revise biology"
    finally:
        productivity.close()
        memory.close()


def test_task_engine_respects_disabled_productivity_plugin(tmp_path):
    from memory.store import MemoryStore
    from intelligence.task_engine import TaskManager, execute_task
    memory=MemoryStore(":memory:")
    productivity=ProductivityStore(tmp_path/"productivity.db")
    productivity.write("UPDATE plugins SET enabled=0 WHERE id='tasks.local'")
    class Windows: pass
    class Actions: pass
    try:
        manager=TaskManager(memory)
        task=manager.create("Add biology revision",[
            {"tool":"productivity.create_todo","title":"Create a biology task","arguments":{"title":"Revise biology"}}
        ])
        result=execute_task(manager,task["id"],memory,Windows(),Actions(),productivity=productivity)
        assert result["status"]=="failed"
        assert "disabled" in result["steps"][0]["error"]
    finally:
        productivity.close()
        memory.close()
