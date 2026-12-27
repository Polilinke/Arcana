"""Explicitly registered local-folder sources for automatic knowledge updates."""
from __future__ import annotations

import hashlib
import os
import sqlite3
import threading
import time
from pathlib import Path
from typing import Any

SUPPORTED={".pdf",".docx",".txt",".md",".markdown",".csv",".log"}
SKIP={"AppData","Windows","Program Files","Program Files (x86)","node_modules",".git","venv",".venv","__pycache__"}

class KnowledgeFolderSources:
    def __init__(self, library: Any, db_path: str | Path):
        self.library=library
        self.db=sqlite3.connect(str(db_path),check_same_thread=False)
        self.db.row_factory=sqlite3.Row
        self.lock=threading.RLock()
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS knowledge_sources(
            id INTEGER PRIMARY KEY AUTOINCREMENT,path TEXT NOT NULL UNIQUE,enabled INTEGER NOT NULL DEFAULT 1,
            last_scan TEXT,last_error TEXT
        );
        CREATE TABLE IF NOT EXISTS knowledge_source_files(
            source_id INTEGER NOT NULL,path TEXT NOT NULL,mtime REAL NOT NULL,size INTEGER NOT NULL,
            digest TEXT NOT NULL,document_id INTEGER,PRIMARY KEY(source_id,path)
        );
        """)
        self.db.commit()

    @staticmethod
    def validate_folder(value: str) -> Path:
        path=Path(value).expanduser().resolve()
        home=Path.home().resolve()
        try: path.relative_to(home)
        except ValueError as exc: raise ValueError("For safety, watched folders must be inside your user profile.") from exc
        if not path.is_dir(): raise ValueError("Choose an existing folder.")
        if any(part in SKIP for part in path.parts): raise ValueError("This system or development folder cannot be watched.")
        return path

    def add(self, value: str) -> dict[str,Any]:
        path=self.validate_folder(value)
        with self.lock:
            cur=self.db.execute("INSERT OR IGNORE INTO knowledge_sources(path,enabled) VALUES(?,1)",(str(path),))
            self.db.commit()
            row=self.db.execute("SELECT * FROM knowledge_sources WHERE path=?",(str(path),)).fetchone()
        return dict(row)

    def list(self):
        with self.lock:
            return [dict(row) for row in self.db.execute("SELECT * FROM knowledge_sources ORDER BY id DESC")]

    def remove(self, ident: int) -> bool:
        with self.lock:
            self.db.execute("DELETE FROM knowledge_source_files WHERE source_id=?",(ident,))
            cur=self.db.execute("DELETE FROM knowledge_sources WHERE id=?",(ident,))
            self.db.commit()
        return cur.rowcount>0

    def scan(self, ident: int | None = None) -> dict[str,Any]:
        with self.lock:
            sources=self.db.execute("SELECT * FROM knowledge_sources WHERE enabled=1"+(" AND id=?" if ident is not None else ""),(() if ident is None else (ident,))).fetchall()
        imported=updated=skipped=0
        errors=[]
        for source in sources:
            root=Path(source["path"])
            count=0
            seen_paths=set()
            truncated=False
            try:
                for current,dirs,files in os.walk(root):
                    dirs[:]=[d for d in dirs if d not in SKIP and not d.startswith(".")]
                    for filename in files:
                        path=Path(current)/filename
                        if path.is_symlink() or path.suffix.casefold() not in SUPPORTED: continue
                        count+=1
                        if count>500:
                            truncated=True
                            break
                        seen_paths.add(str(path))
                        try:
                            stat=path.stat()
                            if stat.st_size>15*1024*1024: skipped+=1; continue
                            with self.lock:
                                old=self.db.execute("SELECT * FROM knowledge_source_files WHERE source_id=? AND path=?",(source["id"],str(path))).fetchone()
                            if old and old["mtime"]==stat.st_mtime and old["size"]==stat.st_size:
                                skipped+=1; continue
                            data=path.read_bytes()
                            digest=hashlib.sha256(data).hexdigest()
                            if old and old["digest"]==digest:
                                with self.lock:
                                    self.db.execute("UPDATE knowledge_source_files SET mtime=?,size=? WHERE source_id=? AND path=?",(stat.st_mtime,stat.st_size,source["id"],str(path))); self.db.commit()
                                skipped+=1; continue
                            result=self.library.add(path.name,data)
                            doc_id=result.get("id")
                            if old and old["document_id"] and old["document_id"]!=doc_id:
                                with self.lock:
                                    referenced=self.db.execute("SELECT 1 FROM knowledge_source_files WHERE document_id=? AND NOT (source_id=? AND path=?) LIMIT 1",(old["document_id"],source["id"],str(path))).fetchone()
                                if not referenced:
                                    self.library.delete(int(old["document_id"]))
                            with self.lock:
                                self.db.execute("""INSERT INTO knowledge_source_files(source_id,path,mtime,size,digest,document_id)
                                    VALUES(?,?,?,?,?,?) ON CONFLICT(source_id,path) DO UPDATE SET
                                    mtime=excluded.mtime,size=excluded.size,digest=excluded.digest,document_id=excluded.document_id""",
                                    (source["id"],str(path),stat.st_mtime,stat.st_size,digest,doc_id))
                                self.db.commit()
                            if old: updated+=1
                            elif not result.get("duplicate"): imported+=1
                        except Exception as exc:
                            errors.append({"file":str(path),"error":str(exc)[:240]})
                    if truncated: break
                if not truncated:
                    orphaned_documents=[]
                    with self.lock:
                        stale=self.db.execute("SELECT path,document_id FROM knowledge_source_files WHERE source_id=?",(source["id"],)).fetchall()
                        for old_file in stale:
                            if old_file["path"] not in seen_paths:
                                self.db.execute("DELETE FROM knowledge_source_files WHERE source_id=? AND path=?",(source["id"],old_file["path"]))
                                referenced=self.db.execute("SELECT 1 FROM knowledge_source_files WHERE document_id=? LIMIT 1",(old_file["document_id"],)).fetchone()
                                if old_file["document_id"] and not referenced:
                                    orphaned_documents.append(int(old_file["document_id"]))
                        self.db.commit()
                    for document_id in orphaned_documents:
                        self.library.delete(document_id)
                with self.lock:
                    self.db.execute("UPDATE knowledge_sources SET last_scan=CURRENT_TIMESTAMP,last_error=NULL WHERE id=?",(source["id"],)); self.db.commit()
            except Exception as exc:
                with self.lock:
                    self.db.execute("UPDATE knowledge_sources SET last_scan=CURRENT_TIMESTAMP,last_error=? WHERE id=?",(str(exc)[:500],source["id"])); self.db.commit()
                errors.append({"folder":str(root),"error":str(exc)[:240]})
        return {"imported":imported,"updated":updated,"skipped":skipped,"errors":errors}

    def close(self):
        with self.lock: self.db.close()
