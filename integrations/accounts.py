"""Connection metadata for Arcana's first-party integrations."""
from __future__ import annotations
import os, json
from pathlib import Path
from integrations.credentials import CredentialVault

def connection_status(data_dir: Path) -> dict[str, dict]:
    data_dir=Path(data_dir)
    google_client=Path(os.getenv("GOOGLE_OAUTH_CLIENT_FILE",str(data_dir/"google-oauth-client.json"))).expanduser()
    google_token=data_dir/"google-calendar-token.json"
    microsoft_client=bool(os.getenv("MICROSOFT_CLIENT_ID","").strip())
    microsoft_token=data_dir/"microsoft-token-cache.bin"
    vault=CredentialVault(data_dir)
    statuses={}
    for ident, envs, label in [
        ("gemini",("GEMINI_API_KEY",),"API key"),
        ("groq",("GROQ_API_KEY",),"API key"),
    ]:
        configured=all(bool(os.getenv(name,"").strip()) for name in envs)
        statuses[ident]={"configured":configured,"connected":configured,"method":label}
    from music.lastfm import LastFmClient
    statuses["lastfm"]=LastFmClient(data_dir).status()
    for ident in ("notion","discord","github"):
        configured=vault.has(ident)
        statuses[ident]={"configured":configured,"connected":configured,
                         "method":{"notion":"Notion integration token","discord":"Discord bot token","github":"GitHub token"}[ident]}
    from productivity.google_calendar import SCOPES as GOOGLE_SCOPES
    try:
        granted=set(json.loads(google_token.read_text(encoding="utf-8")).get("scopes") or []) if google_token.is_file() else set()
    except (OSError,ValueError,TypeError):
        granted=set()
    google_connected=set(GOOGLE_SCOPES).issubset(granted)
    for ident in ("google.gmail","google.calendar","google.drive","google.docs","google.sheets","google.tasks"):
        statuses[ident]={"configured":google_client.is_file(),"connected":google_connected,
                          "needs_reconnect":google_token.is_file() and not google_connected,"method":"Google OAuth 2.0"}
    youtube_configured=bool(os.getenv("YOUTUBE_API_KEY","").strip())
    statuses["youtube"]={"configured":youtube_configured,"connected":youtube_configured,"method":"YouTube Data API key"}
    for ident in ("microsoft.outlook","microsoft.onedrive","microsoft.todo"):
        statuses[ident]={"configured":microsoft_client,"connected":microsoft_token.is_file(),
                          "method":"Microsoft device-code OAuth"}
    for ident in ("musicbrainz","listenbrainz","wikipedia"):
        statuses[ident]={"configured":True,"connected":True,"method":"Public API"}
    return statuses
