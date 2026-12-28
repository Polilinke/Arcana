# Arcana roadmap

Status key: ✅ done · 🔨 in progress · ⏳ planned · 💭 idea

## Now: theme system
- ✅ Three presets: JARVIS (navy HUD), Minimal (neutral greys), Retro terminal (amber monospace with scanlines)
- ✅ Per-element colour control: screen, panels, cards, borders, text, secondary text, accent, highlight, HUD lines, status colours
- ✅ Settings are saved and validated (known tokens and hex colours only)
- ⏳ Message bubble colours as separate tokens
- ⏳ Import and export of a theme as a single file
- ⏳ Font choice for each preset

## Next: screens
- ⏳ Chat: streaming replies, message actions (copy, regenerate, edit), code blocks
- ⏳ Music: queue, playlists, saved tracks, search history
- ⏳ Voice: live transcript while listening, per-profile speed and volume
- ⏳ Memory: search, edit, tags, and grouping by topic
- ⏳ Settings: one place for keys, privacy, and data export

## Assistant features
- ⏳ Quick actions with confirmation ("open Notes", "set a timer"), from a fixed allow-list
- ⏳ Global hotkey to summon Arcana from anywhere
- ⏳ Voice interruption, with echo cancellation and off by default
- 💭 Clipboard and on-screen text helper

## Delivery
- ⏳ Auto-updater page (needs a signing key and a release host, see README)
- ⏳ One-click Windows installer
- ⏳ Crash and error report that stays on the computer

## Easter eggs and extras
- 💭 Special animation for a few trigger phrases
- 💭 Hidden theme, unlocked by a short typed phrase
- 💭 HUD mood that follows the conversation's tone

## Housekeeping
- ✅ Removed the old Qt desktop app and its dependencies
- ⏳ Update the README's endpoint list


## Phase 1 Brain implementation

- [x] Local memory metadata and automatic category inference
- [x] Similar-memory detection and explicit merge action
- [x] Cross-conversation message retrieval
- [x] Local document ingestion, chunking and passage retrieval
- [x] Conversation summary storage and generation endpoint
- [x] Gemini/Groq primary-provider selection and fallback control
- [x] Brain workspace UI for memory, knowledge, recall and providers
- [ ] Embedding-based semantic retrieval (current search is local lexical ranking)
- [ ] OCR for scanned PDFs
- [ ] End-to-end Windows installer and live-provider verification


## Phase 2 — The Voice

- [x] Opt-in local wake-word listener ("Arcana") using Vosk
- [x] Two-pass wake-word verification (restricted grammar plus full-model confirmation)
- [x] Continuous phrase capture with voice-activity / silence detection
- [x] Multi-turn voice session that pauses after 30 seconds of silence
- [x] Voice interruption commands ("stop", "stop speaking", "cancel speech")
- [x] Explicit start/stop control and local-only recognition
- [ ] Echo cancellation and microphone feedback suppression
- [ ] Wake-word accuracy tuning across accents and noisy rooms
- [ ] End-to-end microphone testing on supported Windows hardware


## Phase 3 — Windows integration

- [x] Read-only CPU, memory, battery, storage and uptime telemetry
- [x] Discover and launch Start Menu applications with one-time confirmation
- [x] Bounded filename-only search across common user folders
- [x] List visible windows and confirm focus/minimise/maximise/restore actions
- [x] Clipboard text read/write behind an explicit, session-only permission
- [x] System volume read/set and mute/unmute via the Windows audio endpoint
- [x] Built-in display brightness read/set where WMI exposes support
- [x] Wi-Fi connection and Bluetooth adapter status with Windows Settings hand-off
- [x] Battery health report and active power-plan information
- [x] Windows notification settings hand-off
- [x] Filename search for files and folders, with confirmed open action
- [x] Dedicated System workspace in the desktop UI
- [x] Allow-listed operations, expiring confirmation tokens and integration tests
- [ ] Validate all Windows APIs and installer behaviour on physical Windows hardware
- [ ] Full notification-centre reading/dismissal (not exposed to ordinary desktop apps by Windows)
- [ ] Direct Wi-Fi/Bluetooth radio toggles (currently delegated to Windows Settings)


## Phase 4 — Unified intelligence and action engine

- [x] Deterministic natural-language intent routing for a bounded Windows command set
- [x] Read system volume, brightness, Wi-Fi, Bluetooth, battery and power status from chat
- [x] Propose volume, mute and brightness changes from chat using expiring confirmation tokens
- [x] Resolve application names through Start Menu discovery and request confirmation before launch
- [x] Fall back from application lookup to filename search when a user asks to open an item
- [x] Search common user folders by filename from chat
- [x] Keep unsupported requests on the normal Gemini/Groq conversation path
- [x] Unit tests for intent recognition, bounds and unknown-request fallback
- [ ] Multi-step task planning and resumable workflows
- [ ] Semantic intent understanding beyond the initial deterministic command grammar
- [ ] Conversational result selection for multiple matching files/apps
- [ ] Context-aware tool selection across memory, knowledge library, music and Windows
- [ ] Full hardware testing on physical Windows systems
- [x] Selective cloud-reasoning preference saved in settings
- [x] Disable automatic Groq fallback by default and migrate existing settings
- [x] Enable local-memory planning preference by default
- [ ] Enforce cloud policy in the future AI tool-selection planner
- [x] Retrieve relevant saved memories, prior conversation excerpts and summaries when preparing a task plan (local-only, ranked and bounded)
- [ ] Generate and execute multi-step plans using the prepared memory context
- [ ] Add action logs, cancellation, rollback/undo and task resumption
- [ ] Add voice-driven confirmations and task follow-ups


## Phase 5 — Autonomous task planning and execution

- [x] Task interpreter input with bounded natural-language goal
- [x] Strict tool registry and argument validation; no arbitrary command execution
- [x] Local deterministic planner and optional configured-provider planning with validated JSON
- [x] Apply cloud policy: disabled, selective multi-step reasoning, or always
- [x] Retrieve relevant local memory context before planning, respecting the memory setting
- [x] Persist task plans, ordered steps, results, status and errors in SQLite
- [x] Execute registered read-only Windows and memory tools step by step
- [x] Require one-time confirmation for file opening and app launching
- [x] Pause/resume after failed steps and cancel pending tasks
- [x] Tasks workspace for creating, reviewing, running and cancelling plans
- [x] Bind confirmation tokens to the task that created them
- [x] Add registered knowledge-library search, document reading and document summarisation tools to task execution
- [x] Preserve page, line and table source references in imported document passages
- [x] Add bounded local extractive summaries and optional provider-assisted summaries
- [x] Keep cloud document processing off by default with a separate explicit privacy setting
- [x] Add PDF, DOCX, TXT, Markdown, CSV and LOG extraction to the local knowledge library
- [ ] Safe file creation with previews, explicit destination selection and overwrite protection
- [ ] Integrate music tools into multi-step workflows
- [ ] Durable execution across application restarts while a step is actively running
- [ ] Per-step undo/rollback where the underlying Windows operation supports it
- [ ] End-to-end tests on physical Windows hardware and provider-enabled runs


## Phase 6 — Deep Knowledge Intelligence (planned)

- [ ] Hybrid lexical + local embedding retrieval and reranking
- [ ] Grounded question answering across multiple documents with page/section citations
- [ ] Cross-document summaries, comparisons and contradiction detection
- [ ] Local OCR for scanned PDFs and image-based pages
- [ ] Improved extraction of tables, headings, formulas and layout
- [ ] Additional lightweight office-format support
- [ ] Incremental re-indexing, version detection and robust derived-data deletion
- [ ] Knowledge collections, tags and filters exposed to the task planner
- [ ] Voice-driven research and follow-up tasks over the local library
- [ ] Physical Windows testing for large documents, low-memory systems and provider-enabled summaries


## Productivity expansion — December 2026

- [x] Separate local productivity database and modular capability registry
- [x] Local calendar event storage and management
- [x] Dedicated to-do manager with priority, due date, completion and deletion
- [x] Local notes manager with search and editing
- [x] Persistent reminders with due-state detection and dismissal
- [x] Declarative reusable routines with a strict action allow-list
- [x] Manual routine execution and run history
- [x] Customisable dashboard widgets (visibility, title and ordering)
- [x] Safe arithmetic calculator (restricted AST; no eval)
- [x] Responsive Productivity workspace with restrained motion and reduced-motion support
- [x] Internal capability registry for Arcana's built-in tools
- [ ] Google Calendar authorised account connection and bidirectional sync
- [ ] Native Windows scheduled notifications, including while Arcana is closed
- [x] One-time scheduled execution for task-creation routines while Arcana is running
- [ ] Recurring routines and scheduled execution for UI-action routines
- [ ] Event-driven conditional automation (device, app, network and time triggers)
- [ ] Native notification delivery and reminder snooze actions
- [ ] Calendar/task/notes plugins exposed as task-engine tools
- [x] Voice/text music commands for play, search, pause and next
- [ ] Voice-controlled productivity workflows
- [x] Local recently-played history for YouTube and Audius
- [x] Basic listening-history-based artist discovery and similar-track search
- [ ] Personalised ranking and true cross-provider audio visualisation
- [x] User-created text widgets and built-in widget visibility/title/order controls\n- [ ] Full drag-and-drop layout editing and richer data widgets
- [x] Safe calculator, provider-backed translation, DuckDuckGo web search and AI result summaries
- [ ] End-to-end UI and Windows hardware verification


## Advanced assistant expansion

Implemented in the current feature branch:

- [x] Local semantic search across saved memories and document passages through an optional, cached SentenceTransformers model.
- [x] Grounded multi-document Q&A with numbered source citations; lexical fallback works without embeddings.
- [x] Optional scanned-image and PDF OCR import.
- [x] Explicit local-folder registration and periodic knowledge-library refresh while Arcana is running.
- [x] Local study-session tracking and 30-day learning/activity insights.
- [x] Daily, weekly and monthly routine schedules.
- [x] App-running, headphone-output, network-connected, low-battery and idle-time routine triggers (task-creation routines only).
- [x] Productivity database tools exposed to the task engine.
- [x] Google Calendar OAuth and explicit event synchronisation, pending user-supplied OAuth client credentials.
- [x] Native toast reminder delivery when the optional notification package is installed.
- [x] Opt-in Windows logon background worker scripts.
- [x] Direct Wi-Fi and Bluetooth radio control through optional Windows Radio bindings, with confirmation.
- [x] Drag-and-drop dashboard ordering, live system telemetry and user-configured weather widget.
- [x] HUD listening, thinking, speaking and standby activity states.
- [x] Audius spectrum visualisation when cross-origin audio analysis is allowed; expanded Media Session controls.
- [x] Bounded webpage extraction and AI research reports with source URLs and inline citations.
- [x] Local Markdown, text and CSV document creation/editing, including task-engine tools.

Still intentionally incomplete or environment-dependent:

- [ ] Full Windows notification history reading and management; Arcana can display its own native toast notifications and open Windows notification settings.
- [ ] Background scheduling bundled as a standalone installed service by default. The current opt-in worker requires Python/dependencies and a user-level Task Scheduler registration.
- [ ] Direct radio controls on machines where the optional Windows Radio API is unavailable or denied by Windows.
- [ ] Semantic embeddings in the default lightweight build; install/cache the optional model and rebuild the sidecar.
- [ ] OCR in the default build; install Tesseract and optional dependencies, then rebuild the sidecar.
- [ ] YouTube audio spectrum analysis; cross-origin iframe audio is intentionally not accessible to Web Audio.
- [ ] A separate animated character/companion avatar beyond the existing animated HUD.
- [ ] Richer document formats (DOCX, XLSX and PPTX) and OCR/layout preservation.
- [ ] Full rendered-page extraction for JavaScript-heavy websites and broad multi-source web crawling.


## Phase 7 — Personalisation, companion and dynamic widgets

- [x] CPU-first hybrid music recommender using listening history, saved tracks, recency, content affinity, novelty filtering and artist diversification.
- [x] Explainable recommendation reasons and cross-provider candidate discovery with graceful provider fallback.
- [x] Optional cached SentenceTransformers semantic reranking; local-only loading with no automatic model download.
- [x] Separate animated companion workspace with listening/thinking/speaking states and reduced-motion support.
- [x] Live data API sources for current weather, air quality, five-day forecast and exchange rates.
- [x] Configurable live widget studio with persistent definitions, independent refresh intervals, size options, coordinates, currency and time-zone settings.
- [ ] Add explicit positive/negative track feedback and learn preference weights from user corrections.
- [ ] Add offline evaluation metrics and a small opt-in recommendation quality report.
- [ ] Validate semantic model memory use and inference latency on low-memory Intel CPU hardware.
- [ ] Add companion customisation (appearance, scale, docked/floating mode) and richer interaction animations.
- [ ] Embed selected live widgets into the main Productivity dashboard and add full drag/drop resize layout.
- [ ] Add more safe, documented data providers with caching, rate limits, stale-data indicators and per-widget permissions.
- [ ] Run frontend build, Python unit tests and Windows installer workflow; test live provider behaviour on a physical Windows machine.


- [x] Persist explicit positive/negative track feedback locally and incorporate it into recommendation ranking.


## December 2026 — Priority development sequence

### Priority 1: Autonomous intelligence completion
- [x] Multi-step plans validated against a strict registered-tool and argument schema.
- [x] Memory-aware planning with deterministic local fallback and configured-provider planning.
- [x] Persist plans, ordered steps, results, errors and task activity history in SQLite.
- [x] Run tasks off the UI thread; keep progress visible while navigating between workspaces.
- [x] Pause between steps, cancel pending work and resume paused plans.
- [x] Detect interrupted runs after service restart; require explicit review before retrying an in-flight step.
- [x] Voice/chat commands to create, list, run, resume, pause, cancel and undo the latest task.
- [x] Safe undo for unchanged local to-dos, notes and reminders created by a completed task.
- [ ] Independent background worker that continues when the desktop app/service is closed.
- [ ] General undo/rollback for Windows actions, edited documents and every registered tool.
- [ ] Safe file creation with previews, explicit destination selection and overwrite protection.
- [ ] Integrate music tools into multi-step workflows.
- [ ] Physical Windows testing for long-running jobs, restart recovery and low-memory machines.

**Recovery boundary:** Arcana never blindly replays a step that was in progress when the service stopped. It marks that step for review; the user must explicitly approve a retry. Active work currently continues while the Arcana service remains running, not as a detached Windows service.

### Priority 2: Expressive standalone companion
- [x] Separate full-body character rendered through the MIT-licensed Kugutu 2D animation runtime.
- [x] 20 expression states, including curious, confused, concerned, proud, excited, playful, focused, sleepy, empathetic, relieved, amused, determined, skeptical, grateful and calm.
- [x] Gesture library with greeting, nodding, cheering, shrugging, bouncing and acknowledgement.
- [x] Automatic response-mood selection plus manual expression and gesture controls.
- [x] Native Windows System.Speech viseme events drive timed mouth shapes during spoken replies.
- [x] Customisable hair, eyes, outfit, glasses, accessories, accent glow and character scale.
- [x] Separate frameless, always-on-top, resizable and draggable desktop companion window.
- [ ] Remember the floating window's last desktop position between launches.
- [ ] Validate viseme quality across British and Russian voices and visually test on Windows hardware.
- [ ] Add more character packs and a richer visual character editor.

### Priority 3: Official service integrations
- [x] First-party catalogue API and Integrations workspace for all 19 selected services.
- [x] Shared HTTP client with timeouts, safe provider errors, and bounded requests.
- [x] Google OAuth scope expansion and service adapters for Gmail, Calendar, Drive, Docs, Sheets, Tasks and YouTube.
- [x] Microsoft personal-account device-code OAuth and Graph adapters for Outlook, OneDrive and Microsoft To Do.
- [x] MusicBrainz and ListenBrainz public API adapters; retain existing Last.fm account/scrobbling support.
- [x] Retain existing Gemini and Groq model-provider integrations.
- [x] Wikipedia and GitHub public/authenticated API actions.
- [x] Notion and Discord token validation plus supported API actions.
- [x] Windows DPAPI-backed local credential vault for Notion, Discord, GitHub and ListenBrainz tokens.
- [x] Provider connection status and account connect/disconnect controls in the Integrations workspace.
- [x] Register safe read-only official integration actions with Arcana's AI task planner.
- [x] Add unit tests for public API adapters, credential vault behaviour and planner routing.
- [ ] Configure and verify Arcana's Google Desktop OAuth client, consent screen and required API enablement; verify all requested scopes on a real Windows account.
- [ ] Configure and verify the Microsoft public-client application ID and device-code sign-in on a real personal account.
- [ ] Add confirmation-aware planner execution for external writes (send email/message, create Notion pages, GitHub issues and provider tasks).
- [ ] Complete end-to-end tests for all 19 services with real provider accounts and verify free-tier quotas/permissions.
- [ ] Improve provider-specific settings and account diagnostics; test credential recovery and revocation on Windows.
- [ ] No external ZIP-plugin installation or arbitrary third-party plugin execution; this is out of scope.

### Priority 4: Windows integration
- [ ] Reliable background scheduling bundled with the desktop installation.
- [ ] Expand notification support within Windows platform restrictions.
- [ ] Improve hardware API fallback and device compatibility.
- [ ] Validate Windows integration and installer behaviour on physical devices.

### Priority 5: Knowledge, research and media
- [ ] Rich DOCX, XLSX and PPTX extraction with layout and table preservation.
- [ ] Stronger JavaScript-rendered page extraction and multi-source research.
- [ ] Cross-document comparison and contradiction detection improvements.
- [ ] Music recommendation evaluation and low-memory performance tuning.
- [ ] Embed live widgets into the main dashboard with complete resize/layout controls.


## PR #14 — Autonomous background execution (in progress)
- [x] Persistent queued state in the existing SQLite task store.
- [x] Atomic cross-process task claiming so the foreground service and logon worker cannot both claim the same queued task.
- [x] Single-concurrency CPU-friendly worker with bounded polling and graceful stop.
- [x] Foreground service drains queued tasks while Arcana is open.
- [x] Optional logon worker initialises the Arcana service and drains the same queue after the main window closes.
- [x] Queue API and Tasks workspace integration with live status polling.
- [x] Startup recovery only marks running tasks interrupted when their last update is older than 15 minutes; uncertain steps still require explicit user review.
- [x] More descriptive step activity events without copying document contents or secrets into the event journal.
- [ ] Run Python tests and Windows CI; validate two-process queue claiming, logon worker startup and shutdown on physical Windows hardware.
- [ ] Add per-task execution lease heartbeat for tools that legitimately run longer than the stale-recovery window.
- [ ] Add a user-facing worker health/status and install/uninstall controls in Settings.
- [ ] Extend journal entries with structured action summaries and reversible-operation metadata.
