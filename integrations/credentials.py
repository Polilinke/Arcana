"""Encrypted local credentials for first-party integrations."""
from __future__ import annotations
import json
from pathlib import Path
from integrations.secure_store import protect, unprotect

_ALLOWED={"notion","discord","github","listenbrainz"}
class CredentialVault:
    def __init__(self,data_dir:Path):
        self.path=Path(data_dir)/"official-integration-credentials.bin"
    def _read(self)->dict:
        if not self.path.exists(): return {}
        try:
            value=json.loads(unprotect(self.path.read_bytes()).decode("utf-8"))
            return value if isinstance(value,dict) else {}
        except Exception as exc: raise RuntimeError("Arcana could not unlock saved integration credentials.") from exc
    def _write(self,data:dict)->None:
        self.path.parent.mkdir(parents=True,exist_ok=True)
        self.path.write_bytes(protect(json.dumps(data,separators=(",",":")).encode("utf-8")))
    def has(self,service:str)->bool:
        return bool(self._read().get(service))
    def get(self,service:str)->str|None:
        if service not in _ALLOWED: raise ValueError("Unsupported credential service.")
        value=self._read().get(service)
        return str(value) if value else None
    def set(self,service:str,token:str)->None:
        if service not in _ALLOWED: raise ValueError("Unsupported credential service.")
        token=token.strip()
        if not token or len(token)>4096: raise ValueError("Credential is empty or too long.")
        data=self._read();data[service]=token;self._write(data)
    def remove(self,service:str)->None:
        if service not in _ALLOWED: raise ValueError("Unsupported credential service.")
        data=self._read();data.pop(service,None);self._write(data)
