"""Microsoft Graph integration for personal Microsoft accounts using device-code OAuth."""
from __future__ import annotations
import json, os
from pathlib import Path
from typing import Any
import httpx
from integrations.secure_store import protect, unprotect

SCOPES=["User.Read","Mail.Read","Mail.Send","Calendars.ReadWrite","Files.Read","Tasks.ReadWrite"]
GRAPH="https://graph.microsoft.com/v1.0"

class MicrosoftGraph:
    def __init__(self,data_dir:Path):
        self.data_dir=Path(data_dir); self.cache_file=self.data_dir/"microsoft-token-cache.bin"
        self.flow:dict|None=None

    def _app(self,cache=None):
        client_id=os.getenv("MICROSOFT_CLIENT_ID","").strip()
        if not client_id: raise RuntimeError("Set MICROSOFT_CLIENT_ID for Arcana's Microsoft integration.")
        try: import msal
        except ImportError as exc: raise RuntimeError("Microsoft integration dependency is missing.") from exc
        return msal.PublicClientApplication(client_id,authority="https://login.microsoftonline.com/consumers",token_cache=cache)

    def _cache(self):
        import msal
        cache=msal.SerializableTokenCache()
        if self.cache_file.exists():
            try: cache.deserialize(unprotect(self.cache_file.read_bytes()).decode("utf-8"))
            except Exception: raise RuntimeError("Saved Microsoft credentials could not be unlocked. Reconnect Microsoft.")
        return cache

    def status(self)->dict[str,Any]:
        configured=bool(os.getenv("MICROSOFT_CLIENT_ID","").strip())
        connected=False
        needs_reconnect=False
        if self.cache_file.exists() and configured:
            try: connected=bool(self._app(self._cache()).get_accounts())
            except Exception: needs_reconnect=True
        return {"configured":configured,"connected":connected,"needs_reconnect":needs_reconnect,
                "method":"Microsoft device-code OAuth"}

    def begin_connect(self)->dict[str,str]:
        app=self._app(self._cache())
        flow=app.initiate_device_flow(scopes=SCOPES)
        if "user_code" not in flow: raise RuntimeError("Microsoft could not start sign-in. Check the client ID and app registration.")
        self.flow=flow
        return {"user_code":flow["user_code"],"verification_uri":flow.get("verification_uri","https://microsoft.com/devicelogin"),
                "message":flow.get("message","Open the verification page and enter the displayed code.")}

    def complete_connect(self)->dict[str,Any]:
        if not self.flow: raise RuntimeError("Start Microsoft sign-in first.")
        cache=self._cache(); app=self._app(cache)
        result=app.acquire_token_by_device_flow(self.flow)
        self.flow=None
        if "access_token" not in result:
            detail=result.get("error_description","Microsoft sign-in was not completed.")
            raise RuntimeError(detail[:500])
        self.data_dir.mkdir(parents=True,exist_ok=True)
        self.cache_file.write_bytes(protect(cache.serialize().encode("utf-8")))
        return {"connected":True,"account":(result.get("id_token_claims") or {}).get("preferred_username")}

    def _token(self)->str:
        cache=self._cache(); app=self._app(cache)
        accounts=app.get_accounts()
        if not accounts: raise RuntimeError("Connect a Microsoft account first.")
        result=app.acquire_token_silent(SCOPES,account=accounts[0])
        if not result or "access_token" not in result: raise RuntimeError("Microsoft sign-in expired. Reconnect your account.")
        if cache.has_state_changed:
            self.cache_file.write_bytes(protect(cache.serialize().encode("utf-8")))
        return result["access_token"]

    def request(self,path:str,params:dict|None=None)->dict:
        if not path.startswith("/") or ".." in path: raise ValueError("Invalid Microsoft Graph path.")
        try:
            response=httpx.get(GRAPH+path,params=params,headers={"Authorization":"Bearer "+self._token()},
                               timeout=20.0,follow_redirects=False)
            response.raise_for_status()
            return response.json() if response.content else {}
        except httpx.HTTPStatusError as exc:
            status=exc.response.status_code
            messages={401:"Microsoft sign-in expired. Reconnect your account.",403:"Microsoft account permission is missing.",429:"Microsoft Graph rate limit reached. Try again later."}
            raise RuntimeError(messages.get(status,f"Microsoft Graph returned HTTP {status}.")) from exc
        except httpx.HTTPError as exc: raise RuntimeError("Microsoft Graph is temporarily unavailable.") from exc

    def disconnect(self)->dict:
        self.cache_file.unlink(missing_ok=True); self.flow=None
        return {"connected":False}

    def mail(self,limit:int=20)->dict:
        return self.request("/me/messages",{"$top":max(1,min(limit,50)),"$select":"id,subject,from,receivedDateTime,isRead,bodyPreview","$orderby":"receivedDateTime desc"})
    def drive(self,limit:int=30)->dict:
        return self.request("/me/drive/root/children",{"$top":max(1,min(limit,100)),"$select":"id,name,size,lastModifiedDateTime,webUrl,file,folder"})
    def todo_lists(self)->dict:
        return self.request("/me/todo/lists")
    def todo_tasks(self,list_id:str)->dict:
        if not list_id or len(list_id)>200 or "/" in list_id: raise ValueError("Invalid Microsoft To Do list ID.")
        return self.request("/me/todo/lists/"+list_id+"/tasks",{"$top":100})

    def todo_create(self,list_id:str,title:str)->dict:
        if not list_id or len(list_id)>200 or "/" in list_id or not title.strip() or len(title)>500:
            raise ValueError("A valid Microsoft To Do list and task title are required.")
        return self._request_post("/me/todo/lists/"+list_id+"/tasks",{"title":title.strip()})

    def _request_post(self,path:str,payload:dict)->dict:
        if not path.startswith("/") or ".." in path: raise ValueError("Invalid Microsoft Graph path.")
        try:
            response=httpx.post(GRAPH+path,json=payload,headers={"Authorization":"Bearer "+self._token()},
                                timeout=20.0,follow_redirects=False)
            response.raise_for_status()
            return response.json() if response.content else {}
        except httpx.HTTPStatusError as exc:
            status=exc.response.status_code
            messages={401:"Microsoft sign-in expired. Reconnect your account.",403:"Microsoft account permission is missing.",429:"Microsoft Graph rate limit reached. Try again later."}
            raise RuntimeError(messages.get(status,f"Microsoft Graph returned HTTP {status}.")) from exc
        except httpx.HTTPError as exc: raise RuntimeError("Microsoft Graph is temporarily unavailable.") from exc

    def mail_send(self,to:str,subject:str,body:str)->dict:
        if not to.strip() or len(to)>320 or not subject.strip() or len(subject)>500 or len(body)>50000:
            raise ValueError("Recipient, subject and a valid message body are required.")
        return self._request_post("/me/sendMail",{"message":{"subject":subject.strip(),"body":{"contentType":"Text","content":body},
            "toRecipients":[{"emailAddress":{"address":to.strip()}}]},"saveToSentItems":True})

