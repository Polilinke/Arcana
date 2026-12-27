"""Small, dependency-free iCalendar reader for user-selected .ics files."""
from __future__ import annotations
from datetime import datetime, timezone
from pathlib import Path
import re

def unfold(text: str) -> list[str]:
    lines=[]
    for line in text.replace("\r\n","\n").replace("\r","\n").split("\n"):
        if line.startswith((" ","\t")) and lines:
            lines[-1]+=line[1:]
        elif line:
            lines.append(line)
    return lines

def _unescape(value: str) -> str:
    return value.replace("\\n","\n").replace("\\N","\n").replace("\\, ",", ").replace("\\,",",").replace("\\;",";").replace("\\\\","\\")

def _date(value: str, params: str) -> tuple[str,bool] | None:
    try:
        if "VALUE=DATE" in params or re.fullmatch(r"\d{8}",value):
            parsed=datetime.strptime(value[:8],"%Y%m%d").replace(tzinfo=timezone.utc)
            return parsed.isoformat(),True
        if value.endswith("Z"):
            parsed=datetime.strptime(value,"%Y%m%dT%H%M%SZ").replace(tzinfo=timezone.utc)
        else:
            parsed=datetime.strptime(value[:15],"%Y%m%dT%H%M%S").astimezone()
        return parsed.isoformat(),False
    except ValueError:
        return None

def parse_ics(text: str) -> list[dict]:
    events=[]
    current=None
    for line in unfold(text):
        upper=line.upper()
        if upper=="BEGIN:VEVENT":
            current={}
        elif upper=="END:VEVENT" and current is not None:
            start=_date(current.get("DTSTART",""),current.get("DTSTART_PARAMS",""))
            finish=_date(current.get("DTEND",""),current.get("DTEND_PARAMS",""))
            if start and current.get("SUMMARY"):
                events.append({
                    "title":_unescape(current["SUMMARY"])[:180],
                    "details":_unescape(current.get("DESCRIPTION",""))[:4000],
                    "start_at":start[0],
                    "end_at":finish[0] if finish else None,
                    "all_day":start[1],
                    "uid":current.get("UID","")[:240],
                })
            current=None
        elif current is not None and ":" in line:
            key,value=line.split(":",1)
            parts=key.split(";",1)
            name=parts[0].upper()
            if name in {"SUMMARY","DESCRIPTION","DTSTART","DTEND","UID"}:
                current[name]=value
                if len(parts)>1:
                    current[name+"_PARAMS"]=parts[1].upper()
    return events

def list_events(folder: Path, start: datetime, end: datetime) -> list[dict]:
    results=[]
    if not Path(folder).is_dir():
        return results
    for path in Path(folder).glob("*.ics"):
        try:
            rows=parse_ics(path.read_text(encoding="utf-8",errors="replace"))
            for row in rows:
                when=datetime.fromisoformat(row["start_at"])
                if start<=when<=end:
                    results.append({**row,"source_file":path.name})
        except OSError:
            continue
    return sorted(results,key=lambda item:item["start_at"])
