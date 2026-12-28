"""Optional Google Calendar OAuth and bidirectional event synchronisation.

Requires a user-supplied Google OAuth Desktop client JSON file. Tokens are stored
under Arcana's per-user data directory and are never sent to Arcana's AI provider.
"""
from __future__ import annotations

import json
import os
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

import requests
from google_auth_oauthlib.flow import InstalledAppFlow
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request

SCOPES=[
    "https://www.googleapis.com/auth/gmail.readonly",
    "https://www.googleapis.com/auth/gmail.send",
    "https://www.googleapis.com/auth/calendar.events",
    "https://www.googleapis.com/auth/drive.readonly",
    "https://www.googleapis.com/auth/documents",
    "https://www.googleapis.com/auth/spreadsheets",
    "https://www.googleapis.com/auth/tasks",
    "https://www.googleapis.com/auth/youtube.readonly",
]

class GoogleCalendarError(RuntimeError):
    pass

class GoogleCalendar:
    def __init__(self,data_dir:Path,store:Any):
        self.data_dir=data_dir
        self.store=store
        self.client_file=Path(os.getenv("GOOGLE_OAUTH_CLIENT_FILE",str(data_dir/"google-oauth-client.json"))).expanduser()
        self.token_file=data_dir/"google-calendar-token.json"

    def status(self)->dict[str,Any]:
        connected=False
        needs_reconnect=False
        if self.token_file.is_file():
            try:
                saved=json.loads(self.token_file.read_text(encoding="utf-8"))
                granted=set(saved.get("scopes") or [])
                needs_reconnect=not set(SCOPES).issubset(granted)
                connected=not needs_reconnect
            except (OSError,ValueError,TypeError):
                needs_reconnect=True
        configured=self.client_file.is_file()
        message=("Add a Google OAuth Desktop client JSON file to connect." if not configured else
                 "Reconnect Google to approve the expanded service permissions." if needs_reconnect else
                 "OAuth client is ready.")
        return {"configured":configured,"connected":connected,"needs_reconnect":needs_reconnect,
                "client_file":str(self.client_file),"message":message}

    def connect(self)->dict[str,Any]:
        if not self.client_file.is_file():
            raise GoogleCalendarError("Google OAuth Desktop client file is missing. Add google-oauth-client.json to Arcana's data folder.")
        flow=InstalledAppFlow.from_client_secrets_file(str(self.client_file),SCOPES)
        credentials=flow.run_local_server(host="127.0.0.1",port=0,open_browser=True,access_type="offline",prompt="consent")
        self.data_dir.mkdir(parents=True,exist_ok=True)
        self.token_file.write_text(credentials.to_json(),encoding="utf-8")
        self.store.write("UPDATE plugins SET enabled=1 WHERE id='calendar.google'")
        return {"connected":True}

    def _credentials(self):
        if not self.token_file.is_file():
            raise GoogleCalendarError("Google Calendar is not connected.")
        try:
            credentials=Credentials.from_authorized_user_file(str(self.token_file),SCOPES)
            granted=set(credentials.scopes or [])
            missing=set(SCOPES)-granted
            if missing:
                raise GoogleCalendarError("Google permissions have changed. Reconnect your Google account to approve the expanded integration scopes.")
            if credentials.expired and credentials.refresh_token:
                credentials.refresh(Request())
                self.token_file.write_text(credentials.to_json(),encoding="utf-8")
            if not credentials.valid:
                raise GoogleCalendarError("Google credentials expired. Reconnect the account.")
            return credentials
        except GoogleCalendarError:
            raise
        except Exception as exc:
            raise GoogleCalendarError("Google credentials could not be refreshed. Reconnect the account.") from exc

    def _request(self,method:str,url:str,**kwargs):
        credentials=self._credentials()
        headers=dict(kwargs.pop("headers",{}))
        headers["Authorization"]="Bearer "+credentials.token
        response=requests.request(method,url,headers=headers,timeout=20,**kwargs)
        if response.status_code>=400:
            raise GoogleCalendarError("Google Calendar API returned an error ("+str(response.status_code)+").")
        return response.json() if response.content else {}

    def sync(self)->dict[str,Any]:
        now=datetime.now(timezone.utc).isoformat().replace("+00:00","Z")
        remote=self._request("GET","https://www.googleapis.com/calendar/v3/calendars/primary/events",
            params={"timeMin":now,"maxResults":250,"singleEvents":"true","orderBy":"startTime"})
        imported=updated=uploaded=0
        for event in remote.get("items",[]):
            if event.get("status")=="cancelled": continue
            start=event.get("start",{}).get("dateTime") or event.get("start",{}).get("date")
            end=event.get("end",{}).get("dateTime") or event.get("end",{}).get("date")
            if not start: continue
            google_id=event.get("id","")
            existing=self.store.one("SELECT id FROM events WHERE google_event_id=?",(google_id,))
            values=(event.get("summary","Google Calendar event")[:180],event.get("description","")[:4000],
                    start,end,int("date" in event.get("start",{})),google_id)
            if existing:
                self.store.write("UPDATE events SET title=?,details=?,start_at=?,end_at=?,all_day=?,source='google' WHERE google_event_id=?",values)
                updated+=1
            else:
                from productivity.store import new_id,now_iso
                self.store.write("INSERT INTO events(id,title,details,start_at,end_at,all_day,source,created_at,recurrence,google_event_id) VALUES(?,?,?,?,?,?, 'google',?,'none',?)",
                    (new_id(),values[0],values[1],values[2],values[3],values[4],now_iso(),google_id))
                imported+=1
        local=self.store.rows("SELECT * FROM events WHERE source='local' ORDER BY start_at LIMIT 100")
        for event in local:
            start_value=event["start_at"]
            try: start_dt=datetime.fromisoformat(start_value.replace("Z","+00:00"))
            except ValueError: start_dt=datetime.now(timezone.utc)
            end_value=event["end_at"]
            if event["all_day"]:
                end_date=end_value[:10] if end_value else (start_dt.date()+timedelta(days=1)).isoformat()
                payload={"summary":event["title"],"description":event["details"],
                         "start":{"date":start_value[:10]},"end":{"date":end_date}}
            else:
                if not end_value: end_value=(start_dt+timedelta(hours=1)).isoformat()
                payload={"summary":event["title"],"description":event["details"],
                         "start":{"dateTime":start_value},"end":{"dateTime":end_value}}
            recurrence=event.get("recurrence","none")
            if recurrence!="none":
                payload["recurrence"]=["RRULE:FREQ="+{"daily":"DAILY","weekly":"WEEKLY","monthly":"MONTHLY"}[recurrence]]
            if event.get("google_event_id"):
                remote=self._request("PATCH","https://www.googleapis.com/calendar/v3/calendars/primary/events/"+event["google_event_id"],json=payload)
            else:
                remote=self._request("POST","https://www.googleapis.com/calendar/v3/calendars/primary/events",json=payload)
            if remote.get("id"):
                self.store.write("UPDATE events SET google_event_id=? WHERE id=?",(remote["id"],event["id"]))
                uploaded+=1
        return {"imported":imported,"updated":updated,"uploaded":uploaded,"remote_count":len(remote.get("items",[]))}



    def calendar_events(self, limit: int = 30) -> dict[str, Any]:
        now=datetime.now(timezone.utc).isoformat().replace("+00:00","Z")
        return self._request("GET","https://www.googleapis.com/calendar/v3/calendars/primary/events",
            params={"timeMin":now,"maxResults":max(1,min(limit,100)),"singleEvents":"true","orderBy":"startTime"})

    def gmail_search(self, query: str = "in:inbox", limit: int = 20) -> dict[str, Any]:
        return self._request("GET", "https://gmail.googleapis.com/gmail/v1/users/me/messages",
                             params={"q": query[:500], "maxResults": max(1, min(limit, 50))})

    def gmail_message(self, message_id: str) -> dict[str, Any]:
        if not message_id or len(message_id) > 200: raise GoogleCalendarError("Invalid Gmail message ID.")
        return self._request("GET", "https://gmail.googleapis.com/gmail/v1/users/me/messages/" + message_id,
                             params={"format": "metadata", "metadataHeaders": ["Subject", "From", "Date"]})

    def drive_search(self, query: str = "", limit: int = 30) -> dict[str, Any]:
        filters = ["trashed = false"]
        if query.strip():
            escaped = query.replace("\\", "\\\\").replace("'", "\\'")
            filters.append("name contains '" + escaped[:120] + "'")
        return self._request("GET", "https://www.googleapis.com/drive/v3/files",
            params={"q": " and ".join(filters), "pageSize": max(1, min(limit, 100)),
                    "orderBy": "modifiedTime desc", "fields": "files(id,name,mimeType,modifiedTime,webViewLink)"})

    def docs_get(self, document_id: str) -> dict[str, Any]:
        if not document_id or len(document_id) > 200: raise GoogleCalendarError("Invalid Google Docs document ID.")
        return self._request("GET", "https://docs.googleapis.com/v1/documents/" + document_id)

    def docs_create(self, title: str, content: str = "") -> dict[str, Any]:
        if not title.strip() or len(title)>200 or len(content)>100000:
            raise GoogleCalendarError("Document title or content is invalid.")
        document=self._request("POST","https://docs.googleapis.com/v1/documents",json={"title":title.strip()})
        document_id=document.get("documentId")
        if document_id and content:
            self._request("POST","https://docs.googleapis.com/v1/documents/"+document_id+":batchUpdate",
                          json={"requests":[{"insertText":{"location":{"index":1},"text":content}}]})
        return {"documentId":document_id,"title":document.get("title"),"url":"https://docs.google.com/document/d/"+str(document_id)+"/edit" if document_id else None}

    def sheets_update(self, spreadsheet_id: str, range_name: str, values: list[list[Any]]) -> dict[str, Any]:
        if not spreadsheet_id or len(spreadsheet_id)>200 or not range_name or len(range_name)>100:
            raise GoogleCalendarError("Spreadsheet ID or range is invalid.")
        if len(values)>100 or any(len(row)>50 for row in values):
            raise GoogleCalendarError("Spreadsheet updates are limited to 100 rows and 50 columns per request.")
        return self._request("PUT","https://sheets.googleapis.com/v4/spreadsheets/"+spreadsheet_id+
            "/values/"+__import__("urllib.parse",fromlist=["quote"]).quote(range_name,safe="!:"),
            params={"valueInputOption":"USER_ENTERED"},json={"values":values})

    def sheets_get(self, spreadsheet_id: str, range_name: str = "A1:Z50") -> dict[str, Any]:
        if not spreadsheet_id or len(spreadsheet_id) > 200: raise GoogleCalendarError("Invalid Google Sheets ID.")
        return self._request("GET", "https://sheets.googleapis.com/v4/spreadsheets/" + spreadsheet_id +
                             "/values/" + __import__("urllib.parse", fromlist=["quote"]).quote(range_name, safe="!:"))

    def tasks_list(self, limit: int = 50) -> dict[str, Any]:
        lists = self._request("GET", "https://tasks.googleapis.com/tasks/v1/users/@me/lists",
                              params={"maxResults": 100})
        result = []
        for task_list in lists.get("items", [])[:10]:
            tasks = self._request("GET", "https://tasks.googleapis.com/tasks/v1/lists/" + task_list["id"] + "/tasks",
                                  params={"maxResults": max(1, min(limit, 100)), "showCompleted": True})
            result.append({"list": task_list, "tasks": tasks.get("items", [])})
        return {"items": result}

    def tasks_create(self, title: str, notes: str = "", due: str | None = None) -> dict[str, Any]:
        if not title.strip() or len(title)>500: raise GoogleCalendarError("Task title is required.")
        lists=self._request("GET","https://tasks.googleapis.com/tasks/v1/users/@me/lists",params={"maxResults":1})
        task_lists=lists.get("items",[])
        if not task_lists: raise GoogleCalendarError("Create a Google Tasks list before adding tasks.")
        payload={"title":title.strip(),"notes":notes[:8000]}
        if due: payload["due"]=due
        return self._request("POST","https://tasks.googleapis.com/tasks/v1/lists/"+task_lists[0]["id"]+"/tasks",json=payload)

    def gmail_send(self, to: str, subject: str, body: str) -> dict[str, Any]:
        import base64
        from email.message import EmailMessage
        if not to.strip() or len(to)>320 or not subject.strip() or len(subject)>500 or len(body)>50000:
            raise GoogleCalendarError("Recipient, subject and a valid message body are required.")
        message=EmailMessage()
        message["To"]=to.strip();message["Subject"]=subject.strip()
        message.set_content(body)
        raw=base64.urlsafe_b64encode(message.as_bytes()).decode("ascii").rstrip("=")
        return self._request("POST","https://gmail.googleapis.com/gmail/v1/users/me/messages/send",json={"raw":raw})

    def youtube_search(self, query: str, limit: int = 10) -> dict[str, Any]:
        if not query.strip(): raise GoogleCalendarError("Enter a YouTube search query.")
        return self._request("GET", "https://www.googleapis.com/youtube/v3/search",
                             params={"part": "snippet", "q": query[:200], "type": "video",
                                     "maxResults": max(1, min(limit, 25))})

    def disconnect(self):
        try:
            if self.token_file.exists(): self.token_file.unlink()
        finally:
            self.store.write("UPDATE plugins SET enabled=0 WHERE id='calendar.google'")
        return {"connected":False}
