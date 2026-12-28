# Arcana plugin developer kit

Arcana supports declarative packages and an experimental WebAssembly plugin runtime.

## Package format

A ZIP package contains:
- `manifest.json` (required)
- `plugin.wasm` (required only when `runtime` is `wasi`)
- Optional `assets/` and `docs/` files

Python, JavaScript, PowerShell, native executables, DLLs, symlinks, path traversal and unknown files are rejected. The archive is validated before the one permitted WASM module is written to Arcana's per-user plugin directory.

## Manifest

Required fields:
- `id`: stable reverse-DNS-style identifier, 3–100 characters.
- `name`: display name, 1–80 characters.
- `version`: semantic version.
- `description`: up to 500 characters.
- `publisher`: publisher label.
- `capabilities`: declared capabilities.
- `permissions`: exact subset of capabilities requested.
- `runtime`: optional `declarative` (default) or `wasi`.

Supported capabilities currently include `tasks.read`, `tasks.write`, `notes.read`, `notes.write`, `calendar.read`, `calendar.write`, `reminders.write`, and `web.search`. The current execution broker implements task list/create, note search/create and calendar list. Other capability names remain unavailable to executable plugins until their adapters are implemented.

## WebAssembly execution boundary

WASI plugins use the optional Wasmtime runtime. Modules are limited to 1 MB, 5 million fuel units, 64 MB linear memory, 64 KB input/output and eight requested actions per invocation. Only WASI Preview 1 imports are accepted. Arcana does not preopen directories, expose environment variables, or provide network imports. Plugins receive one JSON object on stdin and return one JSON object on stdout. Their returned actions are validated and executed by Arcana's fixed capability broker; plugin code never receives a database handle or arbitrary host function.

Install the optional runtime with `python -m pip install -r plugins/requirements-runtime.txt`. Without it, declarative plugins continue to work and WASI plugins cannot be invoked.

## Permissions and lifecycle

New installs are disabled and have no grants. A plugin can be enabled only after every requested permission has been explicitly granted. Each invocation is recorded in a local audit table. Disabling or removing a plugin revokes its grants; removal also deletes its installed module.

## Authentication

Never put client secrets or access tokens in a manifest, plugin package, source code, or AI prompt. Arcana has a DPAPI-backed per-plugin credential storage primitive, but a generic third-party OAuth authorization and token-refresh flow is not yet implemented. Until that flow exists, plugins must not request provider credentials or pretend an account is connected.
