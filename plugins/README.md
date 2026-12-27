# Arcana plugin developer kit

Arcana's external plugin format is deliberately declarative. A package may contain a
single `manifest.json` (plus icons and documentation); it cannot ship Python, JavaScript,
PowerShell, executable binaries, hooks, or arbitrary scripts.

## Manifest

Required fields:

- `id`: reverse-DNS identifier, 3–100 characters.
- `name`: display name, 1–80 characters.
- `version`: semantic version.
- `description`: up to 500 characters.
- `publisher`: publisher label.
- `capabilities`: list from `tasks.read`, `tasks.write`, `notes.read`,
  `notes.write`, `calendar.read`, `calendar.write`, `reminders.write`,
  `web.search`.
- `permissions`: exact subset of capabilities requested by the plugin.

Installed manifests are stored disabled until the user grants the requested
capabilities. Arcana never executes code from an uploaded package. A future executable
plugin runtime must use a separate low-privilege process and Windows sandboxing; it is
not safe to run third-party code inside the Arcana service process.

## Authentication

Provider credentials must be obtained through the provider's documented OAuth flow.
Never put client secrets or access tokens in a manifest, plugin package, source code,
or AI prompt. The built-in Google Calendar connector stores its OAuth token separately
in Arcana's per-user data directory.
