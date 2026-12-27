"""Safe condition validation and evaluation for reusable routines."""
from __future__ import annotations
import re
from datetime import datetime, timedelta
from typing import Any, Callable

ALLOWED_CONDITIONS = {"weekday", "time_between", "open_todos_at_least", "reminder_due"}
ALLOWED_REPEATS = {"none", "daily", "weekdays", "weekly", "monthly"}
MAX_CONDITIONS = 5
TIME_PATTERN = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")

class ConditionError(ValueError):
    pass

def validate_conditions(conditions: list[dict[str, Any]]) -> list[dict[str, Any]]:
    if not isinstance(conditions, list) or len(conditions) > MAX_CONDITIONS:
        raise ConditionError(f"A routine can have at most {MAX_CONDITIONS} conditions.")
    cleaned = []
    for item in conditions:
        kind = item.get("type") if isinstance(item, dict) else None
        if kind not in ALLOWED_CONDITIONS:
            raise ConditionError("Unknown routine condition.")
        if kind == "weekday":
            days = item.get("days")
            if not isinstance(days, list) or not days or not all(type(d) is int and 0 <= d <= 6 for d in days):
                raise ConditionError("Weekday conditions need days from 0 (Monday) to 6 (Sunday).")
            cleaned.append({"type": kind, "days": sorted(set(days))})
        elif kind == "time_between":
            start, end = str(item.get("start", "")), str(item.get("end", ""))
            if not TIME_PATTERN.fullmatch(start) or not TIME_PATTERN.fullmatch(end):
                raise ConditionError("Time conditions need start and end times as HH:MM.")
            cleaned.append({"type": kind, "start": start, "end": end})
        elif kind == "open_todos_at_least":
            count = item.get("count")
            if type(count) is not int or not 1 <= count <= 100:
                raise ConditionError("Open-task conditions need a count between 1 and 100.")
            cleaned.append({"type": kind, "count": count})
        else:
            cleaned.append({"type": kind})
    return cleaned

def _in_time_window(now: datetime, start: str, end: str) -> bool:
    current = now.hour * 60 + now.minute
    begin = int(start[:2]) * 60 + int(start[3:])
    finish = int(end[:2]) * 60 + int(end[3:])
    return begin <= current <= finish if begin <= finish else current >= begin or current <= finish

def evaluate_conditions(conditions: list[dict[str, Any]], now: datetime,
                        open_todos: Callable[[], int], reminders_due: Callable[[], int]) -> tuple[bool, list[str]]:
    reasons = []
    for item in conditions:
        kind = item["type"]
        if kind == "weekday" and now.weekday() not in item["days"]:
            reasons.append("It isn't one of the chosen days.")
        elif kind == "time_between" and not _in_time_window(now, item["start"], item["end"]):
            reasons.append(f"It isn't between {item['start']} and {item['end']}.")
        elif kind == "open_todos_at_least" and open_todos() < item["count"]:
            reasons.append(f"Fewer than {item['count']} open tasks.")
        elif kind == "reminder_due" and reminders_due() < 1:
            reasons.append("No reminder is due.")
    return not reasons, reasons

def next_occurrence(run_at: datetime, repeat: str, after: datetime) -> datetime | None:
    if repeat == "none":
        return None
    candidate = run_at
    for _ in range(400):
        candidate += timedelta(days=1)
        if candidate <= after:
            continue
        if repeat == "daily" or repeat == "weekly" and candidate.weekday() == run_at.weekday() or repeat == "weekdays" and candidate.weekday() < 5:
            return candidate
        if repeat == "monthly" and candidate.day == run_at.day:
            return candidate
    return None
