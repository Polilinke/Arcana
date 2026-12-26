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
- [x] Plugin registry with local capabilities and external connector slots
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
