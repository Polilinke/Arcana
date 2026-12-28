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
    project_id = created.json()["id"]

    linked = client.post(f"/projects/{project_id}/resources", json={
        "resource_type": "document",
        "resource_id": "doc-123",
        "label": "Cell chapter notes",
        "tags": ["biology", "NCERT", "biology"],
    })
    assert linked.status_code == 200
    resource = linked.json()["resources"][0]
    assert resource["resource_id"] == "doc-123"
    assert resource["tags"] == ["biology", "NCERT"]
    assert resource["provenance"]["project_id"] == project_id
    assert resource["provenance"]["resource_id"] == "doc-123"

    context = client.get(f"/projects/{project_id}/context").json()
    assert context["instructions"] == "Use NCERT terminology."
    assert context["context_policy"] == "project_only_unless_user_explicitly_shares"
    assert context["resources"][0]["tags"] == ["biology", "NCERT"]
    assert context["resources"][0]["provenance"]["resource_type"] == "document"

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


def test_resource_tags_can_be_edited_and_removed(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    project = client.post("/projects", json={"name": "Research"}).json()
    project_id = project["id"]
    linked = client.post(f"/projects/{project_id}/resources", json={
        "resource_type": "url", "resource_id": "https://example.com", "tags": ["source"]
    }).json()
    resource_id = linked["resources"][0]["id"]

    updated = client.patch(f"/projects/{project_id}/resources/{resource_id}", json={
        "label": "Primary source", "tags": ["primary", "reviewed"]
    })
    assert updated.status_code == 200
    resource = updated.json()["resources"][0]
    assert resource["label"] == "Primary source"
    assert resource["tags"] == ["primary", "reviewed"]

    cleared = client.patch(f"/projects/{project_id}/resources/{resource_id}", json={"tags": []})
    assert cleared.status_code == 200
    assert cleared.json()["resources"][0]["tags"] == []


def test_project_knowledge_graph_is_bounded_and_includes_provenance(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    project = client.post("/projects", json={"name": "Neuroscience"}).json()
    project_id = project["id"]
    client.post(f"/projects/{project_id}/resources", json={
        "resource_type": "document", "resource_id": "doc-a",
        "label": "Neuron notes", "tags": ["biology", "neurons"]
    })
    client.post(f"/projects/{project_id}/resources", json={
        "resource_type": "url", "resource_id": "https://example.com/article",
        "label": "Research paper", "tags": ["biology"]
    })

    graph = client.get(f"/projects/{project_id}/knowledge-graph")
    assert graph.status_code == 200
    payload = graph.json()
    assert payload["nodes"][0] == {
        "id": f"project:{project_id}", "type": "project", "label": "Neuroscience"
    }
    assert sum(node["type"] == "tag" for node in payload["nodes"]) == 2
    assert len([edge for edge in payload["edges"] if edge["type"] == "links"]) == 2
    resource = next(node for node in payload["nodes"] if node["type"] == "document")
    assert resource["provenance"]["project_id"] == project_id
    assert payload["truncated"] is False


def test_tag_limits_and_blank_tags_are_handled(tmp_path, monkeypatch):
    client = client_for(tmp_path, monkeypatch)
    project = client.post("/projects", json={"name": "Limits"}).json()
    path = f"/projects/{project['id']}/resources"
    too_many = [f"tag-{index}" for index in range(api.MAX_TAGS_PER_RESOURCE + 1)]
    assert client.post(path, json={
        "resource_type": "document", "resource_id": "doc", "tags": too_many
    }).status_code == 422
    created = client.post(path, json={
        "resource_type": "document", "resource_id": "doc", "tags": ["  ", "valid"]
    })
    assert created.status_code == 200
    assert created.json()["resources"][0]["tags"] == ["valid"]
