"""Local-first productivity database and modular capability registry for Arcana."""
from __future__ import annotations
import json, os, sqlite3, threading, uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DATA_DIR = Path(os.environ.get("ARCANA_DATA_DIR", Path(__file__).resolve().parents[1] / "data")).expanduser()
DB_PATH = DATA_DIR / "productivity.db"

BUILTIN_PLUGINS = [
    {"id":"calendar.local","name":"Local Calendar","category":"calendar","description":"Private events stored on this device.","enabled":True,"provider":"local"},
    {"id":"calendar.ics","name":"ICS Calendar Import","category":"calendar","description":"Import user-selected .ics calendar files into the local calendar.","enabled":True,"provider":"local"},
    {"id":"tasks.markdown","name":"Markdown Task Lists","category":"productivity","description":"Read checklist tasks from Markdown files imported into Arcana's local imports folder.","enabled":True,"provider":"local"},
    {"id":"tasks.local","name":"Tasks & To-dos","category":"productivity","description":"Prioritised tasks, due dates and completion tracking.","enabled":True,"provider":"local"},
    {"id":"notes.local","name":"Notes","category":"productivity","description":"Quick notes with tags and search.","enabled":True,"provider":"local"},
    {"id":"documents.local","name":"Documents","category":"productivity","description":"Create and edit Markdown, text and CSV documents in your Arcana Documents folder.","enabled":True,"provider":"local"},
    {"id":"reminders.local","name":"Reminders","category":"automation","description":"Scheduled reminders while Arcana is running.","enabled":True,"provider":"local"},
    {"id":"routines.local","name":"Routines","category":"automation","description":"Reusable, permission-aware sequences of supported actions.","enabled":True,"provider":"local"},
    {"id":"music.arcana","name":"Arcana Music","category":"entertainment","description":"Connect routines to the existing music workspace.","enabled":True,"provider":"internal"},
    {"id":"web.search","name":"Web Search","category":"research","description":"DuckDuckGo search with optional AI summaries.","enabled":True,"provider":"external"},
    {"id":"translation.ai","name":"AI Translation","category":"productivity","description":"Translate text using your configured AI provider.","enabled":True,"provider":"ai"},
    {"id":"calendar.google","name":"Google Calendar","category":"calendar","description":"Connect an authorised Google Calendar account to sync events.","enabled":False,"provider":"connector"},
]

class ProductivityStore:
    def __init__(self, path: Path = DB_PATH):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.RLock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.db.row_factory = sqlite3.Row
        self.db.execute("PRAGMA journal_mode=WAL")
        self.db.execute("PRAGMA foreign_keys=ON")
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS plugins(id TEXT PRIMARY KEY,name TEXT NOT NULL,category TEXT NOT NULL,description TEXT NOT NULL,enabled INTEGER NOT NULL,provider TEXT NOT NULL,config TEXT NOT NULL DEFAULT '{}');
        CREATE TABLE IF NOT EXISTS external_plugins(id TEXT PRIMARY KEY,name TEXT NOT NULL,version TEXT NOT NULL,description TEXT NOT NULL,publisher TEXT NOT NULL,manifest TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 0,granted_permissions TEXT NOT NULL DEFAULT '[]',created_at TEXT NOT NULL);\n        CREATE TABLE IF NOT EXISTS external_plugin_credentials(plugin_id TEXT PRIMARY KEY REFERENCES external_plugins(id) ON DELETE CASCADE,secret_blob BLOB NOT NULL,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS todos(id TEXT PRIMARY KEY,title TEXT NOT NULL,details TEXT NOT NULL DEFAULT '',priority TEXT NOT NULL DEFAULT 'normal',due_at TEXT,status TEXT NOT NULL DEFAULT 'open',created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS notes(id TEXT PRIMARY KEY,title TEXT NOT NULL,body TEXT NOT NULL DEFAULT '',tags TEXT NOT NULL DEFAULT '[]',updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS documents(id TEXT PRIMARY KEY,title TEXT NOT NULL,filename TEXT NOT NULL,format TEXT NOT NULL,content TEXT NOT NULL,created_at TEXT NOT NULL,updated_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS events(id TEXT PRIMARY KEY,title TEXT NOT NULL,details TEXT NOT NULL DEFAULT '',start_at TEXT NOT NULL,end_at TEXT,all_day INTEGER NOT NULL DEFAULT 0,source TEXT NOT NULL DEFAULT 'local',created_at TEXT NOT NULL,recurrence TEXT NOT NULL DEFAULT 'none',google_event_id TEXT);
        CREATE TABLE IF NOT EXISTS reminders(id TEXT PRIMARY KEY,title TEXT NOT NULL,due_at TEXT NOT NULL,details TEXT NOT NULL DEFAULT '',status TEXT NOT NULL DEFAULT 'pending',created_at TEXT NOT NULL,notified_at TEXT);
        CREATE TABLE IF NOT EXISTS routines(id TEXT PRIMARY KEY,name TEXT NOT NULL,description TEXT NOT NULL DEFAULT '',steps TEXT NOT NULL,enabled INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL,updated_at TEXT NOT NULL,conditions TEXT NOT NULL DEFAULT '[]');
        CREATE TABLE IF NOT EXISTS routine_runs(id TEXT PRIMARY KEY,routine_id TEXT NOT NULL,status TEXT NOT NULL,results TEXT NOT NULL DEFAULT '[]',created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS study_sessions(id TEXT PRIMARY KEY,subject TEXT NOT NULL,planned_minutes INTEGER NOT NULL,actual_seconds INTEGER NOT NULL DEFAULT 0,started_at TEXT NOT NULL,ended_at TEXT,completed INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS routine_schedules(id TEXT PRIMARY KEY,routine_id TEXT NOT NULL,run_at TEXT NOT NULL,status TEXT NOT NULL DEFAULT 'scheduled',created_at TEXT NOT NULL,recurrence TEXT NOT NULL DEFAULT 'none',anchor_day INTEGER NOT NULL DEFAULT 0);
        CREATE TABLE IF NOT EXISTS routine_triggers(id TEXT PRIMARY KEY,routine_id TEXT NOT NULL,kind TEXT NOT NULL,config TEXT NOT NULL,last_state TEXT NOT NULL DEFAULT '',last_fired_at TEXT,enabled INTEGER NOT NULL DEFAULT 1,created_at TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS dashboard_widgets(id TEXT PRIMARY KEY,kind TEXT NOT NULL,title TEXT NOT NULL,position INTEGER NOT NULL,visible INTEGER NOT NULL DEFAULT 1,config TEXT NOT NULL DEFAULT '{}');
        """)
        reminder_columns={row['name'] for row in self.db.execute('PRAGMA table_info(reminders)')}
        if 'notified_at' not in reminder_columns:
            self.db.execute('ALTER TABLE reminders ADD COLUMN notified_at TEXT')
        event_columns={row['name'] for row in self.db.execute('PRAGMA table_info(events)')}
        if 'google_event_id' not in event_columns:
            self.db.execute('ALTER TABLE events ADD COLUMN google_event_id TEXT')
        self.db.execute('CREATE UNIQUE INDEX IF NOT EXISTS idx_events_google_id ON events(google_event_id) WHERE google_event_id IS NOT NULL')
        if 'recurrence' not in event_columns:
            self.db.execute("ALTER TABLE events ADD COLUMN recurrence TEXT NOT NULL DEFAULT 'none'")
        routine_columns={row['name'] for row in self.db.execute('PRAGMA table_info(routines)')}
        if 'conditions' not in routine_columns:
            self.db.execute("ALTER TABLE routines ADD COLUMN conditions TEXT NOT NULL DEFAULT '[]'")
        schedule_columns={row['name'] for row in self.db.execute('PRAGMA table_info(routine_schedules)')}
        if 'recurrence' not in schedule_columns:
            self.db.execute("ALTER TABLE routine_schedules ADD COLUMN recurrence TEXT NOT NULL DEFAULT 'none'")
        if 'anchor_day' not in schedule_columns:
            self.db.execute("ALTER TABLE routine_schedules ADD COLUMN anchor_day INTEGER NOT NULL DEFAULT 0")
        for item in BUILTIN_PLUGINS:
            self.db.execute("INSERT OR IGNORE INTO plugins VALUES(?,?,?,?,?,?,?)",(item["id"],item["name"],item["category"],item["description"],int(item["enabled"]),item["provider"],"{}"))
        defaults=[("clock","clock","Local time",0),("calendar","calendar","Upcoming events",1),("todos","todos","My tasks",2),("reminders","reminders","Reminders",3),("notes","notes","Recent notes",4),("system","system","System status",5),("weather","weather","Local weather",6)]
        for ident,kind,title,pos in defaults:
            self.db.execute("INSERT OR IGNORE INTO dashboard_widgets(id,kind,title,position) VALUES(?,?,?,?)",(ident,kind,title,pos))
        self.db.commit()

    def rows(self, sql: str, args: tuple=()) -> list[dict[str,Any]]:
        with self.lock: return [dict(r) for r in self.db.execute(sql,args).fetchall()]
    def one(self, sql: str, args: tuple=()) -> dict[str,Any] | None:
        with self.lock:
            r=self.db.execute(sql,args).fetchone()
            return dict(r) if r else None
    def write(self, sql: str, args: tuple=()) -> None:
        with self.lock: self.db.execute(sql,args); self.db.commit()
    def close(self):
        with self.lock: self.db.close()

def now_iso() -> str: return datetime.now(timezone.utc).isoformat()
def new_id() -> str: return uuid.uuid4().hex
