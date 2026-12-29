# Arcana roadmap

**Last reconciled:** 28 December 2026  
**Repository:** `Polilinke/Arcana` · **Source of truth:** this file

This roadmap is the single current status list. Older phase-by-phase checklists and duplicated historical status sections have been consolidated here. A checked item means the implementation is present in the merged `main` branch; it does not automatically mean every provider, device, installer or real-world environment has been verified.

## Status rules

- [x] **Implemented on main** — merged implementation is present.
- [~] **In progress** — active work exists on an open pull request or is being actively developed.
- [ ] **Planned** — approved work not yet implemented on main.
- [!] **Needs external or hardware verification** — implementation exists, but credentials, physical Windows testing, optional dependencies or provider access are still required.
- **Deferred / out of scope** — intentionally not part of the current product plan.

Do not mark a feature complete solely because its UI exists. Use the verification notes to distinguish implementation from end-to-end validation.

## Current development snapshot

| Area | Current state | Source |
|---|---|---|
| Autonomous task execution durability | [x] SQLite queue and background worker merged; Windows logon-worker validation remains | [PR #14](https://github.com/Polilinke/Arcana/pull/14) |
| Browser foundations | [x] First milestone merged; Windows validation remains | [PR #13](https://github.com/Polilinke/Arcana/pull/13) |
| Browser session and tab management | [~] Session restore, pinned tabs, duplicate tabs and tab search in progress | [PR #15](https://github.com/Polilinke/Arcana/pull/15) |\n| Memory, companion, modules and polish | [~] Project workspaces, module launcher and companion controls in progress | [PR #16](https://github.com/Polilinke/Arcana/pull/16) |
| Official service integrations | [x] 19-service foundation merged; real-account checks and planner write actions remain | [PR #12](https://github.com/Polilinke/Arcana/pull/12) |
| Live web research | [~] Automatic current-question search and multi-source Research workspace in progress | [research branch](https://github.com/Polilinke/Arcana/tree/feature/live-web-research) |
| Live web research | [~] Automatic current-question search and multi-source Research workspace in progress | [research branch](https://github.com/Polilinke/Arcana/tree/feature/live-web-research) |
| Standalone companion | [x] Core companion merged; persistence and hardware/voice validation remain | [PR #8](https://github.com/Polilinke/Arcana/pull/8) |
| Autonomous planning baseline | [x] Planning, registered tools and task controls merged; durability work continues | [PR #7](https://github.com/Polilinke/Arcana/pull/7) |

**Branch discipline:** only merged work is counted as implemented on `main`. PR #14 is merged; PR #15 and PR #16 remain unmerged and must stay marked in progress until merged and validated.

---

## 1. Autonomous intelligence and execution

### Implemented on main
- [x] Bounded natural-language task interpreter.
- [x] Deterministic local planning and optional configured-provider planning with validated JSON.
- [x] Strict registered-tool catalogue, argument validation and bounded execution; no arbitrary shell or code execution.
- [x] Memory-aware planning using ranked, bounded local memory and conversation context, respecting cloud/privacy settings.
- [x] Persist task plans, ordered steps, results, status, errors and activity history in SQLite.
- [x] Execute registered read-only Windows, memory and knowledge-library tools step by step.
- [x] One-time confirmation for supported sensitive actions such as opening files or launching applications.
- [x] Pause, resume, cancel and review task controls.
- [x] Confirmation tokens bound to the task that created them.
- [x] Task workspace with progress visible across workspaces.
- [x] Voice/chat commands to create, list, run, resume, pause, cancel and undo the latest supported task.
- [x] Safe undo for supported unchanged local to-dos, notes and reminders created by a completed task.
- [x] Interrupted in-flight steps are surfaced for review rather than blindly replayed.
- [x] Registered knowledge-library search, document reading and summarisation tools.
- [x] Local extractive summaries and optional provider-assisted summaries, with cloud document processing off by default.
- [x] Persistent queued state in the existing SQLite task store.
- [x] Atomic task claiming across independent database connections.
- [x] Single-concurrency background worker with bounded polling and graceful shutdown.
- [x] Foreground service drains queued tasks while Arcana is open.
- [x] Optional Windows logon worker can initialise the Arcana service and drain the same queue after the main window closes.
- [x] Queue API and Tasks workspace integration with live status polling.
- [x] Startup recovery marks running tasks interrupted only when their last update is older than 15 minutes; uncertain steps still require explicit user review.
- [x] Descriptive step activity events without copying document contents or secrets into the event journal.

### Background worker verification still required
- [!] Validate the optional logon worker's installation, startup, shutdown and restart recovery on physical Windows hardware.
- [!] The optional logon worker still requires a working Python environment, dependencies and user-level Task Scheduler registration; it is not a self-contained installed service or sidecar.
- [!] Verify long-running tool calls cannot be mistaken for stale tasks; per-step heartbeat support remains planned.

### Planned
- [ ] Installer-managed background worker lifecycle, with clear install/uninstall and health controls.
- [ ] Per-step execution heartbeat and robust stale-worker detection.
- [ ] Persistent scheduled and event-triggered tasks with missed-run handling.
- [ ] Task dependency graphs, conditional branches and dynamic replanning after recoverable failures.
- [ ] Explicit retry policy, backoff and bounded execution limits.
- [ ] Searchable execution journal showing intent, tool, inputs, outputs, timestamps, status and side effects.
- [ ] Cancellation propagation into active tools and browser operations.
- [ ] Per-step undo/rollback wherever a reliable inverse operation exists.
- [ ] Safe file creation with destination selection, preview, overwrite protection and undo where possible.
- [ ] Integrate music, browser, productivity and official-service actions into the shared validated tool registry.
- [ ] Voice-driven clarification, approvals, task progress queries and follow-ups.
- [ ] Resource-aware concurrency, queueing and CPU/RAM limits.
- [ ] Task policies for offline-only, selective-cloud and cloud-allowed operation.

### Verification still required
- [!] Test long-running jobs, process shutdown, restart recovery and low-memory behaviour on physical Windows hardware.
- [!] Confirm that shutdown does not close shared resources while an active worker tool call is still using them.

---

## 2. Arcana Browser

### Implemented on main — first milestone
- [x] Standalone browser window using the installed WebView2 runtime.
- [x] Dedicated browser shell with address/search field and navigation controls.
- [x] HTTP/HTTPS navigation validation in the native layer.
- [x] Open the browser from Arcana's main workspace.
- [x] Multiple independent tabs with create, close, activate, navigate, back, forward and reload.
- [x] Bookmarks and locally stored browsing history.
- [x] Private tabs using an isolated/incognito WebView2 profile.
- [x] Native download handling and download list with file reveal.
- [x] Clear-history and clear-site-data controls.
- [x] Website permissions denied by default.
- [x] Private-tab visits excluded from persistent history.

### In progress — PR #15
- [~] Restore the last non-private tab session when the browser window is reopened or Arcana restarts.
- [~] Persist normal-tab session state, including title, URL, pinned state and active tab.
- [~] Exclude private tabs and their URLs from saved session data, including navigation callbacks that arrive before a tab is registered.
- [~] Pin and unpin tabs, with pinned tabs sorted before unpinned tabs.
- [~] Duplicate an existing tab, preserving its URL and private-mode choice.
- [~] Search open tabs by title or URL.

### Planned browser foundations
- [ ] Split view for two independent pages.
- [ ] Reader mode for supported article pages.
- [ ] Find-in-page.
- [ ] Custom search-engine configuration.
- [ ] Configurable home/new-tab page.
- [ ] Browser keyboard shortcuts and shortcut customisation.
- [ ] Per-tab loading, error, audio and security indicators.
- [ ] Improved navigation, redirect and popup handling.
- [ ] Clear separation between browser-shell UI and website content.

### Planned downloads
- [ ] Download progress, speed, remaining time and clear status.
- [ ] Pause, resume and cancel where WebView2 exposes reliable support.
- [ ] Retry failed downloads where supported.
- [ ] Download destination preferences.
- [ ] Duplicate filename handling and safe file validation.
- [ ] Download history filters and search.
- [ ] Separate clearing manager metadata from deleting downloaded files.

### Planned privacy and security
- [ ] Per-site permission controls and remembered allow/deny decisions.
- [ ] Site information and certificate/security details where exposed by WebView2.
- [ ] Tracker protection using a maintained, updateable blocklist and allow-list controls.
- [ ] Third-party cookie controls where supported by the installed runtime.
- [ ] Clear selected data types and time ranges.
- [ ] Safe external-protocol handling with confirmation.
- [ ] Safe download warnings and executable-file caution.
- [ ] Browser data export/import and backup.
- [ ] Document limitations for extensions, password storage and sync; do not claim unsupported Chromium features.

### Planned browser intelligence
- [ ] Ask-this-page assistant grounded in the currently visible page.
- [ ] Page summaries with source URL and relevant section references.
- [ ] Explain selected text and answer questions about it.
- [ ] Multi-tab research across explicitly selected tabs.
- [ ] Source comparison, claim extraction and contradiction flags.
- [ ] Research collections with saved pages, notes and citations.
- [ ] Research reports with source links and evidence excerpts.
- [ ] Natural-language page and tab discovery.
- [ ] Form-filling assistance that previews changes and requires user approval before submission.
- [ ] Confirmation-gated website actions using a restricted browser action registry.
- [ ] Browser AI privacy controls that explain what page content is sent to a configured cloud provider; local processing where feasible and no silent upload.
- [ ] Robust handling for JavaScript-heavy pages, inaccessible content and paywalls without bypassing access controls.

### Verification and limitations
- [!] Validate navigation, redirects, downloads, resizing, profile persistence and site-data clearing on physical Windows hardware.
- [!] Download progress percentages are not currently available through the implemented event flow; do not imply progress/speed/pause support until verified.
- [!] Private browsing does not hide network activity from websites or network operators. Private downloads still save to disk, and bookmarks remain persistent.
- [!] Website permissions currently default to deny; per-site exceptions are not yet implemented.
- [!] Clearing the browser profile must be verified against WebView2 profile locks on Windows.
- [!] Validate session restoration, tab pinning, duplicate tabs and tab search on physical Windows hardware.
- [!] Private tabs are intentionally excluded from session restoration; verify that no private-tab URL is written to the persistent browser store.

**Browser milestone 1 is merged.** The next browser work is usability/security improvements and, later, page-grounded AI. AI page understanding and autonomous website actions are not part of the completed first milestone.

---

## 3. Official first-party integrations

Arcana maintains its own curated integrations. The product direction is **not** a general third-party ZIP-plugin ecosystem.

### Implemented on main
- [x] First-party integration catalogue and Integrations workspace for 19 selected services.
- [x] Shared HTTP client with timeouts, bounded requests and safe provider errors.
- [x] Google OAuth scope expansion and service adapters for Gmail, Calendar, Drive, Docs, Sheets, Tasks and YouTube.
- [x] Microsoft personal-account device-code OAuth and Graph adapters for Outlook, OneDrive and Microsoft To Do.
- [x] MusicBrainz and ListenBrainz public API adapters; existing Last.fm support retained.
- [x] Existing Gemini and Groq model-provider integrations retained.
- [x] Wikipedia and GitHub public/authenticated API actions.
- [x] Notion and Discord token validation plus supported API actions.
- [x] Windows DPAPI-backed local credential storage for supported tokens.
- [x] Provider connection status and account connect/disconnect controls.
- [x] Safe read-only official integration actions registered with the AI task planner.
- [x] Unit tests for public API adapters, credential vault behaviour and planner routing.

### Supported service catalogue
1. Gmail
2. Google Calendar
3. Google Drive
4. Google Docs
5. Google Sheets
6. Google Tasks
7. YouTube
8. Outlook
9. OneDrive
10. Microsoft To Do
11. Last.fm
12. MusicBrainz
13. ListenBrainz
14. Gemini
15. Groq
16. Wikipedia
17. GitHub
18. Notion
19. Discord

### Planned
- [ ] Complete real-account OAuth/API setup and diagnostics for supported providers.
- [ ] Add confirmation-aware planner write actions for supported services.
- [ ] Gmail: draft, send and organise actions with explicit approval before sending.
- [ ] Calendar: create, edit, cancel and sync events with conflict handling.
- [ ] Drive/OneDrive: search and manage supported files with permission checks.
- [ ] Docs/Sheets: create and edit supported documents with previews.
- [ ] Tasks/To Do: create, update and complete tasks.
- [ ] GitHub: repository search, issue and pull-request workflows with confirmation for writes.
- [ ] Notion: search and create/update supported pages with confirmation.
- [ ] Discord: restricted bot actions and channel permissions.
- [ ] MusicBrainz/Last.fm/ListenBrainz: richer listening history and recommendation context.
- [ ] Provider rate-limit handling, quota visibility, retries and stale-data indicators.
- [ ] Credential revocation, reconnect flows and encrypted local-storage diagnostics.
- [ ] End-to-end tests using real accounts where available.

### Verification still required
- [!] Configure and verify Arcana's Google Desktop OAuth client, consent screen, API enablement and requested scopes on a real account.
- [!] Configure and verify the Microsoft public-client application ID and device-code sign-in on a real personal account.
- [!] Complete end-to-end tests for all 19 services and verify free-tier quotas/permissions.
- [!] Test credential recovery and revocation on Windows.

---

## 4. Windows integration and Universal Command Centre

### Implemented on main
- [x] Read-only CPU, memory, battery, storage and uptime telemetry.
- [x] Discover and launch Start Menu applications with one-time confirmation.
- [x] Bounded filename-only search across common user folders.
- [x] List visible windows and confirm focus/minimise/maximise/restore actions.
- [x] Clipboard text read/write behind explicit session-only permission.
- [x] System volume read/set and mute/unmute through the Windows audio endpoint.
- [x] Built-in display brightness read/set where WMI exposes support.
- [x] Wi-Fi connection and Bluetooth adapter status with Windows Settings hand-off.
- [x] Battery health report and active power-plan information.
- [x] Windows notification settings hand-off.
- [x] Filename search for files and folders, with confirmed open action.
- [x] Dedicated System workspace.
- [x] Allow-listed operations, expiring confirmation tokens and integration tests.
- [x] Direct Wi-Fi and Bluetooth radio control through optional Windows Radio bindings, with confirmation where the API is available.
- [x] System status and supported controls accessible through chat's bounded intent routing.

### Planned
- [ ] Global configurable hotkey to summon Arcana.
- [ ] Universal command palette for natural-language commands and quick actions.
- [ ] Search installed apps, files, folders, settings and Arcana workspaces from one place.
- [ ] File operations with previews, explicit paths and confirmation for destructive changes.
- [ ] On-screen text helper using supported accessibility/UI automation APIs.
- [ ] Media controls and system audio-device selection where supported.
- [ ] Startup-app and process inspection; never silently terminate user processes.
- [ ] Device and resource monitoring with configurable alerts.
- [ ] Windows notification delivery, snooze and dismissal for Arcana-owned notifications.
- [ ] Improve hardware API fallback and device compatibility.
- [ ] Reliable background scheduling bundled with the desktop installation.

### Platform boundaries and verification
- [!] Validate Windows APIs and installer behaviour on physical Windows hardware.
- [!] Full notification-centre reading/dismissal for other applications is not exposed to ordinary desktop apps through a supported general API.
- [!] Direct Wi-Fi/Bluetooth radio controls depend on optional bindings and Windows permissions; Settings hand-off remains the fallback.
- [!] On-screen text extraction must respect application permissions and Windows accessibility boundaries.

---

## 5. Memory, knowledge and research

### Implemented on main
- [x] Local memory metadata and automatic category inference.
- [x] Similar-memory detection and explicit merge action.
- [x] Cross-conversation message retrieval.
- [x] Conversation summary storage and generation endpoint.
- [x] Local document ingestion, chunking and passage retrieval.
- [x] Hybrid lexical and optional local embedding-based semantic retrieval for saved memories and document passages.
- [x] Grounded multi-document question answering with numbered source citations; lexical fallback when embeddings are unavailable.
- [x] Optional scanned-image/PDF OCR import.
- [x] Explicit local-folder registration and periodic knowledge-library refresh while Arcana is running.
- [x] PDF, DOCX, TXT, Markdown, CSV and LOG extraction.
- [x] Source page, line and table references preserved where extraction provides them.
- [x] Local study-session tracking and 30-day learning/activity insights.
- [x] Optional provider-assisted summaries with cloud document processing off by default and separately controlled.

### In progress — live web research
- [~] Keyless DuckDuckGo public-web search adapter with bounded result and page extraction.
- [~] Automatically detect clearly time-sensitive questions and explicit web-search requests in normal chat.
- [~] Ground Gemini/Groq answers in untrusted source evidence and require numbered inline citations.
- [~] Extend the Modules → Research workspace with multi-source search, page extraction and AI-generated cited synthesis.
- [~] Source links, search timestamps and explicit no-results/search-failure fallback.
- [!] Validate DuckDuckGo access, source extraction and citation quality across real Windows networks; search engines may block automated requests or return incomplete results.

### Planned
- [ ] Unified memory search, edit, tagging, grouping and deletion controls.
- [ ] Memory provenance: show why a memory exists and which source supports it.
- [ ] Project workspaces linking conversations, files, notes, tasks, browser research and integrations.
- [ ] Project-specific context boundaries and user-controlled sharing between projects.
- [ ] Knowledge graph connecting projects, documents, topics and user-approved entities.
- [ ] Stronger hybrid lexical/embedding retrieval and reranking.
- [ ] Cross-document summaries, comparisons and contradiction detection improvements.
- [ ] Rich DOCX, XLSX and PPTX extraction with table and layout preservation.
- [ ] OCR/layout improvements for scanned documents and image-based pages.
- [ ] Incremental indexing, version detection and reliable deletion of derived data.
- [ ] Automatic project briefs and handover summaries.
- [ ] Context-aware recommendations with explainable reasons and user correction controls.
- [ ] Voice-driven research and follow-up tasks over the local library.
- [ ] Stronger JavaScript-rendered page extraction, publication-date extraction and multi-source contradiction detection.

### Optional dependency and performance notes
- [!] Semantic embeddings require the optional SentenceTransformers model to be installed/cached; the lightweight build can use lexical fallback. Do not download large models silently.
- [!] OCR requires Tesseract and optional dependencies in the relevant environment/build.
- [!] Validate large documents, OCR quality, low-memory systems and provider-assisted summaries on physical Windows hardware.

---

## 6. Companion and voice experience

### Implemented on main
- [x] Opt-in local wake-word listener using Vosk.
- [x] Two-pass wake-word verification and continuous phrase capture with voice-activity/silence detection.
- [x] Multi-turn voice session that pauses after 30 seconds of silence.
- [x] Voice interruption commands such as stop, cancel and stop speaking.
- [x] Explicit start/stop control and local-only recognition.
- [x] Separate full-body animated companion using the MIT-licensed Kugutu 2D animation runtime.
- [x] 20 expression states and a gesture library.
- [x] Automatic heuristic response-mood selection plus manual expression/gesture controls.
- [x] Native Windows System.Speech viseme events drive timed mouth shapes during spoken replies.
- [x] Customisable hair, eyes, outfit, glasses, accessories, accent glow and character scale.
- [x] Separate frameless, always-on-top, resizable and draggable desktop companion window.
- [x] HUD listening, thinking, speaking and standby activity states.

### In progress — PR #16 companion completion
- [~] Replace rapid repeated companion HTTP polling with one local event stream; publish only state changes and retain a slow fallback for environments without EventSource.
- [~] Synchronise speaking, thinking and listening state between the main workspace and the independent floating window.
- [~] Expand the character pack to 32 expression states, improve automatic response-mood mapping and expose all 15 bundled Kugutu gestures.
- [~] Add four authored character presets, validated appearance persistence, beard options, and separate outfit, hair and eye colour controls.
- [~] Add pointer-driven gaze tracking, subtle idle breathing, speaking/thinking motion and reduced-motion support.
- [~] Persist floating companion window size and position between launches.
- [~] Apply current gesture and viseme state when a character player finishes mounting, so opening the floating window mid-speech does not miss the active state.

### Planned
- [ ] Restore the companion to a visible monitor when the saved monitor layout is no longer available.
- [ ] Add more original character packs and a visual character editor.
- [ ] Add docking and snap-to-edge behaviour.
- [ ] Add per-companion voice selection, speed and volume presets.
- [ ] Add optional live transcript and richer interruption feedback.
- [ ] Improve microphone echo suppression and wake-word accuracy across accents and noisy environments.

### Verification and limitations
- [!] Arcana uses Windows-installed speech voices through System.Speech.Synthesis; it does not bundle separate British or Russian voice packs. Availability depends on voices exposed by the API on that Windows installation.
- [!] Validate viseme quality across installed voices and physically test the companion on Windows hardware.
- [!] Wake-word accuracy and microphone echo behaviour need testing in noisy rooms and across accents.
- [!] Automatic mood selection is heuristic, not a trained emotion classifier.

---

## 7. Productivity, music and dynamic widgets

### Implemented on main
- [x] Separate local productivity database and modular capability registry.
- [x] Local calendar event storage and management.
- [x] To-do manager with priority, due date, completion and deletion.
- [x] Notes manager with search and editing.
- [x] Persistent reminders with due-state detection and dismissal.
- [x] Declarative reusable routines with a strict action allow-list.
- [x] Manual routine execution and run history.
- [x] Daily, weekly and monthly routine schedules.
- [x] App-running, headphone-output, network-connected, low-battery and idle-time triggers for supported task-creation routines.
- [x] One-time scheduled execution for task-creation routines while Arcana is running.
- [x] Productivity database tools exposed to the task engine.
- [x] Customisable dashboard widgets (visibility, title and ordering), including drag-and-drop ordering.
- [x] Live system telemetry and user-configured weather widget.
- [x] Safe arithmetic calculator using a restricted AST, not eval.
- [x] Provider-backed translation, DuckDuckGo web search and AI result summaries.
- [x] Voice/text music commands for play, search, pause and next.
- [x] Local recently-played history for YouTube and Audius.
- [x] Basic listening-history-based artist discovery and similar-track search.
- [x] CPU-first hybrid music recommendations using listening history, saved tracks, recency, content affinity, novelty filtering and artist diversification.
- [x] Explainable recommendation reasons and cross-provider candidate discovery with graceful fallback.
- [x] Persist explicit positive/negative track feedback locally and incorporate it into recommendation ranking.
- [x] Optional cached SentenceTransformers semantic reranking.
- [x] Live data sources for current weather, air quality, five-day forecast and exchange rates.
- [x] Configurable live widget studio with persistent definitions, independent refresh intervals, size options, coordinates, currency and time-zone settings.
- [x] Audius spectrum visualisation when cross-origin audio analysis is allowed; expanded Media Session controls.

### Planned
- [ ] Google Calendar bidirectional sync and conflict handling improvements.
- [ ] Native Windows scheduled notifications, including while Arcana is closed.
- [ ] Recurring schedules and scheduled execution for UI-action routines.
- [ ] Event-driven conditional automation with safe device, app, network and time triggers.
- [ ] Native notification delivery improvements and reminder snooze actions.
- [ ] Full drag-and-drop layout editing and richer data widgets.
- [ ] Embed selected live widgets into the main Productivity dashboard.
- [ ] Full positive/negative recommendation feedback evaluation and opt-in quality report.
- [ ] True cross-provider audio visualisation where technically and legally supported.
- [ ] Voice-controlled productivity workflows.
- [ ] More documented data providers with caching, rate limits, stale-data indicators and per-widget permissions.

### Verification and limitations
- [!] Google Calendar sync requires user-supplied OAuth client configuration and real-account verification.
- [!] Background scheduling currently depends on Arcana running or the separately installed optional worker; a bundled standalone scheduler is planned.
- [!] YouTube iframe audio is cross-origin and cannot be analysed by Web Audio in the current design.
- [!] Audius visualisation is conditional on browser/runtime cross-origin audio-analysis support.
- [!] Validate recommendation quality, model memory use and inference latency on low-memory Intel CPU hardware.

---

## 8. Themes, dashboard and interaction design

### Implemented on main
- [x] Three theme presets: JARVIS navy HUD, Minimal neutral greys and Retro terminal amber monospace with scanlines.
- [x] Per-element colour controls for screen, panels, cards, borders, text, secondary text, accent, highlight, HUD lines and status colours.
- [x] Theme settings saved and validated using known tokens and hex colours.
- [x] Responsive Productivity workspace with restrained motion and reduced-motion support.
- [x] Dashboard widget visibility, title, ordering and drag-and-drop ordering.

### Planned
- [ ] Theme import/export as a single file.
- [ ] Per-preset font selection and separate message-bubble colour tokens.
- [ ] Full drag-and-drop dashboard layout with resizing and responsive persistence.
- [ ] Embed selected live widgets into the main dashboard.
- [ ] Widget permissions, refresh limits, caching and stale-data indicators.
- [ ] Consistent visual language across all workspaces without sacrificing readability.
- [ ] Smooth, restrained transitions and reduced-motion support across the app.
- [ ] Accessibility, keyboard navigation and high-contrast support.
- [ ] Unified settings for accounts, API keys, privacy, permissions, data export and diagnostics.
- [ ] Chat streaming replies, message actions (copy, regenerate, edit) and improved code-block presentation.
- [ ] Voice live transcript and per-profile speed/volume settings.

---

## 9. Reliability, privacy, security and delivery

### Implemented on main
- [x] Allow-listed operations and bounded tool arguments for supported Windows/task actions.
- [x] Expiring confirmation tokens for supported sensitive actions.
- [x] Local credential protection using Windows DPAPI for supported integration tokens.
- [x] Local-first memory and knowledge workflows with explicit cloud-processing controls.
- [x] Browser private tabs, deny-by-default site permissions and local browser data controls.
- [x] Reduced-motion support in supported workspaces.
- [x] Bounded HTTP requests and timeouts in the shared integrations client.

### Planned
- [ ] Central permission broker and auditable approval records for all tools.
- [ ] Threat model and security review for browser content, integrations, local files and background tasks.
- [ ] Crash recovery, safe database migrations and backups.
- [ ] Local diagnostic report with user-controlled export.
- [ ] Automated frontend, Python, Rust and Windows build/test gates.
- [ ] Physical Windows test matrix for WebView2, speech, audio, permissions and device APIs.
- [ ] Memory and CPU budgets for idle, voice, companion, browser and task execution.
- [ ] Lazy-load optional models and dependencies; never download large models silently.
- [ ] Graceful operation on low-memory Intel CPU-only systems.
- [ ] Network timeouts, bounded responses, caching and provider rate-limit handling across every data source.
- [ ] Data export, deletion and account-disconnect verification.
- [ ] Installer, updater, signing and rollback/recovery validation.
- [ ] One-click Windows installer and signed auto-updater release flow.
- [ ] Local crash/error reports that remain on the computer unless the user chooses to export them.

---

## 10. Deferred and explicitly out of scope

- **External ZIP/WASM plugin runtime and arbitrary third-party plugin installation:** out of scope by product decision. Arcana will maintain a curated set of first-party integrations instead.
- **Unrestricted shell, PowerShell or arbitrary-code execution by the AI planner:** out of scope. Actions must use registered tools with validation, permissions and appropriate confirmation.
- **Silent external writes:** out of scope. Sending messages, modifying cloud documents, creating external records or submitting website forms must use previews and explicit user approval.
- **Bypassing paywalls, authentication, browser-origin restrictions or provider quotas:** out of scope.
- **Claiming private browsing makes a user anonymous:** out of scope; private mode only limits local browser persistence as documented.
- **Bundling large optional AI models without consent:** out of scope. Models and heavyweight dependencies remain opt-in and lazy-loaded.

---

## Delivery sequence

1. **Validate PR #14 on Windows:** the SQLite queue and worker are merged; verify the optional logon worker, long-running tasks and shutdown behaviour on a real machine.
2. **Deliver PR #15:** add safe session restoration and practical tab management; then validate WebView2 behaviour on Windows.
3. **Complete autonomous execution:** add heartbeat/recovery, execution journal, approval surfaces, cancellation and reliable per-step undo.
4. **Build Browser AI and Research:** use the shared registered-tool, permission and source-citation architecture; require approval for website writes.
5. **Deliver Universal Command Centre:** global hotkey, command palette, unified app/file/settings search and safe Windows actions.
6. **Complete first-party integrations:** verify real OAuth accounts, implement confirmation-aware write actions and test provider quotas/permissions.
7. **Advance memory and project workspaces:** provenance, project boundaries, richer extraction and cross-document research.
8. **Finish companion and voice polish:** position persistence, expression transitions, voice validation, live transcript and echo handling.
9. **Deliver productivity modules:** Notes, Planner, Files, Research and Monitor experiences built on shared services rather than heavyweight duplicated apps.
10. **Finish product quality:** dashboard/theme polish, accessibility, security review, performance budgets, installer, updater and recovery validation.

## Coordinated product milestone — PR #16 (#18–#21)

### #18 Memory — project workspaces and advanced knowledge
- [~] Local project workspaces with descriptions, project-only instructions and colour identity.
- [~] Link conversations, documents, notes, tasks, browser research and URLs without copying source content.
- [~] Explicit project context preview; no automatic cross-project memory sharing.
- [~] Project-aware task planning with explicit project selection and project-only context; chat is not yet project-scoped.
- [ ] Memory provenance, tags, grouping, edit/delete controls and project knowledge graph.
- [ ] Advanced retrieval reranking, cross-document comparison and contradiction detection.

### #19 Companion — animation, voice and customisation
- [~] Preserve the existing 20-expression and viseme-driven character system.
- [~] Add expression-intensity control and reduce companion polling overhead.
- [ ] Smooth expression/gesture transitions, contextual state coverage and improved idle/eye animation.
- [ ] Persist floating-window position, size and display choice.
- [ ] Voice profiles with per-profile voice, speed and volume; installed-voice diagnostics.
- [ ] More character packs and a visual character editor.

### #20 Modules — Notes, Planner, Files, Research and Monitor
- [~] Unified module launcher for Notes, Planner, Files, Research and Monitor, reusing existing service-backed workspaces.
- [ ] Dedicated Notes and Files workflows with project linking and shared search.
- [ ] Research collections, saved sources, citations and project-aware reports.
- [ ] Monitor health, task queue, provider status and resource usage in one view.
- [ ] Shared module navigation, cross-module search and contextual actions.

### #21 Polish — performance, security, reliability and UI
- [~] Reduce high-frequency companion polling while retaining live viseme updates.
- [~] Project APIs use bounded inputs, parameterised SQL, isolated references and explicit deletion semantics.
- [ ] Central permission broker and auditable approval records.
- [ ] Database migration/backup/restore tests and crash-recovery validation.
- [ ] Idle/active CPU and RAM budgets, lazy-loading and bounded background polling.
- [ ] Consistent keyboard navigation, accessibility, reduced-motion and error/loading states.
- [ ] Automated frontend, Python, Rust and Windows build/test gates plus physical Windows validation.

## Definition of done

A feature is not complete merely because its UI exists or its code has been committed to an unmerged branch. It is complete when:

1. The implementation is merged into `main`.
2. Inputs and outputs are validated, with clear failure handling.
3. Permissions and confirmation boundaries are enforced.
4. Automated tests cover the behaviour where practical.
5. Platform-dependent features have been tested on the relevant physical Windows environment.
6. Documentation accurately describes limitations and optional dependencies.

When a feature is implemented but awaiting credentials, hardware or provider validation, keep it under **Verification still required** rather than marking it as fully verified.
