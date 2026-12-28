"""Project workspaces with explicit, isolated resource links.

Project metadata is stored locally in a dedicated SQLite database. Linking a resource
never copies its contents into another project's context; callers must request and
authorise each resource separately.
"""
from __future__ import annotations

import os
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
from urllib.parse import urlparse

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

DATA_DIR = Path(os.environ.get("ARCANA_DATA_DIR", Path(__file__).resolve().parents[1] / "data")).expanduser()
DATABASE = DATA_DIR / "projects.db"
router = APIRouter(prefix="/projects", tags=["projects"])

RESOURCE_TYPES = {"conversation", "document", "note", "task", "browser_research", "url"}


@contextmanager
def _db():
    db = _connect()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _connect() -> sqlite3.Connection:
    DATA_DIR.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DATABASE, timeout=8)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys=ON")
    db.execute("""
        CREATE TABLE IF NOT EXISTS projects (
            id TEXT PRIMARY KEY, name TEXT NOT NULL, description TEXT NOT NULL DEFAULT '',
            instructions TEXT NOT NULL DEFAULT '', colour TEXT NOT NULL DEFAULT '#57d8f4',
            created_at TEXT NOT NULL, updated_at TEXT NOT NULL
        )
    """)
    db.execute("""
        CREATE TABLE IF NOT EXISTS project_resources (
            id TEXT PRIMARY KEY, project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
            resource_type TEXT NOT NULL, resource_id TEXT NOT NULL, label TEXT NOT NULL DEFAULT '',
            created_at TEXT NOT NULL, UNIQUE(project_id, resource_type, resource_id)
        )
    """)
    db.commit()
    return db


class ProjectCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    description: str = Field(default="", max_length=1200)
    instructions: str = Field(default="", max_length=3000)
    colour: str = Field(default="#57d8f4", pattern=r"^#[0-9a-fA-F]{6}$")


class ProjectUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=100)
    description: str | None = Field(default=None, max_length=1200)
    instructions: str | None = Field(default=None, max_length=3000)
    colour: str | None = Field(default=None, pattern=r"^#[0-9a-fA-F]{6}$")


class ResourceCreate(BaseModel):
    resource_type: str = Field(min_length=1, max_length=40)
    resource_id: str = Field(min_length=1, max_length=300)
    label: str = Field(default="", max_length=180)


def _project_row(row: sqlite3.Row, db: sqlite3.Connection) -> dict:
    resources = db.execute(
        "SELECT id, resource_type, resource_id, label, created_at FROM project_resources WHERE project_id=? ORDER BY created_at",
        (row["id"],),
    ).fetchall()
    return {**dict(row), "resources": [dict(item) for item in resources]}


def _require(db: sqlite3.Connection, project_id: str) -> sqlite3.Row:
    row = db.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return row


@router.get("")
def list_projects() -> dict:
    with _db() as db:
        rows = db.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
        return {"items": [_project_row(row, db) for row in rows]}


@router.post("")
def create_project(payload: ProjectCreate) -> dict:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Project name cannot be blank.")
    now = _now()
    project_id = str(uuid4())
    with _db() as db:
        db.execute(
            "INSERT INTO projects(id,name,description,instructions,colour,created_at,updated_at) VALUES(?,?,?,?,?,?,?)",
            (project_id, name, payload.description.strip(), payload.instructions.strip(), payload.colour, now, now),
        )
        return _project_row(_require(db, project_id), db)


@router.get("/{project_id}")
def get_project(project_id: str) -> dict:
    with _db() as db:
        return _project_row(_require(db, project_id), db)


@router.patch("/{project_id}")
def update_project(project_id: str, payload: ProjectUpdate) -> dict:
    changes = {key: value for key, value in payload.model_dump(exclude_unset=True).items() if value is not None}
    if not changes:
        return get_project(project_id)
    if "name" in changes:
        changes["name"] = changes["name"].strip()
        if not changes["name"]:
            raise HTTPException(status_code=422, detail="Project name cannot be blank.")
    changes["updated_at"] = _now()
    assignments = ", ".join(f"{key}=?" for key in changes)
    with _db() as db:
        _require(db, project_id)
        db.execute(f"UPDATE projects SET {assignments} WHERE id=?", (*changes.values(), project_id))
        return _project_row(_require(db, project_id), db)


@router.delete("/{project_id}")
def delete_project(project_id: str) -> dict:
    with _db() as db:
        _require(db, project_id)
        db.execute("DELETE FROM projects WHERE id=?", (project_id,))
    return {"deleted": True, "project_id": project_id}


@router.post("/{project_id}/resources")
def add_project_resource(project_id: str, payload: ResourceCreate) -> dict:
    kind = payload.resource_type.strip().lower()
    resource_id = payload.resource_id.strip()
    if kind not in RESOURCE_TYPES:
        raise HTTPException(status_code=422, detail="Unsupported project resource type.")
    if not resource_id:
        raise HTTPException(status_code=422, detail="Resource ID cannot be blank.")
    if kind == "url":
        parsed = urlparse(resource_id)
        if parsed.scheme not in {"http", "https"} or not parsed.netloc or parsed.username or parsed.password:
            raise HTTPException(status_code=422, detail="Project URLs must be valid HTTP or HTTPS addresses.")
    with _db() as db:
        _require(db, project_id)
        resource_count = db.execute(
            "SELECT COUNT(*) FROM project_resources WHERE project_id=?", (project_id,)
        ).fetchone()[0]
        if resource_count >= 100:
            raise HTTPException(status_code=409, detail="A project can contain at most 100 linked resources.")
        resource_id_row = db.execute(
            "SELECT id FROM project_resources WHERE project_id=? AND resource_type=? AND resource_id=?",
            (project_id, kind, resource_id),
        ).fetchone()
        if resource_id_row:
            return _project_row(_require(db, project_id), db)
        db.execute(
            "INSERT INTO project_resources(id,project_id,resource_type,resource_id,label,created_at) VALUES(?,?,?,?,?,?)",
            (str(uuid4()), project_id, kind, resource_id, payload.label.strip(), _now()),
        )
        db.execute("UPDATE projects SET updated_at=? WHERE id=?", (_now(), project_id))
        return _project_row(_require(db, project_id), db)


@router.delete("/{project_id}/resources/{resource_id}")
def remove_project_resource(project_id: str, resource_id: str) -> dict:
    with _db() as db:
        _require(db, project_id)
        cursor = db.execute("DELETE FROM project_resources WHERE project_id=? AND id=?", (project_id, resource_id))
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Linked resource not found.")
        db.execute("UPDATE projects SET updated_at=? WHERE id=?", (_now(), project_id))
        return _project_row(_require(db, project_id), db)


@router.get("/{project_id}/context")
def get_project_context(project_id: str) -> dict:
    """Return project instructions and references only, never silently merge global memory."""
    with _db() as db:
        project = _require(db, project_id)
        resources = db.execute(
            "SELECT resource_type, resource_id, label FROM project_resources WHERE project_id=? ORDER BY created_at LIMIT 100",
            (project_id,),
        ).fetchall()
        return {
            "project_id": project_id,
            "name": project["name"],
            "description": project["description"],
            "instructions": project["instructions"],
            "resources": [dict(row) for row in resources],
            "context_policy": "project_only_unless_user_explicitly_shares",
        }
