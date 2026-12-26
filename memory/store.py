"""SQLite storage for conversations and long-term memories."""

from __future__ import annotations

import re
import sqlite3
import threading
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Memory:
    id: int
    content: str
    created_at: str = ""
    tags: str = ""


class MemoryStore:
    def __init__(self, path: str) -> None:
        db_path = Path(path)
        db_path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(db_path, check_same_thread=False)
        self.connection.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            self.connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS conversations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    title TEXT NOT NULL DEFAULT 'New chat',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS messages (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    role TEXT NOT NULL CHECK(role IN ('user', 'assistant')),
                    content TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS memories (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    content TEXT NOT NULL UNIQUE,
                    source TEXT NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )
            memory_columns = {row["name"] for row in self.connection.execute("PRAGMA table_info(memories)")}
            if "tags" not in memory_columns:
                self.connection.execute("ALTER TABLE memories ADD COLUMN tags TEXT NOT NULL DEFAULT ''")
            columns = {row["name"] for row in self.connection.execute("PRAGMA table_info(messages)")}
            if "conversation_id" not in columns:
                self.connection.execute("ALTER TABLE messages ADD COLUMN conversation_id INTEGER")
            self.connection.execute(
                "CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id, id)"
            )
            # Preserve messages created by older Arcana versions in a single
            # archived conversation instead of discarding the user's history.
            legacy = self.connection.execute(
                "SELECT COUNT(*) AS count FROM messages WHERE conversation_id IS NULL"
            ).fetchone()["count"]
            if legacy:
                row = self.connection.execute(
                    "SELECT id FROM conversations ORDER BY id LIMIT 1"
                ).fetchone()
                if row:
                    legacy_id = row["id"]
                else:
                    cursor = self.connection.execute(
                        "INSERT INTO conversations(title) VALUES ('Previous conversation')"
                    )
                    legacy_id = cursor.lastrowid
                self.connection.execute(
                    "UPDATE messages SET conversation_id = ? WHERE conversation_id IS NULL",
                    (legacy_id,),
                )
            self.connection.commit()

    def close(self) -> None:
        with self._lock:
            self.connection.close()

    def create_conversation(self, title: str = "New chat") -> int:
        with self._lock:
            cursor = self.connection.execute(
                "INSERT INTO conversations(title) VALUES (?)", (title[:80] or "New chat",)
            )
            self.connection.commit()
            return int(cursor.lastrowid)

    def list_conversations(self, limit: int = 100) -> list[dict]:
        with self._lock:
            rows = self.connection.execute(
                """SELECT c.id, c.title, c.created_at, c.updated_at,
                          (SELECT content FROM messages m WHERE m.conversation_id=c.id
                           AND m.role='user' ORDER BY m.id LIMIT 1) AS preview
                   FROM conversations c ORDER BY c.updated_at DESC, c.id DESC LIMIT ?""",
                (limit,),
            ).fetchall()
        return [dict(row) for row in rows]

    def conversation_exists(self, conversation_id: int) -> bool:
        with self._lock:
            row = self.connection.execute(
                "SELECT 1 FROM conversations WHERE id = ?", (conversation_id,)
            ).fetchone()
        return row is not None

    def delete_conversation(self, conversation_id: int) -> bool:
        with self._lock:
            self.connection.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
            cursor = self.connection.execute("DELETE FROM conversations WHERE id = ?", (conversation_id,))
            self.connection.commit()
        return cursor.rowcount > 0

    def rename_conversation(self, conversation_id: int, title: str) -> bool:
        with self._lock:
            cursor = self.connection.execute(
                "UPDATE conversations SET title = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
                (title.strip()[:80] or "New chat", conversation_id),
            )
            self.connection.commit()
        return cursor.rowcount > 0

    def add_message(self, role: str, content: str, conversation_id: int | None = None) -> None:
        with self._lock:
            self.connection.execute(
                "INSERT INTO messages(role, content, conversation_id) VALUES (?, ?, ?)",
                (role, content, conversation_id),
            )
            if conversation_id is not None:
                self.connection.execute(
                    "UPDATE conversations SET updated_at=CURRENT_TIMESTAMP WHERE id=?",
                    (conversation_id,),
                )
                if role == "user":
                    self.connection.execute(
                        """UPDATE conversations SET title = CASE
                           WHEN title = 'New chat' THEN ? ELSE title END WHERE id = ?""",
                        (content.strip()[:60] or "New chat", conversation_id),
                    )
            self.connection.commit()

    def list_messages(self, conversation_id: int) -> list[dict]:
        """All messages of one conversation, oldest first, with their IDs for editing and regenerating."""
        with self._lock:
            rows = self.connection.execute(
                "SELECT id, role, content FROM messages WHERE conversation_id = ? ORDER BY id",
                (conversation_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def truncate_from(self, conversation_id: int, message_id: int) -> bool:
        """Delete one message and everything after it in the same conversation."""
        with self._lock:
            exists = self.connection.execute(
                "SELECT 1 FROM messages WHERE id = ? AND conversation_id = ?", (message_id, conversation_id)
            ).fetchone()
            if not exists:
                return False
            self.connection.execute(
                "DELETE FROM messages WHERE conversation_id = ? AND id >= ?", (conversation_id, message_id)
            )
            self.connection.commit()
            return True

    def last_user_message(self, conversation_id: int) -> str | None:
        with self._lock:
            row = self.connection.execute(
                "SELECT content FROM messages WHERE conversation_id = ? AND role = 'user' ORDER BY id DESC LIMIT 1",
                (conversation_id,),
            ).fetchone()
        return row["content"] if row else None

    def recent_history(self, limit: int, conversation_id: int | None = None) -> list[tuple[str, str]]:
        """Return the newest messages of one conversation, oldest first.

        Without a conversation ID nothing is returned, so one chat can never
        leak its messages into another chat's prompt.
        """
        if conversation_id is None:
            return []
        with self._lock:
            rows = self.connection.execute(
                """SELECT role, content FROM
                   (SELECT role, content, id FROM messages
                    WHERE conversation_id = ? ORDER BY id DESC LIMIT ?)
                   ORDER BY id""", (conversation_id, limit)
            ).fetchall()
        return [(row["role"], row["content"]) for row in rows]

    def clear_recent_history(self, conversation_id: int | None = None) -> None:
        """Clear one conversation. Without an ID, only unscoped legacy messages are cleared."""
        with self._lock:
            if conversation_id is None:
                self.connection.execute("DELETE FROM messages WHERE conversation_id IS NULL")
            else:
                self.connection.execute("DELETE FROM messages WHERE conversation_id = ?", (conversation_id,))
            self.connection.commit()

    def remember(self, content: str, source: str) -> None:
        with self._lock:
            self.connection.execute(
                "INSERT OR IGNORE INTO memories(content, source) VALUES (?, ?)", (content, source)
            )
            self.connection.commit()

    def forget(self, memory_id: int) -> bool:
        with self._lock:
            cursor = self.connection.execute("DELETE FROM memories WHERE id = ?", (memory_id,))
            self.connection.commit()
            return cursor.rowcount > 0

    def count_memories(self) -> int:
        with self._lock:
            row = self.connection.execute("SELECT COUNT(*) AS c FROM memories").fetchone()
        return int(row["c"])

    def count_messages(self) -> int:
        with self._lock:
            row = self.connection.execute("SELECT COUNT(*) AS c FROM messages").fetchone()
        return int(row["c"])

    def update_memory(self, memory_id: int, content: str, tags: str | None = None) -> bool:
        """Change a memory's text and, if given, its tags. Raises sqlite3.IntegrityError on duplicate text."""
        with self._lock:
            if tags is None:
                cursor = self.connection.execute("UPDATE memories SET content = ? WHERE id = ?", (content, memory_id))
            else:
                cursor = self.connection.execute("UPDATE memories SET content = ?, tags = ? WHERE id = ?", (content, tags, memory_id))
            self.connection.commit()
            return cursor.rowcount > 0

    def list_tags(self) -> list[dict]:
        """Every tag in use, with how many memories carry it, most used first."""
        counts: dict[str, int] = {}
        with self._lock:
            rows = self.connection.execute("SELECT tags FROM memories").fetchall()
        for row in rows:
            for tag in filter(None, row["tags"].split(",")):
                counts[tag] = counts.get(tag, 0) + 1
        return [{"tag": tag, "count": count} for tag, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))]

    def search_memories(self, query: str, limit: int, tag: str | None = None) -> list[Memory]:
        """Rank memories by phrase, whole-word and tag matches without external services."""
        limit = max(0, int(limit))
        if limit == 0:
            return []
        phrase = " ".join(query.lower().split())
        terms = sorted({term for term in re.findall(r"[a-z0-9]+", phrase) if len(term) >= 2})
        with self._lock:
            rows = self.connection.execute(
                "SELECT id, content, created_at, tags FROM memories ORDER BY id DESC"
            ).fetchall()
        scored: list[tuple[int, int, Memory]] = []
        for row in rows:
            content = row["content"]
            tag_values = [value for value in row["tags"].split(",") if value]
            if tag and tag not in tag_values:
                continue
            memory = Memory(row["id"], content, row["created_at"], row["tags"])
            if not phrase:
                scored.append((0, row["id"], memory))
                continue
            lowered = content.lower()
            content_terms = set(re.findall(r"[a-z0-9]+", lowered))
            tag_terms = set(re.findall(r"[a-z0-9]+", " ".join(tag_values)))
            phrase_hit = bool(re.search(r"(?<![a-z0-9])" + re.escape(phrase) + r"(?![a-z0-9])", lowered))
            content_hits = sum(term in content_terms for term in terms)
            tag_hits = sum(term in tag_terms for term in terms)
            score = (100 if phrase_hit else 0) + content_hits * 5 + tag_hits * 3
            if score:
                scored.append((score, row["id"], memory))
        scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
        return [memory for _, _, memory in scored[:limit]]
