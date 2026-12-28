"""Safe plugin package validation, installation and capability grants."""
from __future__ import annotations
import io, json, re, zipfile
from pathlib import Path
from typing import Any

_ID = re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9.-]{2,99}$")
_VERSION = re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
_ALLOWED = {"tasks.read","tasks.write","notes.read","notes.write","calendar.read","calendar.write","reminders.write","web.search"}


def validate_package(data: bytes) -> tuple[dict[str, Any], bytes | None]:
    if not data or len(data) > 2_000_000:
        raise ValueError("Plugin package must be between 1 byte and 2 MB.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            files = archive.infolist()
            if len(files) > 12 or sum(item.file_size for item in files) > 4_000_000:
                raise ValueError("Plugin package contains too many or oversized files.")
            names = [item.filename for item in files]
            if len(names) != len(set(names)):
                raise ValueError("Plugin package contains duplicate file paths.")
            for item in files:
                name = item.filename.replace("\\", "/")
                if name.startswith("/") or ".." in name.split("/"):
                    raise ValueError("Plugin package contains an unsafe path.")
                # Symlinks and special files are not accepted.
                mode = (item.external_attr >> 16) & 0xFFFF
                if mode and (mode & 0o170000) not in (0, 0o100000, 0o040000):
                    raise ValueError("Plugin package contains a special or linked file.")
                if item.is_dir():
                    continue
                if name not in {"manifest.json", "plugin.wasm"} and not name.startswith(("assets/", "docs/")):
                    raise ValueError("Plugin packages may contain only a manifest, a WASM module, assets and documentation.")
                if name.casefold().endswith((".py",".pyc",".js",".mjs",".cjs",".ps1",".bat",".cmd",".exe",".dll",".so",".node")):
                    raise ValueError("Plugin packages cannot contain native or script executables.")
            if "manifest.json" not in names:
                raise ValueError("Plugin package needs a manifest.json file.")
            manifest = json.loads(archive.read("manifest.json").decode("utf-8"))
            wasm = archive.read("plugin.wasm") if "plugin.wasm" in names else None
    except (zipfile.BadZipFile, UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError("Plugin package is not a valid ZIP with a UTF-8 JSON manifest.") from exc

    if not isinstance(manifest, dict):
        raise ValueError("Plugin manifest must be a JSON object.")
    required = {"id","name","version","description","publisher","capabilities","permissions"}
    if not required.issubset(manifest):
        raise ValueError("Plugin manifest is missing required fields.")
    ident = str(manifest["id"])
    version = str(manifest["version"])
    if not _ID.fullmatch(ident) or not _VERSION.fullmatch(version):
        raise ValueError("Plugin ID or semantic version is invalid.")
    if not isinstance(manifest["name"], str) or not manifest["name"].strip() or len(manifest["name"]) > 80:
        raise ValueError("Plugin name must contain 1–80 characters.")
    if not isinstance(manifest["description"], str) or len(manifest["description"]) > 500:
        raise ValueError("Plugin description is too long.")
    if not isinstance(manifest["publisher"], str) or len(manifest["publisher"]) > 100:
        raise ValueError("Plugin publisher is too long.")
    runtime = manifest.get("runtime", "declarative")
    if runtime not in {"declarative", "wasi"}:
        raise ValueError("Plugin runtime must be declarative or wasi.")
    if (runtime == "wasi") != (wasm is not None):
        raise ValueError("WASI plugins must include exactly one root-level plugin.wasm module.")
    if wasm is not None and (not wasm or len(wasm) > 1_000_000 or not wasm.startswith(b"\x00asm")):
        raise ValueError("Plugin WASM module is invalid or exceeds 1 MB.")
    capabilities = manifest["capabilities"]
    permissions = manifest["permissions"]
    if not isinstance(capabilities, list) or not isinstance(permissions, list) or len(capabilities) > 8 or len(permissions) > 8:
        raise ValueError("Capabilities and permissions must be bounded lists.")
    if any(not isinstance(item, str) or item not in _ALLOWED for item in capabilities + permissions) or not set(permissions).issubset(set(capabilities)):
        raise ValueError("Plugin requests an unknown or undeclared capability.")
    clean = {key: manifest[key] for key in required}
    clean["runtime"] = runtime
    return clean, wasm


def install(store: Any, data: bytes) -> dict[str, Any]:
    from productivity.store import DATA_DIR
    manifest, wasm = validate_package(data)
    if wasm is not None:
        folder = DATA_DIR / "plugins" / manifest["id"] / manifest["version"]
        folder.mkdir(parents=True, exist_ok=True)
        target = folder / "plugin.wasm"
        temporary = folder / ".plugin.wasm.tmp"
        temporary.write_bytes(wasm)
        temporary.replace(target)
    encoded = json.dumps(manifest, ensure_ascii=False)
    store.write("""INSERT INTO external_plugins(id,name,version,description,publisher,manifest,enabled,granted_permissions,created_at)
        VALUES(?,?,?,?,?,?,0,'[]',CURRENT_TIMESTAMP)
        ON CONFLICT(id) DO UPDATE SET name=excluded.name,version=excluded.version,description=excluded.description,
        publisher=excluded.publisher,manifest=excluded.manifest,enabled=0,granted_permissions='[]'""",
        (manifest["id"],manifest["name"],manifest["version"],manifest["description"],manifest["publisher"],encoded))
    return {"id":manifest["id"],"name":manifest["name"],"enabled":False,
            "runtime":manifest["runtime"],"requested_permissions":manifest["permissions"]}


def list_plugins(store: Any):
    return [{**row,"manifest":json.loads(row["manifest"]),"granted_permissions":json.loads(row["granted_permissions"])}
            for row in store.rows("SELECT * FROM external_plugins ORDER BY name")]


def grant(store: Any, ident: str, enabled: bool, permissions: list[str]):
    row = store.one("SELECT manifest FROM external_plugins WHERE id=?", (ident,))
    if not row:
        raise KeyError("Plugin not found.")
    manifest = json.loads(row["manifest"])
    if not isinstance(permissions, list) or any(not isinstance(item, str) for item in permissions):
        raise ValueError("Permissions must be a list of capability names.")
    if not set(permissions).issubset(set(manifest["permissions"])):
        raise ValueError("A permission cannot be granted unless the plugin explicitly requested it.")
    if enabled and set(manifest["permissions"]) != set(permissions):
        raise ValueError("Grant or deny each requested permission explicitly before enabling this plugin.")
    store.write("UPDATE external_plugins SET enabled=?,granted_permissions=? WHERE id=?",
                (int(enabled),json.dumps(sorted(set(permissions))),ident))
    return {"id":ident,"enabled":enabled,"granted_permissions":sorted(set(permissions))}


def remove(store: Any, ident: str) -> bool:
    row = store.one("SELECT id,version FROM external_plugins WHERE id=?", (ident,))
    if not row:
        return False
    store.write("DELETE FROM external_plugins WHERE id=?", (ident,))
    from productivity.store import DATA_DIR
    import shutil
    folder = DATA_DIR / "plugins" / ident
    if folder.exists() and folder.is_dir() and not folder.is_symlink():
        shutil.rmtree(folder, ignore_errors=True)
    return True
