# Arcana first-party integrations

Arcana's integration system is built into the application. It does not load third-party ZIP plugins or execute arbitrary downloaded code.

## Supported catalogue

The catalogue contains the 19 services selected for Arcana:

- Google: Gmail, Calendar, Drive, Docs, Sheets, Tasks and YouTube
- Microsoft: Outlook, OneDrive and Microsoft To Do
- Music: Last.fm, MusicBrainz and ListenBrainz
- AI: Gemini and Groq
- Research and developer: Wikipedia and GitHub
- Productivity and communication: Notion and Discord

The Integrations workspace reports whether each service is publicly available, configured or connected. A catalogue entry is not a claim that every operation is enabled on every account.

## Connection setup

### Google

1. Create a Google Cloud project and enable the Gmail, Calendar, Drive, Docs, Sheets, Tasks and YouTube Data APIs you intend to use.
2. Configure the OAuth consent screen and add the account as a test user while the app is in testing.
3. Create an OAuth client of type Desktop app.
4. Place its downloaded JSON in Arcana's data folder as google-oauth-client.json, or set GOOGLE_OAUTH_CLIENT_FILE.
5. Select Connect account on a Google integration in Arcana.

Arcana requests the scopes declared in productivity/google_calendar.py. Adding scopes means the account must authorise again. Google may require app verification for some sensitive or restricted scopes before general public distribution. The current adapter reads Gmail, Drive, Docs and Sheets data; it can send Gmail messages, create Google Docs, update bounded Sheets ranges and create Google Tasks; Calendar sync is already present. Google API quotas and enabled APIs still apply.

### Microsoft personal account

1. Register a public-client application in Microsoft Entra.
2. Enable public client/device-code flow for the application.
3. Configure the application/client ID as MICROSOFT_CLIENT_ID in Arcana's local environment.
4. Select Connect account, open Microsoft's device sign-in page, enter the code, sign in and approve the requested delegated scopes.
5. Select I have authorised in Arcana to complete token storage.

The current client uses the Microsoft consumer authority for personal Microsoft accounts. The adapter supports reading Outlook messages, listing OneDrive files, reading To Do lists/tasks and sending mail/creating To Do tasks. Provider permissions and account availability still apply.

### API tokens entered in Arcana

The Integrations workspace can validate and store:
- GitHub fine-grained or classic personal access tokens.
- Notion integration tokens.
- Discord bot tokens.
- ListenBrainz user tokens.

Arcana validates each token against its provider before saving it. Tokens are stored locally protected with Windows DPAPI and are never returned to the frontend or sent to the AI model. For Notion, share the relevant page/database with the integration. For Discord, invite the bot to the server and grant only the channel permissions it needs. For GitHub, grant only the repository permissions required by the actions you intend to use.

### Existing Arcana credentials and account flows

- Gemini and Groq use Arcana's existing API-key manager and provider router.
- Last.fm uses the existing API-key/shared-secret setup and Last.fm account authorisation flow in the Music workspace.
- YouTube's existing music/search functionality uses the configured YouTube Data API key; the Google OAuth YouTube search adapter is also available.
- MusicBrainz and Wikipedia provide public APIs.
- ListenBrainz supports public listening-history/recommendation reads; submitting listens requires a user token.

## Current implemented API actions

- Google: Gmail search/read/send, Calendar connect/sync, Drive search, Docs read, Sheets range read, Tasks list/create and YouTube search.
- Microsoft: Outlook message list/send, OneDrive root listing, To Do list/task listing and task creation.
- Wikipedia: article search and summary.
- MusicBrainz: artist, recording, release, release-group and work search.
- ListenBrainz: public listening history and recommendations; authenticated listen submission.
- GitHub: public repository search and authenticated issue creation.
- Notion: search and create a page under a page shared with the integration.
- Discord: bot identity/status and send a channel message.
- Gemini/Groq: existing chat provider routing.
- Last.fm: existing authorisation, Now Playing and scrobbling.

The AI task planner currently exposes read-only integration actions as registered tools. External writes such as sending email/messages, creating Notion pages, GitHub issues and external tasks are available through explicit API actions, not silently executed as planner steps. Confirmation-aware planner support for those writes remains a follow-up.

## Free-use expectations

Arcana itself does not charge for these connections. A free personal account or public API does not mean unlimited usage: provider quotas, rate limits, API availability, developer-app approval, storage limits and scope restrictions remain in force. This catalogue intentionally targets personal/free access rather than business-only plans.
