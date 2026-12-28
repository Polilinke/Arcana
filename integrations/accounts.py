"""Connection metadata for Arcana's first-party integrations.

Secrets are read from the local process environment until the unified encrypted
account store and OAuth flows are wired in. Values are never returned to clients.
"""
from __future__ import annotations
import os
from pathlib import Path

SECRET_ENV = {
    "notion": ("NOTION_API_TOKEN",),
    "discord": ("DISCORD_BOT_TOKEN",),
    "github": ("GITHUB_TOKEN",),
    "gemini": ("GEMINI_API_KEY",),
    "groq": ("GROQ_API_KEY",),
    "lastfm": ("LASTFM_API_KEY","LASTFM_SHARED_SECRET"),
}
def connection_status(data_dir: Path) -> dict[str, dict]:
    data_dir=Path(data_dir)
    google_client=Path(os.getenv("GOOGLE_OAUTH_CLIENT_FILE",str(data_dir/"google-oauth-client.json"))).expanduser()
    google_token=data_dir/"google-integrations-token.json"
    microsoft_client=bool(os.getenv("MICROSOFT_CLIENT_ID"))
    statuses={}
    for ident, variables in SECRET_ENV.items():
        configured=all(bool(os.getenv(name,"").strip()) for name in variables)
        statuses[ident]={"configured":configured,"connected":configured,
                         "method":"API key" if ident in {"gemini","groq","lastfm"} else "integration token"}
    for ident in ("google.gmail","google.calendar","google.drive","google.docs","google.sheets","google.tasks","youtube"):
        statuses[ident]={"configured":google_client.is_file(),"connected":google_token.is_file(),
                          "method":"Google OAuth 2.0"}
    for ident in ("microsoft.outlook","microsoft.onedrive","microsoft.todo"):
        statuses[ident]={"configured":microsoft_client,"connected":False,"method":"Microsoft OAuth 2.0"}
    statuses["musicbrainz"]={"configured":True,"connected":True,"method":"Public API"}
    statuses["listenbrainz"]={"configured":True,"connected":True,"method":"Public API"}
    statuses["wikipedia"]={"configured":True,"connected":True,"method":"Public API"}
    return statuses
