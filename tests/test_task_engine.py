from memory.store import MemoryStore
from intelligence.task_engine import (
    TaskError, TaskManager, deterministic_plan, execute_task, validate_plan,
)


class FakeWindows:
    def system_status(self):
        return {"battery": {"percent": 80}}

    def search_files(self, query, limit):
        return [{"name": "biology.pdf", "path": "C:/Users/test/biology.pdf", "kind": "file"}][:limit]

    def list_applications(self, query):
        return [{"id": "a" * 32, "name": "Notes"}]


class FakeActions:
    def propose(self, kind, payload):
        return {"id": "token123", "expires_in": "90"}


def make_store():
    return MemoryStore(":memory:")


def test_plan_validation_rejects_unknown_tools_and_bad_arguments():
    import pytest
    with pytest.raises(TaskError):
        validate_plan([{"tool": "shell.execute", "title": "Run command", "arguments": {"command": "whoami"}}])
    with pytest.raises(TaskError):
        validate_plan([{"tool": "windows.search_files", "title": "Search", "arguments": {"path": "C:/secret"}}])


def test_task_plan_is_persisted_and_can_be_retrieved():
    store = make_store()
    try:
        manager = TaskManager(store)
        task = manager.create("Find my biology notes", deterministic_plan("Find my biology notes"))
        restored = manager.get(task["id"])
        assert restored["status"] == "planned"
        assert restored["task"] == "Find my biology notes"
        assert restored["steps"][0]["tool"] == "windows.search_files"
    finally:
        store.close()


def test_executor_runs_only_registered_read_only_tools():
    store = make_store()
    try:
        manager = TaskManager(store)
        plan = [{"tool": "windows.search_files", "title": "Find biology notes", "arguments": {"query": "biology"}}]
        task = manager.create("Find biology notes", plan)
        result = execute_task(manager, task["id"], store, FakeWindows(), FakeActions())
        assert result["status"] == "completed"
        assert result["steps"][0]["status"] == "completed"
        assert result["steps"][0]["result"][0]["name"] == "biology.pdf"
    finally:
        store.close()


def test_windows_changes_create_confirmation_instead_of_running():
    store = make_store()
    try:
        manager = TaskManager(store)
        plan = [
            {"tool": "windows.search_files", "title": "Find biology notes", "arguments": {"query": "biology"}},
            {"tool": "windows.propose_open_path", "title": "Open the selected file", "arguments": {"path": "C:/Users/test/biology.pdf"}},
        ]
        task = manager.create("Open biology notes", plan)
        result = execute_task(manager, task["id"], store, FakeWindows(), FakeActions())
        assert result["status"] == "needs_input"
        assert result["steps"][1]["result"]["id"] == "token123"
        assert result["steps"][1]["result"]["requires_confirmation"] is True
    finally:
        store.close()


def test_cancelled_task_does_not_execute_pending_steps():
    store = make_store()
    try:
        manager = TaskManager(store)
        task = manager.create("Check battery", [{"tool": "windows.system_status", "title": "Check battery", "arguments": {}}])
        assert manager.cancel(task["id"]) is True
        result = execute_task(manager, task["id"], store, FakeWindows(), FakeActions())
        assert result["status"] == "cancelled"
        assert result["steps"][0]["status"] == "cancelled"
    finally:
        store.close()



def test_open_proposal_requires_path_discovered_by_prior_search():
    store = make_store()
    try:
        manager = TaskManager(store)
        plan = [
            {"tool": "windows.propose_open_path", "title": "Open guessed file", "arguments": {"path": "C:/secret.txt"}}
        ]
        task = manager.create("Open a file", plan)
        result = execute_task(manager, task["id"], store, FakeWindows(), FakeActions())
        assert result["status"] == "failed"
        assert "earlier file-search" in result["steps"][0]["error"]
    finally:
        store.close()


def test_manual_steps_wait_for_user_completion():
    store = make_store()
    try:
        manager = TaskManager(store)
        plan = [{"tool": "task.manual_step", "title": "Summarise the document", "arguments": {"instruction": "Open the PDF and summarise it manually."}}]
        task = manager.create("Summarise my PDF", plan)
        result = execute_task(manager, task["id"], store, FakeWindows(), FakeActions())
        assert result["status"] == "needs_input"
        assert result["steps"][0]["result"]["requires_user"] is True
        completed = manager.complete_manual_step(task["id"], 0)
        assert completed["status"] == "completed"
        assert completed["steps"][0]["status"] == "completed"
    finally:
        store.close()


def test_deterministic_planner_creates_confirmation_gated_app_launch():
    plan = deterministic_plan("open app Notes")
    assert plan[0]["tool"] == "windows.propose_launch_app_by_name"

def test_deterministic_planner_marks_document_summarising_as_manual():
    plan = deterministic_plan("find biology notes and summarise the PDF")
    assert any(step["tool"] == "windows.search_files" for step in plan)
    assert any(step["tool"] == "task.manual_step" for step in plan)

def test_app_launch_by_name_only_creates_a_proposal():
    store = make_store()
    try:
        manager = TaskManager(store)
        plan = [{"tool": "windows.propose_launch_app_by_name", "title": "Launch Notes", "arguments": {"query": "Notes"}}]
        task = manager.create("Open Notes", plan)
        result = execute_task(manager, task["id"], store, FakeWindows(), FakeActions())
        assert result["status"] == "needs_input"
        assert result["steps"][0]["result"]["requires_confirmation"] is True
    finally:
        store.close()