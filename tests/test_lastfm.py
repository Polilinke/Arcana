import hashlib

import pytest

from music.lastfm import LastFmClient, LastFmError


def test_signature_uses_sorted_parameters_and_excludes_format():
    client = LastFmClient(".", api_key="api-key", shared_secret="secret")
    params = {"method": "auth.getToken", "api_key": "api-key", "format": "json"}
    expected = hashlib.md5(b"api_keyapi-keymethodauth.getTokensecret").hexdigest()
    assert client._signature(params) == expected


def test_missing_credentials_are_reported_without_network_access(tmp_path):
    client = LastFmClient(tmp_path, api_key="", shared_secret="")
    assert client.status()["configured"] is False
    assert client.status()["connected"] is False
    with pytest.raises(LastFmError, match="LASTFM_API_KEY"):
        client.start_auth()


def test_auth_url_contains_the_request_token(monkeypatch, tmp_path):
    client = LastFmClient(tmp_path, api_key="api-key", shared_secret="secret")
    monkeypatch.setattr(client, "_request", lambda params, signed=False: {"token": "temporary-token"})
    result = client.start_auth()
    assert result["token"] == "temporary-token"
    assert "api_key=api-key" in result["url"]
    assert "token=temporary-token" in result["url"]


def test_scrobble_does_not_send_without_a_connected_session(tmp_path, monkeypatch):
    client = LastFmClient(tmp_path, api_key="api-key", shared_secret="secret")
    calls = []
    monkeypatch.setattr(client, "_request", lambda *args, **kwargs: calls.append(args))
    client.scrobble({"artist": "Artist", "title": "Track", "duration": 180}, 123456)
    client.update_now_playing({"artist": "Artist", "title": "Track", "duration": 180})
    assert calls == []
