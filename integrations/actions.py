"""Read-only first-party integration actions available to Arcana's task planner."""
from __future__ import annotations
import os
from pathlib import Path
from integrations.http import get_json
from integrations.public_services import (
    wikipedia_search, wikipedia_summary, musicbrainz_search,
    listenbrainz_user_listens, listenbrainz_recommendations,
)
from integrations.credentials import CredentialVault

def execute_read_action(tool: str, args: dict, data_dir: Path):
    data_dir=Path(data_dir)
    if tool=="integrations.wikipedia_search": return wikipedia_search(args["query"])
    if tool=="integrations.wikipedia_summary": return wikipedia_summary(args["title"])
    if tool=="integrations.musicbrainz_search": return musicbrainz_search(args["entity"],args["query"])
    if tool=="integrations.listenbrainz_listens": return listenbrainz_user_listens(args["username"])
    if tool=="integrations.listenbrainz_recommendations": return listenbrainz_recommendations(args["username"])
    if tool=="integrations.github_search":
        token=CredentialVault(data_dir).get("github") or os.getenv("GITHUB_TOKEN","").strip()
        headers={"Accept":"application/vnd.github+json"}
        if token: headers["Authorization"]="Bearer "+token
        return get_json("https://api.github.com/search/repositories",params={"q":args["query"],"per_page":10,"sort":"stars"},headers=headers)
    if tool=="integrations.notion_search":
        token=CredentialVault(data_dir).get("notion")
        if not token: raise RuntimeError("Connect Notion in Productivity → Integrations first.")
        import httpx
        response=httpx.post("https://api.notion.com/v1/search",
            headers={"Authorization":"Bearer "+token,"Notion-Version":"2022-06-28"},
            json={"query":args["query"]},timeout=15.0)
        response.raise_for_status();return response.json()
    if tool=="integrations.discord_bot_status":
        token=CredentialVault(data_dir).get("discord")
        if not token: raise RuntimeError("Connect a Discord bot in Productivity → Integrations first.")
        return get_json("https://discord.com/api/v10/users/@me",headers={"Authorization":"Bot "+token})
    if tool.startswith("integrations.google_"):
        from productivity.api import _google
        client=_google()
        if tool=="integrations.google_calendar_events": return client.calendar_events()
        if tool=="integrations.google_gmail_search": return client.gmail_search(args["query"])
        if tool=="integrations.google_drive_search": return client.drive_search(args["query"])
        if tool=="integrations.google_tasks_list": return client.tasks_list()
        if tool=="integrations.google_youtube_search": return client.youtube_search(args["query"])
    if tool.startswith("integrations.microsoft_"):
        from productivity.api import _microsoft
        client=_microsoft()
        if tool=="integrations.microsoft_mail_list": return client.mail()
        if tool=="integrations.microsoft_drive_list": return client.drive()
        if tool=="integrations.microsoft_todo_lists": return client.todo_lists()
    if tool=="integrations.lastfm_status":
        from music.lastfm import LastFmClient
        return LastFmClient(data_dir).status()
    if tool=="integrations.gemini_status":
        return {"configured":bool(os.getenv("GEMINI_API_KEY","").strip()),"model":os.getenv("GEMINI_MODEL","gemini-3.5-flash-lite")}
    if tool=="integrations.groq_status":
        return {"configured":bool(os.getenv("GROQ_API_KEY","").strip()),"model":os.getenv("GROQ_MODEL","llama-3.3-70b-versatile")}
    raise ValueError("Unsupported official integration action.")
