from memory.store import MemoryStore
from intelligence.memory_context import prepare_task_plan


def make_store():
    store = MemoryStore(":memory:")
    store.remember("The user prefers Python-free instructions and direct repository edits for Arcana.", "user")
    store.remember("The user enjoys piano and biology.", "user")
    return store


def test_task_plan_retrieves_relevant_local_memories():
    store = make_store()
    try:
        result = prepare_task_plan("Improve the Arcana repository workflow", store)
        assert result["memory_enabled"] is True
        assert result["memories"]
        assert any("Arcana" in item["text"] for item in result["memories"])
        assert result["item_count"] <= 10
        assert len(result["context"]) <= 3000
    finally:
        store.close()


def test_unrelated_memories_are_not_added():
    store = make_store()
    try:
        result = prepare_task_plan("Explain how photosynthesis works", store)
        assert result["memories"] == []
        assert result["conversations"] == []
        assert result["summaries"] == []
    finally:
        store.close()


def test_disabled_memory_returns_no_personal_context():
    store = make_store()
    try:
        result = prepare_task_plan("Plan an Arcana feature", store, enabled=False)
        assert result["memory_enabled"] is False
        assert result["item_count"] == 0
        assert result["context"] == ""
    finally:
        store.close()


def test_task_length_is_bounded():
    store = make_store()
    try:
        import pytest
        with pytest.raises(ValueError):
            prepare_task_plan("x" * 501, store)
    finally:
        store.close()


def test_expired_memories_are_excluded():
    from memory.intelligence import MemoryIntelligence

    store = make_store()
    try:
        intelligence = MemoryIntelligence(store)
        with store._lock:
            memory_id = store.connection.execute(
                "SELECT id FROM memories WHERE content LIKE '%Arcana%'"
            ).fetchone()["id"]
        intelligence.enrich(memory_id, expires_at="2000-01-01T00:00:00+00:00")
        result = prepare_task_plan("Improve the Arcana repository workflow", store)
        assert all(item["id"] != memory_id for item in result["memories"])
    finally:
        store.close()


def test_retrieves_relevant_prior_conversations_and_summaries():
    from memory.intelligence import MemoryIntelligence

    store = make_store()
    try:
        conversation_id = store.create_conversation("Arcana planning")
        store.add_message(
            "user",
            "We decided Arcana should use local memory for task planning.",
            conversation_id,
        )
        MemoryIntelligence(store).save_summary(
            conversation_id,
            "Arcana task planning should retrieve local memory context.",
            1,
        )
        result = prepare_task_plan("Arcana task planning", store)
        assert result["conversations"]
        assert result["summaries"]
    finally:
        store.close()
