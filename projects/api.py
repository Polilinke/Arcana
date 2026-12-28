"""Project workspaces with explicit, isolated resource links.

Project metadata is stored locally in SQLite. Resource links retain provenance and
user-authored tags, but never copy source contents or grant new access to them.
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
from pydantic import BaseModel, Field, field_validator

DATA_DIR = Path(os.environ.get("ARCANA_DATA_DIR", Path(__file__).resolve().parents[1] / "data")).expanduser()
DATABASE = DATA_DIR / "projects.db"
router = APIRouter(prefix="/projects", tags=["projects"])

RESOURCE_TYPES = {"conversation", "document", "note", "task", "browser_research", "url"}
MAX_PROJECTS = 250
MAX_RESOURCES_PER_PROJECT = 100
MAX_TAGS_PER_RESOURCE = 12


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
    columns = {row["name"] for row in db.execute("PRAGMA table_info(project_resources)")}
    if "tags" not in columns:
        db.execute("ALTER TABLE project_resources ADD COLUMN tags TEXT NOT NULL DEFAULT ''")
    db.execute("CREATE INDEX IF NOT EXISTS idx_project_resources_project ON project_resources(project_id, created_at)")
    db.execute("CREATE INDEX IF NOT EXISTS idx_project_resources_type ON project_resources(project_id, resource_type)")
    db.commit()
    return db


def _clean_tags(tags: list[str]) -> list[str]:
    cleaned: list[str] = []
    seen: set[str] = set()
    for value in tags:
        tag = " ".join(value.strip().split())[:32]
        key = tag.casefold()
        if tag and key not in seen:
            cleaned.append(tag)
            seen.add(key)
    if len(cleaned) > MAX_TAGS_PER_RESOURCE:
        raise HTTPException(status_code=422, detail=f"At most {MAX_TAGS_PER_RESOURCE} tags are allowed per resource.")
    return cleaned


def _resource_dict(row: sqlite3.Row) -> dict:
    item = dict(row)
    item["tags"] = [tag for tag in item.get("tags", "").split("\n") if tag]
    item["provenance"] = {
        "project_id": item["project_id"],
        "link_id": item["id"],
        "resource_type": item["resource_type"],
        "resource_id": item["resource_id"],
        "linked_at": item["created_at"],
    }
    return item


def _project_row(row: sqlite3.Row, db: sqlite3.Connection) -> dict:
    resources = db.execute(
        """SELECT id, project_id, resource_type, resource_id, label, tags, created_at
           FROM project_resources WHERE project_id=? ORDER BY created_at, id""",
        (row["id"],),
    ).fetchall()
    return {**dict(row), "resources": [_resource_dict(item) for item in resources]}


def _require(db: sqlite3.Connection, project_id: str) -> sqlite3.Row:
    row = db.execute("SELECT * FROM projects WHERE id=?", (project_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Project not found.")
    return row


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
    tags: list[str] = Field(default_factory=list, max_length=MAX_TAGS_PER_RESOURCE)

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str]) -> list[str]:
        return _clean_tags(value)


class ResourceUpdate(BaseModel):
    label: str | None = Field(default=None, max_length=180)
    tags: list[str] | None = Field(default=None, max_length=MAX_TAGS_PER_RESOURCE)

    @field_validator("tags")
    @classmethod
    def validate_tags(cls, value: list[str] | None) -> list[str] | None:
        return _clean_tags(value) if value is not None else None


@router.get("")
def list_projects() -> dict:
    with _db() as db:
        rows = db.execute("SELECT * FROM projects ORDER BY updated_at DESC LIMIT ?", (MAX_PROJECTS,)).fetchall()
        return {"items": [_project_row(row, db) for row in rows]}


@router.post("")
def create_project(payload: ProjectCreate) -> dict:
    name = payload.name.strip()
    if not name:
        raise HTTPException(status_code=422, detail="Project name cannot be blank.")
    now = _now()
    project_id = str(uuid4())
    with _db() as db:
        count = db.execute("SELECT COUNT(*) FROM projects").fetchone()[0]
        if count >= MAX_PROJECTS:
            raise HTTPException(status_code=409, detail=f"Arcana supports at most {MAX_PROJECTS} projects.")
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
    tags = _clean_tags(payload.tags)
    with _db() as db:
        _require(db, project_id)
        existing = db.execute(
            "SELECT id FROM project_resources WHERE project_id=? AND resource_type=? AND resource_id=?",
            (project_id, kind, resource_id),
        ).fetchone()
        if existing:
            if tags or payload.label.strip():
                db.execute(
                    "UPDATE project_resources SET label=?, tags=? WHERE id=?",
                    (payload.label.strip(), "\n".join(tags), existing["id"]),
                )
                db.execute("UPDATE projects SET updated_at=? WHERE id=?", (_now(), project_id))
            return _project_row(_require(db, project_id), db)
        count = db.execute("SELECT COUNT(*) FROM project_resources WHERE project_id=?", (project_id,)).fetchone()[0]
        if count >= MAX_RESOURCES_PER_PROJECT:
            raise HTTPException(status_code=409, detail=f"A project can contain at most {MAX_RESOURCES_PER_PROJECT} linked resources.")
        db.execute(
            """INSERT INTO project_resources(id,project_id,resource_type,resource_id,label,tags,created_at)
               VALUES(?,?,?,?,?,?,?)""",
            (str(uuid4()), project_id, kind, resource_id, payload.label.strip(), "\n".join(tags), _now()),
        )
        db.execute("UPDATE projects SET updated_at=? WHERE id=?", (_now(), project_id))
        return _project_row(_require(db, project_id), db)


@router.patch("/{project_id}/resources/{resource_id}")
def update_project_resource(project_id: str, resource_id: str, payload: ResourceUpdate) -> dict:
    changes = payload.model_dump(exclude_unset=True)
    with _db() as db:
        _require(db, project_id)
        row = db.execute(
            "SELECT id FROM project_resources WHERE project_id=? AND id=?", (project_id, resource_id)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="Linked resource not found.")
        if "label" in changes and changes["label"] is not None:
            db.execute("UPDATE project_resources SET label=? WHERE id=?", (changes["label"].strip(), resource_id))
        if "tags" in changes and changes["tags"] is not None:
            db.execute("UPDATE project_resources SET tags=? WHERE id=?", ("\n".join(changes["tags"]), resource_id))
        if changes:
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
            """SELECT resource_type, resource_id, label, tags, created_at
               FROM project_resources WHERE project_id=? ORDER BY created_at LIMIT ?""",
            (project_id, MAX_RESOURCES_PER_PROJECT),
        ).fetchall()
        return {
            "project_id": project_id,
            "name": project["name"],
            "description": project["description"],
            "instructions": project["instructions"],
            "resources": [
                {**dict(row), "tags": [tag for tag in row["tags"].split("\n") if tag],
                 "provenance": {"resource_type": row["resource_type"], "resource_id": row["resource_id"],
                                "linked_at": row["created_at"]}}
                for row in resources
            ],
            "context_policy": "project_only_unless_user_explicitly_shares",
        }


@router.get("/{project_id}/knowledge-graph")
def get_project_knowledge_graph(project_id: str) -> dict:
    """Return a bounded graph of the project and its explicitly linked references/tags."""
    with _db() as db:
        project = _require(db, project_id)
        rows = db.execute(
            """SELECT id, resource_type, resource_id, label, tags, created_at
               FROM project_resources WHERE project_id=? ORDER BY created_at, id LIMIT ?""",
            (project_id, MAX_RESOURCES_PER_PROJECT),
        ).fetchall()
    nodes = [{"id": f"project:{project_id}", "type": "project", "label": project["name"]}]
    edges = []
    for row in rows:
        resource_node_id = f"resource:{row['id']}"
        nodes.append({
            "id": resource_node_id, "type": row["resource_type"],
            "label": row["label"] or row["resource_id"],
            "resource_id": row["resource_id"],
            "provenance": {"project_id": project_id, "link_id": row["id"], "linked_at": row["created_at"]},
        })
        edges.append({"from": f"project:{project_id}", "to": resource_node_id, "type": "links"})
        for tag in [item for item in row["tags"].split("\n") if item]:
            tag_node_id = f"tag:{tag.casefold()}"
            if not any(node["id"] == tag_node_id for node in nodes):
                nodes.append({"id": tag_node_id, "type": "tag", "label": tag})
            edges.append({"from": resource_node_id, "to": tag_node_id, "type": "tagged"})
    return {"project_id": project_id, "nodes": nodes, "edges": edges, "truncated": len(rows) >= MAX_RESOURCES_PER_PROJECT}
