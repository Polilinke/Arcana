"""Local document library with bounded extraction, source references and ranked retrieval."""
from __future__ import annotations

import hashlib
import io
import re
import sqlite3
import threading
import zipfile
from pathlib import Path
from typing import Any

_WORDS = re.compile(r"[a-z0-9]{2,}")
_STOP = {
    "the", "and", "for", "with", "that", "this", "from", "have", "your",
    "you", "are", "was", "were", "what", "when", "where", "which",
    "would", "could", "should", "about", "into", "then", "than", "them",
    "they", "their", "there", "here", "how", "why", "who", "can", "did",
    "does", "please", "document", "documents", "file", "files",
}


def _terms(text: str) -> set[str]:
    return {word for word in _WORDS.findall(text.casefold()) if word not in _STOP}


class KnowledgeLibrary:
    """SQLite-backed document store. Extracted text stays on this computer."""

    MAX_FILE_BYTES = 15 * 1024 * 1024
    MAX_TEXT_CHARS = 2_000_000
    MAX_READ_CHARS = 100_000
    CHUNK = 1100
    OVERLAP = 140

    def __init__(self, db_path: str | Path):
        self.db = sqlite3.connect(str(db_path), check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            self.db.execute("PRAGMA foreign_keys=ON")
            self.db.executescript("""
                CREATE TABLE IF NOT EXISTS knowledge_documents(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    sha256 TEXT NOT NULL UNIQUE,
                    mime TEXT NOT NULL,
                    characters INTEGER NOT NULL,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS knowledge_chunks(
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    document_id INTEGER NOT NULL REFERENCES knowledge_documents(id) ON DELETE CASCADE,
                    ordinal INTEGER NOT NULL,
                    content TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_knowledge_chunks_document
                    ON knowledge_chunks(document_id, ordinal);
            """)
            columns = {row["name"] for row in self.db.execute("PRAGMA table_info(knowledge_documents)")}
            if "content" not in columns:
                self.db.execute("ALTER TABLE knowledge_documents ADD COLUMN content TEXT NOT NULL DEFAULT ''")
            chunk_columns = {row["name"] for row in self.db.execute("PRAGMA table_info(knowledge_chunks)")}
            if "source_ref" not in chunk_columns:
                self.db.execute("ALTER TABLE knowledge_chunks ADD COLUMN source_ref TEXT NOT NULL DEFAULT ''")
            self.db.commit()

    @staticmethod
    def _extract_segments(name: str, data: bytes) -> list[tuple[str, str]]:
        suffix = Path(name).suffix.casefold()
        if suffix in {".txt", ".md", ".markdown", ".csv", ".log"}:
            text = data.decode("utf-8-sig", errors="replace")
            lines = text.splitlines()
            segments: list[tuple[str, str]] = []
            step = 80
            for start in range(0, len(lines), step):
                end = min(len(lines), start + step)
                part = "\n".join(lines[start:end]).strip()
                if part:
                    segments.append((part, f"Lines {start + 1}-{end}"))
            return segments or [(text.strip(), "Text")]

        if suffix == ".pdf":
            try:
                from pypdf import PdfReader
            except ImportError as exc:
                raise ValueError("PDF support is unavailable. Install the Arcana PDF dependencies and restart.") from exc
            try:
                reader = PdfReader(io.BytesIO(data), strict=False)
            except Exception as exc:
                raise ValueError("This PDF could not be opened. It may be damaged or unsupported.") from exc
            if reader.is_encrypted:
                try:
                    unlocked = reader.decrypt("")
                except Exception:
                    unlocked = 0
                if not unlocked:
                    raise ValueError("This PDF is password-protected and cannot be imported.")
            if len(reader.pages) > 250:
                raise ValueError("PDF exceeds the 250-page limit.")
            segments = []
            for index, page in enumerate(reader.pages, start=1):
                try:
                    text = page.extract_text() or ""
                except Exception as exc:
                    raise ValueError(f"Text extraction failed on PDF page {index}.") from exc
                if text.strip():
                    segments.append((text.strip(), f"Page {index}"))
            if not segments:
                raise ValueError("No selectable text was found. This may be a scanned PDF; OCR is not enabled yet.")
            return segments

        if suffix == ".docx":
            try:
                with zipfile.ZipFile(io.BytesIO(data)) as archive:
                    entries = archive.infolist()
                    expanded_size = sum(entry.file_size for entry in entries)
                    if len(entries) > 5000 or expanded_size > 60 * 1024 * 1024:
                        raise ValueError("DOCX expands beyond the safe 60 MB extraction limit.")
            except zipfile.BadZipFile as exc:
                raise ValueError("This DOCX file is not a valid Office document.") from exc
            try:
                from docx import Document
            except ImportError as exc:
                raise ValueError("DOCX support is unavailable. Install python-docx and restart Arcana.") from exc
            try:
                document = Document(io.BytesIO(data))
            except Exception as exc:
                raise ValueError("This DOCX file could not be opened. It may be damaged or encrypted.") from exc
            from docx.text.paragraph import Paragraph
            from docx.table import Table
            segments = []
            paragraph_number = 0
            table_number = 0
            for block in document.iter_inner_content():
                if isinstance(block, Paragraph):
                    paragraph_number += 1
                    text = block.text.strip()
                    if text:
                        style = getattr(block.style, "name", "") or "Paragraph"
                        segments.append((text, f"{style} · paragraph {paragraph_number}"))
                elif isinstance(block, Table):
                    table_number += 1
                    rows = []
                    for row in block.rows:
                        cells = [cell.text.strip().replace("\n", " / ") for cell in row.cells]
                        rows.append(" | ".join(cells))
                    table_text = "\n".join(row for row in rows if row.strip())
                    if table_text:
                        segments.append((table_text, f"Table {table_number}"))
            if not segments:
                raise ValueError("No readable text was found in this DOCX document.")
            return segments

        raise ValueError("Supported formats: PDF, DOCX, TXT, Markdown, CSV and LOG.")

    @classmethod
    def _split_chunks(cls, text: str) -> list[str]:
        chunks: list[str] = []
        start = 0
        while start < len(text):
            end = min(len(text), start + cls.CHUNK)
            if end < len(text):
                boundary = text.rfind(" ", start + int(cls.CHUNK * 0.65), end)
                if boundary > start:
                    end = boundary
            chunk = text[start:end].strip()
            if chunk:
                chunks.append(chunk)
            if end >= len(text):
                break
            start = max(start + 1, end - cls.OVERLAP)
        return chunks

    def add(self, name: str, data: bytes) -> dict[str, Any]:
        if not name or len(name) > 240:
            raise ValueError("Invalid document name.")
        if not isinstance(data, (bytes, bytearray)):
            raise ValueError("Document data must be bytes.")
        if len(data) > self.MAX_FILE_BYTES:
            raise ValueError("Document exceeds the 15 MB limit.")

        segments = self._extract_segments(name, bytes(data))
        total = 0
        clean_segments: list[tuple[str, str]] = []
        for text, source_ref in segments:
            if total >= self.MAX_TEXT_CHARS:
                break
            cleaned = "\n".join(line.rstrip() for line in text.splitlines()).strip()
            if not cleaned:
                continue
            cleaned = cleaned[: self.MAX_TEXT_CHARS - total]
            total += len(cleaned)
            clean_segments.append((cleaned, source_ref))
        if total < 20:
            raise ValueError("No usable text was found in this document.")

        full_text = "\n\n".join(f"[{ref}]\n{text}" for text, ref in clean_segments)
        digest = hashlib.sha256(data).hexdigest()
        filename = Path(name).name
        suffix = Path(name).suffix.casefold()
        with self._lock:
            try:
                cursor = self.db.execute(
                    "INSERT OR IGNORE INTO knowledge_documents(name,sha256,mime,characters,content) VALUES(?,?,?,?,?)",
                    (filename, digest, suffix, len(full_text), full_text),
                )
                if cursor.rowcount == 0:
                    row = self.db.execute(
                        "SELECT id FROM knowledge_documents WHERE sha256=?", (digest,)
                    ).fetchone()
                    self.db.commit()
                    return {"duplicate": True, "id": int(row["id"])}
                document_id = int(cursor.lastrowid)
                ordinal = 0
                for text, source_ref in clean_segments:
                    for chunk in self._split_chunks(text):
                        self.db.execute(
                            "INSERT INTO knowledge_chunks(document_id,ordinal,content,source_ref) VALUES(?,?,?,?)",
                            (document_id, ordinal, chunk, source_ref),
                        )
                        ordinal += 1
                self.db.commit()
            except Exception:
                self.db.rollback()
                raise
        return {
            "duplicate": False, "id": document_id, "characters": len(full_text),
            "chunks": ordinal, "name": filename,
        }

    def list(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self.db.execute("""
                SELECT d.id,d.name,d.mime,d.characters,d.created_at,
                       COUNT(c.id) AS chunks
                FROM knowledge_documents d
                LEFT JOIN knowledge_chunks c ON c.document_id=d.id
                GROUP BY d.id
                ORDER BY d.created_at DESC,d.id DESC
            """).fetchall()
        return [dict(row) for row in rows]

    def get_document(self, document_id: int, max_chars: int = MAX_READ_CHARS) -> dict[str, Any] | None:
        max_chars = max(1, min(int(max_chars), self.MAX_READ_CHARS))
        with self._lock:
            row = self.db.execute(
                "SELECT id,name,mime,characters,content,created_at FROM knowledge_documents WHERE id=?",
                (int(document_id),),
            ).fetchone()
            if row is None:
                return None
            chunks = self.db.execute(
                "SELECT ordinal,source_ref,content FROM knowledge_chunks WHERE document_id=? ORDER BY ordinal",
                (int(document_id),),
            ).fetchall()
        content = row["content"] or ""
        if not content and chunks:
            # Backward compatibility for documents imported before full text was stored.
            content = "\n\n".join(
                f"[{item['source_ref'] or 'Passage ' + str(item['ordinal'] + 1)}]\n{item['content']}"
                for item in chunks
            )
        return {
            "id": row["id"], "name": row["name"], "mime": row["mime"],
            "characters": row["characters"], "created_at": row["created_at"],
            "content": content[:max_chars], "truncated": len(content) > max_chars,
            "source_refs": list(dict.fromkeys(item["source_ref"] for item in chunks if item["source_ref"])),
        }

    def delete(self, document_id: int) -> bool:
        with self._lock:
            try:
                self.db.execute("DELETE FROM knowledge_chunks WHERE document_id=?", (int(document_id),))
                cursor = self.db.execute("DELETE FROM knowledge_documents WHERE id=?", (int(document_id),))
                self.db.commit()
                return cursor.rowcount > 0
            except Exception:
                self.db.rollback()
                raise

    def search(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        query_terms = _terms(query)
        if not query_terms:
            return []
        limit = max(1, min(int(limit), 10))
        with self._lock:
            rows = self.db.execute("""
                SELECT c.id,c.document_id,c.ordinal,c.content,c.source_ref,d.name
                FROM knowledge_chunks c
                JOIN knowledge_documents d ON d.id=c.document_id
            """).fetchall()
        if not rows:
            return []
        document_frequency = {term: 0 for term in query_terms}
        token_sets = []
        for row in rows:
            words = _terms(row["content"] + " " + row["name"])
            token_sets.append(words)
            for term in query_terms & words:
                document_frequency[term] += 1
        scored = []
        total = len(rows)
        for row, words in zip(rows, token_sets):
            overlap = query_terms & words
            if not overlap:
                continue
            score = sum(2.0 + (total / (1 + document_frequency[term])) ** 0.25 for term in overlap)
            if query.casefold().strip() in row["name"].casefold():
                score += 8.0
            scored.append((score, dict(row)))
        scored.sort(key=lambda item: (item[0], item[1]["document_id"], -item[1]["ordinal"]), reverse=True)
        return [
            {
                "kind": "document", "document_id": row["document_id"],
                "document": row["name"], "chunk_id": row["id"],
                "ordinal": row["ordinal"], "source_ref": row["source_ref"],
                "score": round(score, 3), "text": row["content"],
            }
            for score, row in scored[:limit]
        ]

    def search_documents(self, query: str, limit: int = 5) -> list[dict[str, Any]]:
        passages = self.search(query, limit=10)
        grouped: dict[int, dict[str, Any]] = {}
        for passage in passages:
            document_id = int(passage["document_id"])
            item = grouped.setdefault(document_id, {
                "id": document_id, "name": passage["document"], "score": 0.0,
                "passages": [],
            })
            item["score"] = max(item["score"], passage["score"])
            if len(item["passages"]) < 3:
                item["passages"].append({
                    "source_ref": passage["source_ref"], "text": passage["text"],
                })
        query_folded = query.casefold().strip()
        with self._lock:
            name_rows = self.db.execute(
                "SELECT id,name FROM knowledge_documents WHERE lower(name)=lower(?)", (query.strip(),)
            ).fetchall()
        for row in name_rows:
            grouped.setdefault(int(row["id"]), {
                "id": int(row["id"]), "name": row["name"], "score": 1000.0, "passages": [],
            })
        if query_folded:
            for item in grouped.values():
                if item["name"].casefold() == query_folded:
                    item["score"] += 1000.0
        ordered = sorted(grouped.values(), key=lambda item: (item["score"], item["name"].casefold()), reverse=True)
        return ordered[:max(1, min(int(limit), 10))]

    def close(self) -> None:
        with self._lock:
            self.db.close()
