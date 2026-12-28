"""First-party Arcana service integration catalogue.

This catalogue is intentionally declarative: entries are integrations maintained
inside Arcana, not downloadable or executable third-party plugin packages.
"""
from __future__ import annotations

INTEGRATIONS = [
    {"id":"google.gmail","name":"Gmail","group":"Google","description":"Search, read, draft and manage email.","auth":"Google OAuth 2.0","status":"partial","free_access":"Free personal Google account; API quotas apply."},
    {"id":"google.calendar","name":"Google Calendar","group":"Google","description":"Read calendars, find availability and manage events.","auth":"Google OAuth 2.0","status":"existing","free_access":"Free personal Google account; API quotas apply."},
    {"id":"google.drive","name":"Google Drive","group":"Google","description":"Search, read, upload and organise Drive files.","auth":"Google OAuth 2.0","status":"partial","free_access":"Free personal Google account; API quotas apply."},
    {"id":"google.docs","name":"Google Docs","group":"Google","description":"Create, read and edit documents.","auth":"Google OAuth 2.0","status":"partial","free_access":"Free personal Google account; API quotas apply."},
    {"id":"google.sheets","name":"Google Sheets","group":"Google","description":"Read, update and analyse spreadsheets.","auth":"Google OAuth 2.0","status":"partial","free_access":"Free personal Google account; API quotas apply."},
    {"id":"google.tasks","name":"Google Tasks","group":"Google","description":"Manage task lists and tasks.","auth":"Google OAuth 2.0","status":"partial","free_access":"Free personal Google account; API quotas apply."},
    {"id":"youtube","name":"YouTube","group":"Google","description":"Search videos and work with supported channel and playlist data.","auth":"Public API / Google OAuth for account actions","status":"existing","free_access":"Free access with API quotas and feature restrictions."},
    {"id":"microsoft.outlook","name":"Outlook","group":"Microsoft","description":"Search, read, draft and manage email.","auth":"Microsoft OAuth 2.0 / Graph","status":"partial","free_access":"Free personal Microsoft account; Graph permissions apply."},
    {"id":"microsoft.onedrive","name":"OneDrive","group":"Microsoft","description":"Search and manage cloud files.","auth":"Microsoft OAuth 2.0 / Graph","status":"partial","free_access":"Free personal Microsoft account; storage limits apply."},
    {"id":"microsoft.todo","name":"Microsoft To Do","group":"Microsoft","description":"Create, organise and complete tasks.","auth":"Microsoft OAuth 2.0 / Graph","status":"partial","free_access":"Free personal Microsoft account; Graph permissions apply."},
    {"id":"lastfm","name":"Last.fm","group":"Music","description":"Scrobbling, listening history, charts and taste signals.","auth":"API key + Last.fm account authorisation","status":"existing","free_access":"Free API access; account and API limits apply."},
    {"id":"musicbrainz","name":"MusicBrainz","group":"Music","description":"Artist, release, recording and music metadata.","auth":"Public API","status":"existing","free_access":"Free community API; rate limits and User-Agent policy apply."},
    {"id":"listenbrainz","name":"ListenBrainz","group":"Music","description":"Listening history, submissions and recommendation data.","auth":"Public API / user token for account actions","status":"existing","free_access":"Free API; service limits apply."},
    {"id":"gemini","name":"Gemini","group":"AI","description":"Arcana's Google AI model provider.","auth":"API key","status":"existing","free_access":"Free tier where available; model quotas apply."},
    {"id":"groq","name":"Groq","group":"AI","description":"Fast inference through supported hosted models.","auth":"API key","status":"existing","free_access":"Free developer tier where available; rate limits apply."},
    {"id":"wikipedia","name":"Wikipedia","group":"Research","description":"Search and retrieve encyclopaedia articles.","auth":"Public API","status":"existing","free_access":"Free public API; usage policy applies."},
    {"id":"github","name":"GitHub","group":"Developer","description":"Repositories, issues, commits and pull requests.","auth":"Public API / GitHub OAuth or fine-grained token","status":"partial","free_access":"Free personal account; API rate limits apply."},
    {"id":"notion","name":"Notion","group":"Productivity","description":"Search and manage pages, databases and notes.","auth":"Notion OAuth or integration token","status":"partial","free_access":"Free personal plan; API access and workspace sharing required."},
    {"id":"discord","name":"Discord","group":"Communication","description":"Supported bot-based messaging and server interactions.","auth":"Discord OAuth 2.0 / bot authorisation","status":"partial","free_access":"Free account and developer application; bot/API restrictions apply."},
]

def list_integrations() -> list[dict[str, str]]:
    return [dict(item) for item in INTEGRATIONS]
