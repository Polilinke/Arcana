from pathlib import Path

import integrations.credentials as credentials
import integrations.public_services as public_services
from integrations.accounts import connection_status


def test_wikipedia_search_uses_public_api(monkeypatch):
    calls = {}
    def fake_get_json(url, **kwargs):
        calls["url"] = url
        calls["params"] = kwargs["params"]
        return {"query": {"search": [{"title": "Arcana"}]}}
    monkeypatch.setattr(public_services, "get_json", fake_get_json)
    result = public_services.wikipedia_search("Arcana")
    assert result["query"]["search"][0]["title"] == "Arcana"
    assert calls["params"]["list"] == "search"


def test_musicbrainz_rejects_unsupported_entity():
    try:
        public_services.musicbrainz_search("user", "test")
        assert False, "Unsupported entity should be rejected."
    except ValueError:
        pass


def test_public_services_clamp_limits(monkeypatch):
    calls = {}
    def fake_get_json(url, **kwargs):
        calls.update(kwargs["params"])
        return {"recordings": []}
    monkeypatch.setattr(public_services, "get_json", fake_get_json)
    public_services.musicbrainz_search("recording", "test", 999)
    assert calls["limit"] == 25


def test_credential_vault_round_trip_with_test_protection(tmp_path, monkeypatch):
    monkeypatch.setattr(credentials, "protect", lambda value: value)
    monkeypatch.setattr(credentials, "unprotect", lambda value: value)
    vault = credentials.CredentialVault(tmp_path)
    vault.set("github", "test-token")
    assert vault.has("github")
    assert vault.get("github") == "test-token"
    vault.remove("github")
    assert not vault.has("github")


def test_credential_vault_rejects_unknown_provider(tmp_path):
    vault = credentials.CredentialVault(tmp_path)
    try:
        vault.set("unknown", "secret")
        assert False, "Unknown provider should be rejected."
    except ValueError:
        pass


def test_connection_status_reports_public_apis_available(tmp_path):
    status = connection_status(Path(tmp_path))
    assert status["wikipedia"]["connected"] is True
    assert status["musicbrainz"]["connected"] is True
    assert status["listenbrainz"]["connected"] is True
    assert status["microsoft.outlook"]["connected"] is False
