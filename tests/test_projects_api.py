from fastapi import FastAPI
from fastapi.testclient import TestClient

from projects import api


def client_for(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "DATA_DIR", tmp_path)
    monkeypatch.setattr(api, "DATABASE", tmp_path / "projects-test.db")
    app = FastAPI()
    app.include_router(api.router)
    return TestClient(app)


def test_project_resources_are_scoped_and_deleted_with_project(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    created = client.post("/projects", json={
        "name": "Biology revision",
        "description": "Class 10 biology",
        "instructions": "Use NCERT terminology.",
    })
    assert created.status_code == 200
    project = created.json()
    project_id = project["id"]

    linked = client.post(f"/projects/{project_id}/resources", json={
        "resource_type": "document",
        "resource_id": "doc-123",
        "label": "Cell chapter notes",
    })
    assert linked.status_code == 200
    assert linked.json()["resources"][0]["resource_id"] == "doc-123"

    context = client.get(f"/projects/{project_id}/context").json()
    assert context["instructions"] == "Use NCERT terminology."
    assert context["context_policy"] == "project_only_unless_user_explicitly_shares"
    assert context["resources"] == [{
        "resource_type": "document",
        "resource_id": "doc-123",
        "label": "Cell chapter notes",
    }]

    assert client.delete(f"/projects/{project_id}").status_code == 200
    assert client.get(f"/projects/{project_id}").status_code == 404


def test_project_validation_and_duplicate_resource_handling(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    assert client.post("/projects", json={"name": "   "}).status_code == 422
    project = client.post("/projects", json={"name": "Research"}).json()
    path = f"/projects/{project['id']}/resources"
    payload = {"resource_type": "document", "resource_id": "same-id"}
    assert client.post(path, json=payload).status_code == 200
    assert client.post(path, json=payload).status_code == 200
    assert len(client.get(f"/projects/{project['id']}").json()["resources"]) == 1
    assert client.post(path, json={"resource_type": "shell", "resource_id": "x"}).status_code == 422


def test_project_url_links_require_safe_http_schemes(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    project = client.post("/projects", json={"name": "Links"}).json()
    path = f"/projects/{project['id']}/resources"
    assert client.post(path, json={
        "resource_type": "url", "resource_id": "file:///C:/private.txt"
    }).status_code == 422
    assert client.post(path, json={
        "resource_type": "url", "resource_id": "https://example.com/article"
    }).status_code == 200
    assert client.patch(f"/projects/{project['id']}", json={"description": None}).status_code == 200
