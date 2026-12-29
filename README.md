# Arcana

Arcana is a Windows desktop assistant with a React interface hosted by Tauri 2 and a local Python service for AI chat, on-device speech recognition, conversation history, and persistent memory. Gemini is the default chat provider; an optional Groq key enables automatic fallback or Groq-only operation.

The Tauri interface uses a unified chat workspace with a macOS-inspired animated top dock, local conversation history, saved memories, accent-colour customisation, microphone input, and selectable British male / Russian male Windows speech voices.

## Tauri desktop setup (Windows 11)

Install:

- Node.js 20 or newer
- Python 3.11
- Rust with the MSVC toolchain
- Microsoft C++ Build Tools and Windows SDK
- WebView2 Runtime

From the repository root (the folder containing `package.json`), open **Command Prompt** and install the frontend and Python sidecar dependencies:

```cmd
py -3.11 -m venv .venv-tauri
.venv-tauri\Scripts\activate.bat
python -m pip install --upgrade pip
python -m pip install -r requirements-tauri.txt
npm install
```

On first launch, Arcana opens an in-app setup screen. Enter at least one Gemini or Groq API key; YouTube and Last.fm credentials are optional. Credentials entered in the app are encrypted with Windows DPAPI for the current Windows user and stored in Arcana's per-user application-data folder. They are never written to `.env`, displayed in full, or committed to Git. You can update them later in **Settings → Manage API keys**.

Gemini is tried first when both AI providers are configured. Groq can be selected as the primary provider or enabled as a fallback. Model names can still be overridden with `GEMINI_MODEL` and `GROQ_MODEL` in a developer environment.

Launch Arcana:

```cmd
npm run tauri:dev
```

The development command automatically generates the Tauri icon set from the tracked `app-icon.svg`, builds the Python sidecar, and starts Tauri. You do not need to create `icon.ico` manually.

Create Windows installers:

```cmd
npm run tauri:build
```

Keep `.venv-tauri` activated when running the Tauri commands. This keeps the Tauri sidecar dependencies separate from the terminal environment.

The sidecar build creates `src-tauri/binaries/arcana-service-x86_64-pc-windows-msvc.exe` automatically. It is generated locally and is intentionally not committed. The build script uses the active Python environment, so install `requirements-tauri.txt` into that same environment before running the Tauri commands.

## API key and local data

The desktop app stores API credentials in an encrypted `credentials.bin` file inside Arcana's per-user application-data directory. Windows DPAPI ties decryption to the current Windows user account. Credentials are loaded into the service process at startup and are never written to an environment file. Developer environment variables and an optional local `.env` remain supported for development only; the first-run setup screen is the normal user workflow.

Tauri stores the local database, encrypted credentials and settings in its application-data directory rather than the installation folder. Conversation history is kept in `jarvis.db`; preferences are stored in `arcana_settings.json`.

## Current Tauri service endpoints

The local service binds only to `127.0.0.1:8765` and exposes:

- `GET /health` — service readiness
- `GET /setup/status`, `GET /keys`, `POST /keys/save` — first-run setup and DPAPI-encrypted local API credentials
- `GET /ai/providers` — configured AI providers and fallback routing status
- `GET /conversations`, `POST /conversations` — list and create separate chats
- `GET /conversations/{id}/messages` — load one chat
- `PATCH /conversations/{id}`, `DELETE /conversations/{id}` — rename or delete a chat
- `GET /messages` — compatibility endpoint for recent messages
- `POST /chat` — send a message to a selected conversation
- `POST /research/search` — search public web sources, extract bounded page text and generate a cited research brief
- `POST /listen` — transcribe one phrase locally with Vosk
- `POST /voice/session/start`, `POST /voice/session/stop` — start/stop the opt-in local wake-word listener
- `GET /voice/session/status`, `GET /voice/session/events` — voice session state and recognised phrase events
- `GET /voices` — report installed Windows speech voices
- `POST /speak` — test the selected local speech voice
- `GET /memories` — list saved memories
- `GET /settings` and `POST /settings` — read and save preferences

Spoken replies use Windows System.Speech locally and do not make an additional Gemini TTS request. Arcana looks for an installed English (United Kingdom) male voice or Russian (Russia) male voice. If one is missing, install the corresponding speech voice under Windows Settings → Time & language → Speech, then restart Arcana. Microphone input uses browser speech recognition when the WebView provides it. The offline fallback uses Vosk with an English (India) model that Arcana downloads from alphacephei.com on first use, so it needs an internet connection once. The offline fallback supports English only, so choose British Male to use it.

## Terminal version

A simple text-only version runs in the terminal:

```powershell
py -3.11 -m venv venv
venv\Scripts\python.exe -m pip install -r requirements.txt
venv\Scripts\python.exe main.py
```

The older Qt desktop app has been removed. The Tauri app replaces it.

## Privacy

Typed chat sends the message, bounded recent conversation history, and relevant saved memories to the configured AI provider (Gemini by default, or Groq when selected by the fallback router). If both keys are configured, Groq is contacted only when Gemini fails before producing streamed text. The local database remains on this device. **LISTEN** captures audio only after it is requested; Vosk performs transcription locally and only the recognized text is sent to the configured AI provider when you submit it. The service binds to the loopback interface and is started and stopped with the Tauri application.

The Tauri interface loads its fonts from the app itself and makes no font requests to external sites.

## Live web research

Arcana automatically searches the public web for clearly time-sensitive questions and explicit requests to browse online. The existing Modules → Research workspace also supports manual multi-source research, bounded article extraction and AI-generated cited briefs. Search uses DuckDuckGo's public HTML results and requires no search API key. See [docs/RESEARCH.md](docs/RESEARCH.md) for behaviour, privacy and limitations.

## Phase 1 Brain

The Brain workspace provides locally stored memory categories and importance metadata, duplicate suggestions, cross-conversation recall, conversation summaries, a document library for PDF/TXT/Markdown/CSV/LOG files, passage retrieval in chat context, and Gemini/Groq routing controls. Document extraction and indexing are local. Search uses a lightweight local lexical relevance ranker with token overlap; it is not an embedding-based semantic search engine. PDF support extracts selectable text and does not perform OCR on scanned pages. Uploads are limited to 15 MB per file and 250 PDF pages.

## Music tab (adapted from Resona)

The Music tab brings Resona's architecture into Arcana:

- **Server-side provider layer.** The UI calls the local sidecar (`/music/search`, `/music/trending`, `/music/status`). The sidecar holds the YouTube key, so it never reaches the frontend. Providers live in `music/providers.py`.
- **Quota and cache.** A local daily quota estimate (Pacific-time reset) blocks requests before they reach Google, and results are cached for 24 hours. Google's own quota count remains authoritative.
- **Two sources.** YouTube (optional `YOUTUBE_API_KEY`, entered in Arcana's first-run setup or Settings) and Audius (no key needed, with failover between discovery nodes).
- **Equalizer for local files.** A 10-band Web Audio equalizer with presets, implemented in `src/audio/equalizer.ts`. It works only on audio files you pick from your computer.
- **Personalised radio.** The local recommender ranks tracks from listening history and saved music. Audius related-track discovery seeds radio queues; the queue requests another batch when it runs out.
- **Persistent discovery cache.** Search, trending and related-track metadata are cached locally for up to 24 hours, surviving Arcana restarts and reducing repeat provider calls.
- **Offline downloads.** Audius tracks are offered for download only when the creator has enabled public downloads and the track is not marked as gated. YouTube audio is never extracted or downloaded.

Limits: YouTube playback is an embed, so the equalizer and any real audio visualizer can't process it. Audius playback also skips the equalizer, because its streams don't reliably allow the cross-origin audio access that Web Audio needs. The equalizer gets silent output if that access is missing, so it's disabled there rather than risking silence. Resona's Supabase accounts and Android native audio code are not included.

## Phase 2 voice sessions

Arcana now supports an explicitly enabled, local wake-word session:

- Open **Voice** and turn on **Wake word & continuous conversation**.
- Say **“Arcana”** or **“Hey Arcana”** to activate a conversation. Wake detection uses a restricted Vosk phrase grammar followed by an independent full-model confirmation, reducing accidental activations from unrelated speech.
- Speak naturally; phrase boundaries are detected locally using SpeechRecognition's energy/pause detector, and Vosk transcribes each phrase on the computer.
- Arcana speaks replies through the selected Windows voice. Say **“stop”** or **“stop speaking”** to interrupt a reply, **“end voice session”** to pause the conversation, or switch the toggle off to close the microphone.
- After 30 seconds without speech, the active conversation pauses and the wake word is available again.

Wake-word mode is **off until explicitly enabled**. The microphone remains active while the toggle is on; transcription is local and does not send raw audio to Gemini or Groq. Phrase text is sent to the selected AI provider only after wake-word activation. The assistant's own audio is ignored during speech to reduce feedback. Wake detection uses two local Vosk passes only when SpeechRecognition detects a phrase: a restricted wake grammar first, then full-model confirmation. Phrase capture is tuned for quicker response. This is still software keyword spotting rather than a dedicated neural wake-word model; echo cancellation, device-specific tuning and real-world false-accept testing remain future improvements.

## Voice (redesigned)

- **Speaking** (`providers/speech_output.py`): replies are read by Windows System.Speech through a single queued worker. Text is passed in a temporary file, so long replies and any characters are safe. A new reply cuts off the current one. Voice-selection and playback failures are reported with specific messages.
- **Listening** (`providers/speech_input.py`): offline Vosk recognition on this computer. The speech model downloads once from the official Vosk site, and is extracted with path and size checks.
- **Voice check**: the Voice tab's "Run voice check" button tests each step (Windows, PowerShell, installed voices, speech packages, offline model, microphone) and says which one needs fixing.
- **Stop speaking** cuts off the current reply.

The voice check is the best first step on a new machine. It tells you exactly which requirement is missing.

## Themes

Open **Appearance** to pick a theme:

- **JARVIS**: navy and cyan, with the animated HUD behind everything.
- **Minimal**: neutral greys with a light accent. The HUD is off by default.
- **Retro terminal**: amber monospace text with scanlines.

Every colour can be changed on its own (screen, panels, cards, borders, text, accent, HUD and status colours). Use **Reset** to return one colour to its theme value. Applying a theme clears your colour changes.

See [ROADMAP.md](ROADMAP.md) for what's next.

## Installing Arcana (one-click installer)

1. Download `Arcana_<version>_x64-setup.exe` from the build's **Arcana-Setup** artifact, or from the Releases page once it's published.
2. Double-click it. It installs just for your user account, so no administrator password is needed.
3. If Microsoft's WebView2 runtime is missing, the installer adds it automatically.
4. Start Arcana from the Start menu. On first launch, the setup screen asks for a Gemini or Groq API key. You can optionally add YouTube and Last.fm credentials there too; Arcana encrypts them for your Windows account and stores them locally. No `.env` editing is required.

To build the installer yourself on Windows, run `npm run tauri:build`. The file appears in `src-tauri\target\release\bundle\nsis\`.

## Local API (endpoints)

Arcana's Python service listens only on `127.0.0.1:8765`, so these endpoints are reachable only from this computer. The window uses all of them.

**Chat and conversations**

| Method | Path | What it does |
|---|---|---|
| POST | `/chat` | Send a message and get the full reply at once |
| POST | `/chat/stream` | Send a message, or edit or regenerate one, and stream the reply |
| GET | `/conversations` | List conversations, newest first |
| POST | `/conversations` | Start a new conversation |
| PATCH | `/conversations/{id}` | Rename a conversation |
| DELETE | `/conversations/{id}` | Delete a conversation and its messages |
| GET | `/conversations/{id}/messages` | Messages of one conversation, with their IDs |
| GET | `/messages` | Recent messages across the newest conversation |

**Quick actions**

| Method | Path | What it does |
|---|---|---|
| POST | `/actions/propose` | Describe a quick action for you to confirm. Nothing runs yet |
| POST | `/actions/{id}/confirm` | Run a confirmed action once |
| POST | `/actions/{id}/cancel` | Cancel a waiting action |

**Memory and export**

| Method | Path | What it does |
|---|---|---|
| GET | `/memories` | Search memories (`q`, optional `tag`, `limit`) |
| GET | `/memories/tags` | Every tag in use, with counts |
| PATCH | `/memories/{id}` | Edit a memory's text and tags |
| DELETE | `/memories/{id}` | Delete a memory |
| GET | `/export` | Download all chats and memories as JSON |

**Voice**

| Method | Path | What it does |
|---|---|---|
| POST | `/listen` | Record one phrase from the microphone and transcribe it offline |
| POST | `/speak` | Speak a short test sentence |
| POST | `/voice/stop` | Stop the current reply |
| GET | `/voice/state` | Whether Arcana is speaking or listening, and the last speech error |
| GET | `/voice/diagnostics` | The voice check: Windows, PowerShell, voices, packages, model and microphone |
| GET | `/voices` | Installed Windows voices, and which one matches each profile |

**Music**

| Method | Path | What it does |
|---|---|---|
| GET | `/music/search` | Search YouTube or Audius (`source`, `q`) |
| GET | `/music/trending` | Popular tracks (`source`, `region`) |
| GET | `/music/status` | Which sources are ready, and the local quota estimate |
| GET | `/music/library` | Saved tracks and playlists |
| POST | `/music/saved` | Save a track |
| DELETE | `/music/saved/{source}/{track_id}` | Remove a saved track |
| POST | `/music/playlists` | Create a playlist |
| GET | `/music/playlists/{id}` | Tracks in a playlist |
| DELETE | `/music/playlists/{id}` | Delete a playlist |
| POST | `/music/playlists/{id}/tracks` | Add a track to a playlist |
| DELETE | `/music/playlists/{id}/tracks/{item_id}` | Remove a track from a playlist |

**Settings, keys and reports**

| Method | Path | What it does |
|---|---|---|
| GET | `/health` | Whether an AI chat provider is ready, and which `.env` files were found |
| GET | `/settings` | Current settings |
| POST | `/settings` | Save settings (validated) |
| GET | `/keys` | Whether each key is set, with only its last four characters |
| GET | `/reports` | How many local error reports exist |
| GET | `/reports/text` | Download the error reports as text, with keys removed |
| POST | `/reports/client` | Save an error reported by the window |
| DELETE | `/reports` | Clear the error reports |
| GET | `/openapi.json` | The machine-readable description of all endpoints |

**Privacy:** error reports and exports stay on this computer. Keys are removed from reports, and `/keys` never returns a full key.


## Windows integration (Phase 3)

The **System** workspace provides local system telemetry, Start Menu application discovery,
filename-only search in common user folders, visible-window controls, clipboard tools and hardware controls.

- **Volume:** read system volume and mute state; set volume or mute/unmute through the Windows audio endpoint.
- **Brightness:** read and set the built-in display brightness where the monitor exposes the Windows WMI interface. Many external monitors do not.
- **Wi-Fi and Bluetooth:** report adapter/connection information and open the relevant Windows Settings pages. Windows retains control of radio switching; Arcana does not silently disable network adapters or Bluetooth devices.
- **Battery and power:** show battery percentage, estimated battery health from the Windows battery report, and the active power plan.
- **Notifications:** open Windows notification settings to manage permissions, banners and quiet hours. Windows does not provide ordinary desktop apps with general access to read or dismiss other apps' notification history.
- **Files and folders:** filename search includes matching folders as well as files. Search results can be opened directly after confirmation. Search remains filename-only; file contents are not indexed or read.

App launching, window changes, opening search results and hardware changes use fresh, one-time confirmation tokens. Clipboard access remains off by default and resets when Arcana restarts. System telemetry does not collect process names, command lines or file contents. All controls run locally in the desktop sidecar; unsupported hardware reports an unavailable state rather than pretending a control worked.

API: `GET /windows/system`, `GET /windows/apps`, `GET /windows/files?q=...`,
`GET /windows/windows`, `GET /windows/controls/status`,
`POST /windows/actions/propose`, `POST /windows/actions/{token}/confirm`, `POST /windows/actions/{token}/cancel`,
`POST /windows/permissions/clipboard`, `GET/PUT /windows/clipboard`, `GET /intelligence/policy`, and `POST /intelligence/plan/prepare`.


## Phase 4 — Unified intelligence and action engine

Chat now has a bounded natural-language Windows intent router. It recognises a small set of explicit requests such as checking volume/battery/Wi-Fi/brightness, setting volume or brightness, muting audio, searching common user folders, and opening an installed app or matching file. Changes and launches are converted into one-time, expiring confirmation proposals; nothing is executed from raw model output or arbitrary user text. Requests outside this supported grammar continue to the normal Gemini/Groq conversation path.

This is an initial deterministic action layer, not unrestricted autonomous computer control. App/file matching can be ambiguous, file search remains filename-only, and multi-step planning, broad semantic intent parsing, and physical Windows validation remain future work.


### Phase 4 defaults and API usage

Arcana now defaults to **selective cloud reasoning**, **Groq automatic fallback off**, and **local memory enabled for future task planning**. Existing settings are migrated to these defaults when the Phase 4 policy is first introduced. The Settings page exposes these preferences. These preferences do not change ordinary chat: normal AI conversations still use the configured primary provider. The current Windows intent grammar and system controls run locally and do not make a Gemini/Groq request. The local task-planning preparation endpoint now retrieves task-relevant saved memories, prior conversation excerpts and summaries from SQLite, ranks them, filters expired memories, and applies strict context limits. This retrieval is local-only and makes no Gemini/Groq request. The endpoint prepares context for a planner; AI-generated multi-step plans and execution are still future work.


## Phase 5 — Task planning and execution

The **Tasks** workspace turns a goal into a persisted plan. Plans use a strict tool registry: model output is treated as untrusted data, validated against exact tool names and argument schemas, and never interpreted as code. The planner uses local deterministic planning when cloud reasoning is disabled or unavailable. With the cloud policy set to **Selective**, Gemini/Groq planning is attempted only for requests that appear multi-step; **Always** requests cloud planning for every task. Any invalid or failed model plan falls back to the local planner.

Relevant saved memories, prior conversation excerpts and summaries are retrieved locally when the memory-planning setting is enabled. The bounded context is supplied to the planner; it is not itself a permission to perform an action.

Task plans and step results are saved in the existing local SQLite database and can be revisited, run, resumed after a failed step, or cancelled. Read-only registered tools can run automatically. Opening a file or launching an application only creates an expiring Windows confirmation proposal; the user must explicitly confirm it. There is no shell, PowerShell, arbitrary script, or free-form command tool.

Current tool coverage includes Windows status, filename search, Start Menu application discovery, local memory/conversation recall, and direct knowledge-library search, document reading and summarisation. The local library accepts PDF, DOCX, TXT, Markdown, CSV and LOG files. PDF passages retain page references; DOCX extraction includes paragraphs and tables; text files retain line-range references. Full extracted text is stored locally in SQLite and can be read from the Tasks workspace. Document reading is bounded to 30,000 characters per task result, while summarisation can process up to 100,000 locally.

Document summaries are local and extractive by default. An explicit **Allow cloud document summarisation** setting is off by default; only when enabled may Arcana send the selected document text to the configured provider. Cloud summarisation is bounded to 40,000 characters and uses section summaries followed by a combined summary. If the provider is unavailable or the document exceeds that limit, Arcana falls back to local summarisation. Ambiguous document matches are rejected with the matching filenames instead of silently choosing the wrong document.

Scanned image-only PDFs still need OCR and currently return a clear unsupported-text message. The library does not yet extract embedded images, preserve complex page layout, or support XLSX/PPTX. Writing/saving files, web actions, messaging, and other unsupported operations remain manual steps rather than being falsely reported as completed. Full undo is not possible for actions that Windows does not expose a reversible API for.

### Document and knowledge tools

| Tool | Purpose |
|---|---|
| `knowledge.search` | Retrieve ranked passages from imported local documents, with page/line/table references |
| `knowledge.read_document` | Read the selected document's extracted text, with a bounded output and truncation indicator |
| `knowledge.summarise_document` | Create a local extractive summary, or an opt-in provider-assisted summary |

These tools operate on documents already imported in **Brain → Knowledge**. They do not search arbitrary disk files or upload documents during import. The document-processing privacy setting is separate from the cloud task-planning setting.


## Phase 6 — Deep Knowledge Intelligence (planned)

Phase 6 builds on the new document tools and turns Arcana's imported library into a research assistant rather than a filename-and-passage index. The goal is to answer questions across several documents with traceable page-level evidence, compare sources, and make retrieval more reliable without sacrificing the local-first privacy model.

Planned capabilities:

- Hybrid semantic and lexical retrieval, with local embeddings and reranking rather than keyword overlap alone.
- Grounded question answering across one or many documents, with citations to the exact document and page/section.
- Cross-document summaries, comparisons, contradiction detection and source-aware study notes.
- Local OCR for scanned PDFs and image-based pages, with an explicit status when OCR cannot read a page.
- Better extraction of tables, headings, formulas and document structure, plus support for additional office formats where dependencies remain lightweight.
- Incremental re-indexing, document version detection, duplicate handling and reliable deletion of derived chunks.
- Knowledge-library filters, collections and tags that can be used directly by the task planner.
- Voice-driven questions and follow-up tasks over the local library.

Privacy remains central: imports and indexing stay local; any future cloud analysis must be explicitly enabled and clearly disclose which document text will leave the computer. Phase 6 is a plan, not implemented functionality.


## Conditional routines and local-file plugins

Reusable routines can include up to five conditions: selected weekdays, a time window, a minimum number of open tasks, and whether a reminder is due. When a condition is not met, Arcana records a skipped run and its reason instead of executing the routine. Scheduled task-creation routines support one-off, daily, weekday-only, weekly and monthly schedules while Arcana's scheduler is running.

The built-in **ICS Calendar Import** plugin imports user-selected `.ics` files into the local calendar. The **Markdown Task Lists** plugin reads checkbox tasks from Markdown files imported through the Tasks workspace. Both operate on local files and can be enabled or disabled independently. External plugin packages remain declarative manifests and static assets only; Arcana does not execute uploaded scripts or binaries.

## Productivity workspace and capability plugins

Arcana now includes a separate local-first productivity database (`productivity.db`) and a modular capability registry. Built-in modules provide a private local calendar, to-do list, notes, reminders, reusable routines, and the existing Arcana Music capability. The Productivity workspace includes a configurable dashboard with visibility, titles, and ordering controls, plus safe arithmetic tools.

The routine engine accepts only a small allow-list of declarative actions (open a workspace, create a to-do, start a bounded study timer, or show a message). It does not run shell commands, scripts, or arbitrary code. Routine execution and task creation are local. Calendar events, notes, reminders, routines, and to-dos persist locally.

Google Calendar is represented as a connector plugin slot but remains disabled until an authorised Google account integration is configured in the Arcana app. The local calendar is not a Google Calendar sync. Reminders are stored locally; native Windows notifications and delivery while Arcana is closed still require a native scheduler/notification integration. Event-triggered conditional automation is not yet implemented. The calculator parses a restricted arithmetic grammar and never uses `eval`.

Productivity API routes are under `/productivity`: `/overview`, `/plugins`, `/todos`, `/notes`, `/calendar`, `/reminders`, `/routines`, `/widgets`, and `/calculate`.


Music integration now records the most recent 100 YouTube/Audius plays locally, exposes a Recently Played view, and offers a lightweight artist-based discovery shortcut. Chat and recognised voice turns can route simple commands such as "play [track]", "search music for [query]", "pause music", and "next song" to the Music workspace. Similar-track discovery currently searches using the current track's artist and title; it is not a trained recommendation model. The WebView Media Session API receives track metadata and supported transport actions. A true streaming waveform is not claimed: YouTube's cross-origin iframe does not expose its audio samples, and Audius analysis depends on stream CORS support.

The Quick Tools workspace includes a safe arithmetic calculator, provider-backed translation, and DuckDuckGo HTML search. Translation sends the supplied text to the configured AI provider. Web search sends the query to DuckDuckGo and returns result titles, snippets and links; opening full result pages is handled by the browser.

The productivity endpoints also include `GET /productivity/schedules`, `POST /productivity/routines/{id}/schedule`, `DELETE /productivity/schedules/{id}`, `POST /productivity/translate`, and `GET /productivity/search?query=...`. One-time scheduled routines are executed by a lightweight worker while Arcana is running, and currently accept only routines that create local to-do items. Recurrence, native Windows background delivery, and event-triggered automation remain future work. Music history is available through `GET/POST/DELETE /music/history`.

Custom dashboard text widgets can be added from **Productivity → Overview → Customise dashboard**. Built-in widgets can be shown/hidden, renamed and reordered with the position controls. The widget system is intentionally data-only; it does not execute embedded scripts.


## Advanced capabilities

The Advanced workspace exposes optional capabilities and their setup status:

- **Semantic memory and knowledge search.** Optional local SentenceTransformers embeddings index saved memories and document passages. The model must already be cached locally. Document answers use retrieved passages and inline numbered citations; lexical grounded Q&A remains available without the optional model.
- **Scanned-document OCR.** Optional Pillow, pytesseract, pypdfium2 and the Tesseract Windows executable. OCR output is imported into the local knowledge library.
- **Automatic folder indexing.** Register folders inside the current Windows user profile. Arcana checks them every two minutes while the service is running, imports supported file types and removes stale source references. Files are not uploaded to a cloud service for indexing.
- **Research reports.** DuckDuckGo discovery followed by bounded webpage extraction and AI reports with source URLs and inline citations. Private/local IP addresses, non-standard ports, redirects and non-HTML responses are blocked.
- **Weather.** Current conditions from Open-Meteo using coordinates entered by the user.
- **Recurring calendar events and routines.** Local recurrence options are daily, weekly and monthly.
- **Event-driven routines.** App-running, headphone-output, network-connected, low-battery and idle-time triggers are polled while the scheduler is active. Triggered routines are restricted to creating local tasks.
- **Background reminders and schedules.** Optional native toast notifications use winotify. To keep local schedules running after the main window closes, the source checkout includes user-level Task Scheduler scripts in `scripts/`. Run `install_background_task.ps1` manually to opt in; `uninstall_background_task.ps1` removes it. The background worker needs Python and the Arcana dependencies available on the machine. It also keeps registered knowledge folders indexed while it is running.
- **Google Calendar.** Optional OAuth desktop flow and event import/export. Supply a Google OAuth Desktop client JSON file as `google-oauth-client.json` in Arcana's data directory (or set `GOOGLE_OAUTH_CLIENT_FILE`). Install `optional-capabilities-requirements.txt`, connect explicitly in Advanced, then run Sync.
- **External plugins.** ZIP packages are accepted only as declarative manifests and static assets. Executable code is rejected and packages are not run. Requested capabilities must be explicitly granted. This is a safe registry/SDK foundation, not an executable third-party plugin runtime or marketplace.
- **Live music spectrum.** Audius playback can drive a circular Web Audio analyser when the stream permits cross-origin analysis. YouTube's embedded player remains outside the browser audio graph. Global media controls use the WebView Media Session API where supported.
- **HUD activity.** The HUD distinguishes listening, thinking, speaking and standby states.
- **Learning insights.** Local study sessions started from routines are recorded with subject, duration and completion. The Advanced workspace summarises study time, frequent subjects, active hours, task totals and note tags from the last 30 days.
- **Document editor.** Create and edit Markdown, plain-text and CSV files in the user's `Documents/Arcana` folder. The task engine can list, read, create and update these local documents through its allow-listed tools.
- **Windows radio controls.** Direct Wi-Fi and Bluetooth radio toggles use the optional Windows Radio API bindings and remain behind expiring confirmation tokens. If the optional `winsdk` package is absent, the Settings handoff remains available.

Optional dependencies are kept out of the default Windows build to avoid adding large model/OCR packages and external setup to every installation. Install only the capabilities you want:

```powershell
python -m pip install -r optional-capabilities-requirements.txt
```

For an installed Tauri build, install the optional packages in the same Python environment used to build the sidecar, then rebuild the sidecar so PyInstaller can collect them. Large model dependencies can make the sidecar substantially bigger. Tesseract itself is a separate Windows installation and must be on PATH.\n\nSome capabilities still require provider-side setup, optional packages, Windows hardware support, or a running background worker. They are not silently enabled.


## Personalised music discovery, companion and live widgets

Music recommendations now use a local-first hybrid ranker. It learns artist and track-theme affinity from recent listening and saved tracks, applies recency weighting, filters already-played items, diversifies artist results, and explains why a result was suggested. Candidate discovery uses the configured YouTube and Audius providers; one provider can fail without blocking the other. The default ranker is CPU-only and has no additional model dependency.

For optional semantic ranking, install the optional SentenceTransformers dependency and set `ARCANA_RECOMMENDER_MODEL` to a model directory that is already cached locally. Arcana loads it in local-only mode and never downloads it automatically. A practical small starting point is `sentence-transformers/all-MiniLM-L6-v2`; its model files must be present before enabling it. If unavailable, the hybrid artist/theme ranker continues to work.

The **Companion** workspace adds an animated character that follows live listening, thinking and speaking state. It is a visual interface over the existing assistant, not a separate autonomous agent. It respects the operating system's reduced-motion preference.

The **Widgets** workspace provides configurable live data cards: current weather, air quality, five-day forecast, exchange rates and world clocks. Cards can be added and removed independently, configured with coordinates/currency/time zone, and refreshed on a per-widget interval. Weather and air quality use Open-Meteo; exchange rates use Frankfurter. These are allow-listed data sources, not arbitrary scripts or executable widgets.

### Explicit music preference feedback

The Music workspace includes local thumbs-up and thumbs-down feedback. Feedback is stored in the local music library database, never sent to YouTube or Audius, and is used by the CPU-first recommender: liked artists and title themes receive more weight, while disliked tracks are excluded and their artist receives a modest penalty. Feedback can be changed by selecting the opposite rating. No account or external recommendation service is required.


### Last.fm integration

Arcana supports optional Last.fm desktop authorisation using the official browser token flow. Enter the Last.fm API key and shared secret in **Settings → Manage API keys**, then connect from the Music workspace. Arcana never asks for or stores the user's Last.fm password. The resulting session key is encrypted with Windows DPAPI in the user's app-data directory and can be revoked by disconnecting.

The integration updates Now Playing when Audius playback starts and submits an eligible scrobble after at least half the track or four minutes, whichever comes first (tracks shorter than 30 seconds are not scrobbled). It does not extract YouTube audio; YouTube embedded playback is not automatically scrobbled. The integration deliberately uses only Last.fm's currently available free-key write methods; it does not import listening history or use restricted read APIs. Last.fm's December 2026 API policy change means creating a new API key and using history-reading methods requires Pro access; existing keys retain scrobbling and Now Playing access.
