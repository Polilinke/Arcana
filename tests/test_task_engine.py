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
class FakeKnowledge:
    def search(self, query, limit=5):
        return [{"document_id": 1, "document": "Biology Notes.pdf", "text": "Paramecium uses cilia for movement.", "source_ref": "Page 1"}][:limit]

    def search_documents(self, query, limit=5):
        return [{"id": 1, "name": "Biology Notes.pdf", "score": 9.0, "passages": []}]

    def get_document(self, document_id, max_chars=100000):
        if document_id != 1:
            return None
        return {"id": 1, "name": "Biology Notes.pdf", "mime": ".pdf", "characters": 55,
                "content": "[Page 1] Paramecium uses cilia for movement and feeding.",
                "truncated": False, "source_refs": ["Page 1"]}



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

def test_deterministic_planner_routes_document_summary_to_knowledge_library():
    plan = deterministic_plan("summarise my biology notes")
    assert plan[0]["tool"] == "knowledge.summarise_document"
    assert plan[0]["arguments"]["query"] == "my biology notes"

def test_deterministic_planner_routes_document_read_to_knowledge_library():
    plan = deterministic_plan("read the contents of my biology.pdf")
    assert plan[0]["tool"] == "knowledge.read_document"

def test_unsupported_file_creation_remains_manual():
    plan = deterministic_plan("create a document and save the summary")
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

def test_knowledge_search_is_available_to_task_executor():
    store = make_store()
    try:
        manager = TaskManager(store)
        plan = [{"tool": "knowledge.search", "title": "Search biology passages", "arguments": {"query": "cilia"}}]
        task = manager.create("Search my notes for cilia", plan)
        result = execute_task(manager, task["id"], store, FakeWindows(), FakeActions(), FakeKnowledge())
        assert result["status"] == "completed"
        assert result["steps"][0]["result"]["passages"][0]["source_ref"] == "Page 1"
    finally:
        store.close()

def test_task_executor_reads_a_document_from_knowledge_library():
    store = make_store()
    try:
        manager = TaskManager(store)
        plan = [{"tool": "knowledge.read_document", "title": "Read Biology Notes", "arguments": {"query": "Biology Notes.pdf"}}]
        task = manager.create("Read Biology Notes.pdf", plan)
        result = execute_task(manager, task["id"], store, FakeWindows(), FakeActions(), FakeKnowledge())
        assert result["status"] == "completed"
        assert "Paramecium" in result["steps"][0]["result"]["content"]
        assert result["steps"][0]["result"]["source_refs"] == ["Page 1"]
    finally:
        store.close()

def test_task_executor_summarises_a_document_from_knowledge_library():
    store = make_store()
    try:
        manager = TaskManager(store)
        plan = [{"tool": "knowledge.summarise_document", "title": "Summarise Biology Notes", "arguments": {"query": "Biology Notes.pdf"}}]
        task = manager.create("Summarise Biology Notes.pdf", plan)
        result = execute_task(manager, task["id"], store, FakeWindows(), FakeActions(), FakeKnowledge())
        summary = result["steps"][0]["result"]
        assert result["status"] == "completed"
        assert summary["method"] == "local-extractive"
        assert summary["document"] == "Biology Notes.pdf"
        assert summary["summary"]
    finally:
        store.close()

def test_large_document_result_is_saved_as_valid_json_without_early_truncation():
    store = make_store()
    try:
        manager = TaskManager(store)
        task = manager.create("Read a long document", [{"tool": "task.manual_step", "title": "Read document", "arguments": {"instruction": "Read it."}}])
        manager.step_state(task["id"], 0, "completed", result={"content": "x" * 20000})
        restored = manager.get(task["id"])
        assert len(restored["steps"][0]["result"]["content"]) == 20000
    finally:
        store.close()

def test_task_activity_history_records_creation_and_progress():
    store = make_store()
    try:
        manager = TaskManager(store)
        task = manager.create("Check battery", [{"tool": "windows.system_status", "title": "Check battery", "arguments": {}}])
        manager.run_state(task["id"], "running")
        manager.step_state(task["id"], 0, "completed", result={"battery": 80})
        events = manager.get(task["id"])["events"]
        assert any(event["event"] == "created" for event in events)
        assert any(event["event"] == "step_completed" for event in events)
    finally:
        store.close()


def test_running_task_is_recovered_as_interrupted_without_auto_retry():
    store = make_store()
    try:
        manager = TaskManager(store)
        task = manager.create("Check battery", [{"tool": "windows.system_status", "title": "Check battery", "arguments": {}}])
        manager.run_state(task["id"], "running")
        manager.step_state(task["id"], 0, "running")
        with store._lock:
            store.connection.execute(
                "UPDATE task_runs SET updated_at=datetime('now','-20 minutes') WHERE id=?",
                (task["id"],),
            )
            store.connection.commit()
        recovered = TaskManager(store).get(task["id"])
        assert recovered["status"] == "interrupted"
        assert recovered["steps"][0]["status"] == "needs_input"
        assert recovered["steps"][0]["result"]["interrupted"] is True
    finally:
        store.close()


def test_interrupted_step_requires_explicit_review_before_retry():
    store = make_store()
    try:
        manager = TaskManager(store)
        task = manager.create("Check battery", [{"tool": "windows.system_status", "title": "Check battery", "arguments": {}}])
        manager.run_state(task["id"], "running")
        manager.step_state(task["id"], 0, "running")
        with store._lock:
            store.connection.execute(
                "UPDATE task_runs SET updated_at=datetime('now','-20 minutes') WHERE id=?",
                (task["id"],),
            )
            store.connection.commit()
        manager = TaskManager(store)
        recovered = manager.get(task["id"])
        retried = manager.retry_interrupted_step(task["id"], 0)
        assert retried["status"] == "planned"
        assert retried["steps"][0]["status"] == "pending"
        assert manager.get(task["id"])["steps"][0]["result"] is None
    finally:
        store.close()


def test_task_can_pause_between_steps():
    store = make_store()
    try:
        manager = TaskManager(store)
        task = manager.create("Check battery", [{"tool": "windows.system_status", "title": "Check battery", "arguments": {}}])
        manager.run_state(task["id"], "running")
        assert manager.pause(task["id"]) is True
        assert manager.get(task["id"])["status"] == "paused"
    finally:
        store.close()


def test_undo_removes_only_unchanged_task_created_todos():
    from intelligence.task_engine import undo_created_records

    class FakeProductivity:
        def __init__(self):
            self.todo = {"id": "todo-1", "title": "Revise biology", "details": ""}
        def one(self, query, params):
            if "FROM todos" in query and self.todo and self.todo["id"] == params[0]:
                return self.todo
            return None
        def write(self, query, params):
            if "DELETE FROM todos" in query and self.todo and self.todo["id"] == params[0]:
                self.todo = None

    task = {
        "status": "completed",
        "steps": [{
            "tool": "productivity.create_todo",
            "arguments": {"title": "Revise biology"},
            "result": {"id": "todo-1", "created": True},
        }],
    }
    db = FakeProductivity()
    result = undo_created_records(task, db)
    assert result["undone"] == ["Removed task created by this plan"]
    assert db.todo is None


def test_undo_skips_a_todo_that_was_edited_after_creation():
    from intelligence.task_engine import undo_created_records

    class FakeProductivity:
        def __init__(self):
            self.todo = {"id": "todo-1", "title": "Changed title", "details": ""}
        def one(self, query, params):
            return self.todo
        def write(self, query, params):
            raise AssertionError("Edited record must not be deleted")

    task = {"status": "completed", "steps": [{
        "tool": "productivity.create_todo",
        "arguments": {"title": "Original title"},
        "result": {"id": "todo-1", "created": True},
    }]}
    result = undo_created_records(task, FakeProductivity())
    assert result["undone"] == []
    assert result["skipped"] == ["A to-do was changed after this plan created it"]

def test_queue_task_transitions_only_runnable_states():
    store = make_store()
    try:
        manager = TaskManager(store)
        task = manager.create("Check battery", [{
            "tool": "windows.system_status", "title": "Check battery", "arguments": {}
        }])
        queued = manager.queue_task(task["id"])
        assert queued["status"] == "queued"
        assert manager.claim_next_queued() == task["id"]
        assert manager.get(task["id"])["status"] == "running"
        assert manager.claim_next_queued() is None
    finally:
        store.close()


def test_queue_refuses_interrupted_tasks_until_explicit_review():
    store = make_store()
    try:
        manager = TaskManager(store)
        task = manager.create("Check battery", [{
            "tool": "windows.system_status", "title": "Check battery", "arguments": {}
        }])
        manager.run_state(task["id"], "running")
        manager.step_state(task["id"], 0, "running")
        with store._lock:
            store.connection.execute(
                "UPDATE task_runs SET updated_at=datetime('now','-20 minutes') WHERE id=?",
                (task["id"],),
            )
            store.connection.commit()
        recovered = TaskManager(store).get(task["id"])
        assert recovered["status"] == "interrupted"
        assert manager.queue_task(task["id"]) is None
    finally:
        store.close()


def test_task_worker_drains_queued_tasks_and_stops_cleanly():
    import threading
    import time
    from intelligence.worker import TaskWorker

    class Manager:
        def __init__(self):
            self.pending = ["task-1"]
            self.claimed = []
        def claim_next_queued(self):
            return self.pending.pop(0) if self.pending else None

    manager = Manager()
    finished = threading.Event()
    worker = TaskWorker(manager, lambda task_id: finished.set(), poll_interval=0.5)
    worker.start()
    try:
        assert finished.wait(2)
        assert worker.running
    finally:
        worker.stop()
    assert not worker.running


def test_two_independent_sqlite_connections_cannot_claim_the_same_task():
    from concurrent.futures import ThreadPoolExecutor
    from pathlib import Path
    from tempfile import TemporaryDirectory
    from memory.store import MemoryStore

    with TemporaryDirectory() as directory:
        database = str(Path(directory) / "arcana.db")
        first_store = MemoryStore(database)
        second_store = MemoryStore(database)
        try:
            first = TaskManager(first_store)
            second = TaskManager(second_store)
            task = first.create("Check battery", [{
                "tool": "windows.system_status", "title": "Check battery", "arguments": {}
            }])
            assert first.queue_task(task["id"])["status"] == "queued"
            with ThreadPoolExecutor(max_workers=2) as pool:
                claims = list(pool.map(lambda manager: manager.claim_next_queued(), [first, second]))
            assert claims.count(task["id"]) == 1
            assert claims.count(None) == 1
        finally:
            first_store.close()
            second_store.close()
