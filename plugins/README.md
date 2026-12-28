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

Plugins may declare an `authentication` object in `manifest.json`:

```json
{
  "authentication": {
    "type": "api_key",
    "provider": "Example Data",
    "help_url": "https://developer.example.com/keys",
    "key_name": "API key"
  }
}
```

Use `{"type":"none"}` when no credentials are required. The `help_url` must be HTTPS.
Never put client secrets or access tokens in a manifest, plugin package, source code,
or AI prompt. Arcana asks the user for an API key in Productivity → Plugins and stores
it encrypted with Windows DPAPI for the current Windows user. The API never returns
the saved secret; it only reports whether one is configured. Reinstalling a plugin
clears its previous credential.

OAuth manifests are not yet supported by the external plugin manager. The built-in
Google Calendar connector continues to use its own documented OAuth flow.

**Runtime boundary:** this credential setup stores keys securely, but external packages
remain declarative manifests/assets and are not executable. The future sandboxed plugin
host must retrieve credentials through a narrowly scoped host API; it must never expose
raw secrets to plugin UI, manifests, or AI prompts.
