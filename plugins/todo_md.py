"""Read-only parser for Markdown checkbox task lists."""
from __future__ import annotations
from pathlib import Path
import re

TASK=re.compile(r"^\s*[-*+]\s+\[([ xX])\]\s+(.+?)\s*$")
DUE=re.compile(r"\s+\(due:\s*(\d{4}-\d{2}-\d{2})\)\s*$",re.I)

def parse_tasks(text: str, source: str="") -> list[dict]:
    tasks=[]
    for line in text.splitlines():
        match=TASK.match(line)
        if not match:
            continue
        done=match.group(1).lower()=="x"
        title=match.group(2).strip()
        due=None
        due_match=DUE.search(title)
        if due_match:
            due=due_match.group(1)
            title=title[:due_match.start()].strip()
        if title:
            tasks.append({"title":title[:180],"done":done,"due_at":due,"source":source})
    return tasks

def list_tasks(folder: Path, include_done: bool=False) -> list[dict]:
    result=[]
    if not Path(folder).is_dir():
        return result
    for path in sorted(Path(folder).glob("*.md")):
        try:
            for task in parse_tasks(path.read_text(encoding="utf-8",errors="replace"),path.name):
                if include_done or not task["done"]:
                    result.append(task)
        except OSError:
            continue
    return result
