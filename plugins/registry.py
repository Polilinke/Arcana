"""Safe declarative plugin package validation and capability grants.

This module stores manifests only. Uploaded packages are never extracted or executed.
"""
from __future__ import annotations
import io,json,re,zipfile
from typing import Any

_ID=re.compile(r"^[a-zA-Z0-9][a-zA-Z0-9.-]{2,99}$")
_VERSION=re.compile(r"^\d+\.\d+\.\d+(?:[-+][0-9A-Za-z.-]+)?$")
_ALLOWED={"tasks.read","tasks.write","notes.read","notes.write","calendar.read","calendar.write","reminders.write","web.search"}

def validate_package(data:bytes)->dict[str,Any]:
    if not data or len(data)>2_000_000: raise ValueError("Plugin package must be between 1 byte and 2 MB.")
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            files=archive.infolist()
            if len(files)>12 or sum(item.file_size for item in files)>4_000_000: raise ValueError("Plugin package contains too many or oversized files.")
            names=[item.filename for item in files]
            if len(names)!=len(set(names)): raise ValueError("Plugin package contains duplicate file paths.")
            for item in files:
                name=item.filename.replace("\\","/")
                if name.startswith("/") or ".." in name.split("/"): raise ValueError("Plugin package contains an unsafe path.")
                if item.is_dir(): continue
                if name!="manifest.json" and not name.startswith(("assets/","docs/")): raise ValueError("Executable code and unknown files are not allowed in declarative plugins.")
                if name.casefold().endswith((".py",".pyc",".js",".mjs",".cjs",".ps1",".bat",".cmd",".exe",".dll",".so",".node")):
                    raise ValueError("Plugin packages cannot contain executable code.")
            if "manifest.json" not in names: raise ValueError("Plugin package needs a manifest.json file.")
            manifest=json.loads(archive.read("manifest.json").decode("utf-8"))
    except (zipfile.BadZipFile,UnicodeDecodeError,json.JSONDecodeError) as exc:
        raise ValueError("Plugin package is not a valid ZIP with a UTF-8 JSON manifest.") from exc
    if not isinstance(manifest,dict): raise ValueError("Plugin manifest must be a JSON object.")
    required={"id","name","version","description","publisher","capabilities","permissions"}
    if not required.issubset(manifest): raise ValueError("Plugin manifest is missing required fields.")
    ident=str(manifest["id"])
    if not _ID.fullmatch(ident) or not _VERSION.fullmatch(str(manifest["version"])): raise ValueError("Plugin ID or semantic version is invalid.")
    if not str(manifest["name"]).strip() or len(str(manifest["name"]))>80: raise ValueError("Plugin name must contain 1–80 characters.")
    if len(str(manifest["description"]))>500 or len(str(manifest["publisher"]))>100: raise ValueError("Plugin description or publisher is too long.")
    capabilities=manifest["capabilities"]; permissions=manifest["permissions"]
    if not isinstance(capabilities,list) or not isinstance(permissions,list) or len(capabilities)>8 or len(permissions)>8:
        raise ValueError("Capabilities and permissions must be bounded lists.")
    if any(not isinstance(item,str) or item not in _ALLOWED for item in capabilities+permissions) or not set(permissions).issubset(set(capabilities)):
        raise ValueError("Plugin requests an unknown or undeclared capability.")
    return {key:manifest[key] for key in required}

def install(store:Any,data:bytes)->dict[str,Any]:
    manifest=validate_package(data)
    encoded=json.dumps(manifest,ensure_ascii=False)
    store.write("""INSERT INTO external_plugins(id,name,version,description,publisher,manifest,enabled,granted_permissions,created_at)
        VALUES(?,?,?,?,?,?,0,'[]',CURRENT_TIMESTAMP)
        ON CONFLICT(id) DO UPDATE SET name=excluded.name,version=excluded.version,description=excluded.description,
        publisher=excluded.publisher,manifest=excluded.manifest,enabled=0,granted_permissions='[]'""",
        (manifest["id"],manifest["name"],manifest["version"],manifest["description"],manifest["publisher"],encoded))
    return {"id":manifest["id"],"name":manifest["name"],"enabled":False,"requested_permissions":manifest["permissions"]}

def list_plugins(store:Any):
    import json
    return [{**row,"manifest":json.loads(row["manifest"]),"granted_permissions":json.loads(row["granted_permissions"])}
            for row in store.rows("SELECT * FROM external_plugins ORDER BY name")]

def grant(store:Any,ident:str,enabled:bool,permissions:list[str]):
    row=store.one("SELECT manifest FROM external_plugins WHERE id=?",(ident,))
    if not row: raise KeyError("Plugin not found.")
    manifest=json.loads(row["manifest"])
    if not set(permissions).issubset(set(manifest["permissions"])):
        raise ValueError("A permission cannot be granted unless the plugin explicitly requested it.")
    if enabled and set(manifest["permissions"])!=set(permissions):
        raise ValueError("Grant or deny each requested permission explicitly before enabling this plugin.")
    store.write("UPDATE external_plugins SET enabled=?,granted_permissions=? WHERE id=?",
                (int(enabled),json.dumps(sorted(set(permissions))),ident))
    return {"id":ident,"enabled":enabled,"granted_permissions":sorted(set(permissions))}

def remove(store:Any,ident:str)->bool:
    before=store.one("SELECT id FROM external_plugins WHERE id=?",(ident,))
    if not before:return False
    store.write("DELETE FROM external_plugins WHERE id=?",(ident,))
    return True
