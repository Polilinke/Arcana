"""Local, bounded memory retrieval for task planning.

All retrieval is performed against Arcana's SQLite database. This module never
calls a cloud provider and returns only a small, task-relevant context bundle.
"""
from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Any

from memory.intelligence import MemoryIntelligence, terms


MAX_TASK_LENGTH = 500
MAX_CONTEXT_ITEMS = 10
MAX_CONTEXT_CHARS = 3000
MAX_MEMORY_CANDIDATES = 40
MAX_CONVERSATION_CANDIDATES = 12
MAX_SUMMARY_CANDIDATES = 30


def _is_expired(value: str | None) -> bool:
    if not value:
        return False
    try:
        expiry = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if expiry.tzinfo is None:
            expiry = expiry.replace(tzinfo=timezone.utc)
        return expiry <= datetime.now(timezone.utc)
    except (TypeError, ValueError):
        # An invalid expiry must not silently discard a user's saved memory.
        return False


def _relevance(query: str, content: str, tags: str = "") -> int:
    query_terms = terms(query)
    if not query_terms:
        return 0
    content_terms = terms(content)
    tag_terms = terms(tags)
    overlap = len(query_terms & content_terms)
    tag_overlap = len(query_terms & tag_terms)
    phrase_bonus = 5 if query.casefold() in content.casefold() else 0
    return overlap * 5 + tag_overlap * 3 + phrase_bonus


def prepare_task_plan(task: str, store: Any, enabled: bool = True) -> dict[str, Any]:
    """Build the local context bundle that a task planner must use.

    Saved memories, relevant prior chat excerpts, and conversation summaries
    are ranked against the task, filtered for expiry, and capped by item and
    character budgets. No unrelated conversation history is loaded.
    """
    clean_task = " ".join(str(task).split())
    if not clean_task or len(clean_task) > MAX_TASK_LENGTH:
        raise ValueError(f"Task must contain 1 to {MAX_TASK_LENGTH} characters.")

    if not enabled:
        return {
            "task": clean_task,
            "memory_enabled": False,
            "memories": [],
            "conversations": [],
            "summaries": [],
            "context": "",
            "item_count": 0,
        }

    intelligence = MemoryIntelligence(store)
    candidates: list[tuple[int, int, str, dict[str, Any]]] = []

    for item in intelligence.list_memories(clean_task, limit=MAX_MEMORY_CANDIDATES):
        if _is_expired(item.get("expires_at")):
            continue
        score = _relevance(clean_task, item.get("content", ""), item.get("tags", ""))
        importance = max(1, min(5, int(item.get("importance", 3))))
        if score:
            candidates.append((score + importance * 2, int(item["id"]), "memory", item))

    for item in intelligence.search_conversations(clean_task, limit=MAX_CONVERSATION_CANDIDATES):
        score = _relevance(clean_task, item.get("content", "")) + int(item.get("score", 0))
        if score:
            candidates.append((score, int(item["id"]), "conversation", item))

    for item in intelligence.summaries()[:MAX_SUMMARY_CANDIDATES]:
        score = _relevance(clean_task, item.get("summary", ""), item.get("title", ""))
        if score:
            candidates.append((score, int(item["conversation_id"]), "summary", item))

    candidates.sort(key=lambda entry: (entry[0], entry[1]), reverse=True)
    selected: dict[str, list[dict[str, Any]]] = {
        "memory": [], "conversation": [], "summary": []
    }
    context_parts: list[str] = []
    remaining = MAX_CONTEXT_CHARS
    seen: set[tuple[str, int]] = set()

    for score, item_id, kind, item in candidates:
        if sum(len(group) for group in selected.values()) >= MAX_CONTEXT_ITEMS or remaining <= 0:
            break
        identity = (kind, item_id)
        if identity in seen:
            continue
        seen.add(identity)

        if kind == "memory":
            excerpt = str(item.get("content", "")).strip()
            label = f"Saved memory (importance {item.get('importance', 3)}/5)"
        elif kind == "conversation":
            excerpt = str(item.get("content", "")).strip()
            label = f"Prior conversation: {item.get('title', 'Untitled')} ({item.get('role', 'message')})"
        else:
            excerpt = str(item.get("summary", "")).strip()
            label = f"Conversation summary: {item.get('title', 'Untitled')}"

        if not excerpt:
            continue
        excerpt = excerpt[:remaining]
        record = {
            "id": item_id,
            "label": label,
            "text": excerpt,
            "relevance": score,
        }
        selected[kind].append(record)
        context_parts.append(f"[{label}] {excerpt}")
        remaining -= len(excerpt)

    return {
        "task": clean_task,
        "memory_enabled": True,
        "memories": selected["memory"],
        "conversations": selected["conversation"],
        "summaries": selected["summary"],
        "context": "\n".join(context_parts),
        "item_count": sum(len(group) for group in selected.values()),
    }
