"""Music discovery behind one service boundary, adapted from Resona's architecture.

The UI never talks to YouTube or Audius directly. Requests go through the local
sidecar, which holds the YouTube key, enforces a local quota estimate, and caches
results. Only track metadata is returned; audio is never downloaded or extracted.
"""
from __future__ import annotations

import json
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any, Callable
from zoneinfo import ZoneInfo

YOUTUBE_SEARCH_URL = "https://www.googleapis.com/youtube/v3/search"
YOUTUBE_VIDEOS_URL = "https://www.googleapis.com/youtube/v3/videos"
AUDIUS_BASES = ("https://api.audius.co/v1", "https://discoveryprovider.audius.co/v1")
AUDIUS_APP_NAME = "Arcana"
CACHE_TTL_SECONDS = 24 * 60 * 60
SEARCH_COST = 100          # YouTube search.list
POPULAR_COST = 1           # YouTube videos.list
QUOTA_LIMIT = 10000        # YouTube Data API default daily allowance
QUOTA_WARNING = 8000
MIN_QUERY_LENGTH = 3
MAX_QUERY_LENGTH = 100
REQUEST_TIMEOUT = 10

FetchJson = Callable[[str], tuple[int, Any]]


class MusicError(Exception):
    def __init__(self, message: str, status: int = 502, code: str | None = None) -> None:
        super().__init__(message)
        self.status = status
        self.code = code


def fetch_json(url: str) -> tuple[int, Any]:
    """GET a JSON document. Returns (status, body); HTTP error bodies are parsed too."""
    request = urllib.request.Request(url, headers={"Accept": "application/json", "User-Agent": "Arcana/1.0"})
    try:
        with urllib.request.urlopen(request, timeout=REQUEST_TIMEOUT) as response:
            return response.status, json.loads(response.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        try:
            body = json.loads(exc.read().decode("utf-8") or "{}")
        except ValueError:
            body = {}
        return exc.code, body
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        raise MusicError("The music service is temporarily unavailable.", 502) from exc


class TTLCache:
    """Bounded metadata cache that survives application restarts when a path is supplied."""

    def __init__(self, ttl: float = CACHE_TTL_SECONDS, clock: Callable[[], float] = time.time,
                 path: Path | None = None, max_items: int = 500) -> None:
        self._ttl = ttl
        self._clock = clock
        self._path = path
        self._max_items = max_items
        self._items: dict[str, tuple[float, Any]] = {}
        self._lock = threading.Lock()
        self._load()

    def _load(self) -> None:
        if self._path is None:
            return
        try:
            raw = json.loads(self._path.read_text(encoding="utf-8"))
            now = self._clock()
            if isinstance(raw, dict):
                self._items = {str(k): (float(v["expires"]), v["value"])
                               for k, v in raw.items()
                               if isinstance(v, dict) and float(v.get("expires", 0)) > now}
                self._items = dict(list(self._items.items())[-self._max_items:])
        except (OSError, ValueError, TypeError, KeyError):
            self._items = {}

    def _save(self) -> None:
        if self._path is None:
            return
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            payload = {k: {"expires": expiry, "value": value}
                       for k, (expiry, value) in list(self._items.items())[-self._max_items:]}
            temporary = self._path.with_suffix(self._path.suffix + ".tmp")
            temporary.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
            temporary.replace(self._path)
        except (OSError, TypeError):
            pass

    def get(self, key: str) -> Any | None:
        with self._lock:
            entry = self._items.get(key)
            if entry and entry[0] > self._clock():
                return entry[1]
            self._items.pop(key, None)
            self._save()
            return None

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._items[key] = (self._clock() + self._ttl, value)
            while len(self._items) > self._max_items:
                self._items.pop(next(iter(self._items)))
            self._save()


class QuotaTracker:
    """Local estimate of the YouTube daily quota. Google's own count is authoritative.

    Quota resets at midnight Pacific Time, so the counter follows the Pacific date.
    """

    def __init__(self, path: Path, limit: int = QUOTA_LIMIT, warning: int = QUOTA_WARNING,
                 clock: Callable[[], datetime] | None = None) -> None:
        self._path = path
        self._limit = limit
        self._warning = warning
        self._clock = clock or (lambda: datetime.now(ZoneInfo("America/Los_Angeles")))
        self._lock = threading.Lock()

    def _today(self) -> str:
        return self._clock().date().isoformat()

    def _load(self) -> dict[str, Any]:
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            if isinstance(data, dict) and data.get("date") == self._today():
                return data
        except (OSError, ValueError):
            pass
        return {"date": self._today(), "used": 0}

    def _save(self, data: dict[str, Any]) -> None:
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            self._path.write_text(json.dumps(data), encoding="utf-8")
        except OSError:
            pass  # The estimate is best-effort; never fail a search over it.

    def snapshot(self) -> dict[str, Any]:
        with self._lock:
            data = self._load()
        return {"used": data["used"], "limit": self._limit, "warning": self._warning, "date": data["date"]}

    def can_spend(self, units: int) -> bool:
        return self.snapshot()["used"] + units <= self._limit

    def spend(self, units: int) -> None:
        with self._lock:
            data = self._load()
            data["used"] += units
            self._save(data)


def _decode_html(value: str = "") -> str:
    replacements = {"&amp;": "&", "&#39;": "'", "&apos;": "'", "&quot;": '"', "&lt;": "<", "&gt;": ">"}
    for entity, char in replacements.items():
        value = value.replace(entity, char)
    return value


def _clean_query(raw: str) -> str:
    query = " ".join(raw.split())[:MAX_QUERY_LENGTH]
    if len(query) < MIN_QUERY_LENGTH:
        raise MusicError(f"Search must be at least {MIN_QUERY_LENGTH} characters.", 400)
    return query


class YouTubeProvider:
    name = "youtube"

    def __init__(self, api_key: str, quota: QuotaTracker, cache: TTLCache, fetch: FetchJson = fetch_json) -> None:
        self._key = api_key
        self._quota = quota
        self._cache = cache
        self._fetch = fetch

    def _call(self, base: str, params: dict[str, str], cost: int) -> list[dict[str, Any]]:
        if not self._quota.can_spend(cost):
            raise MusicError("Arcana has reached its daily YouTube search allowance. Try again after midnight Pacific time.",
                             503, "QUOTA_EXHAUSTED")
        url = base + "?" + urllib.parse.urlencode({**params, "key": self._key})
        status, data = self._fetch(url)
        if status >= 400:
            reason = ""
            errors = (data or {}).get("error", {}).get("errors", [])
            if errors:
                reason = errors[0].get("reason", "")
            message = (data or {}).get("error", {}).get("message", "") or "YouTube request failed."
            if status == 403 and re.search(r"quota", reason + message, re.IGNORECASE):
                self._quota.spend(cost)
                raise MusicError("YouTube's daily quota has been reached.", 503, "QUOTA_EXHAUSTED")
            raise MusicError(message, status if 400 <= status < 600 else 502)
        self._quota.spend(cost)
        return list((data or {}).get("items", []))

    @staticmethod
    def _map(items: list[dict[str, Any]]) -> list[dict[str, str]]:
        tracks = []
        for item in items:
            video_id = item.get("id", {}).get("videoId") if isinstance(item.get("id"), dict) else item.get("id")
            snippet = item.get("snippet", {})
            thumbs = snippet.get("thumbnails", {})
            if not video_id:
                continue
            tracks.append({
                "id": str(video_id),
                "title": _decode_html(snippet.get("title", "")),
                "artist": _decode_html(snippet.get("channelTitle", "")),
                "thumbnail": (thumbs.get("medium") or thumbs.get("default") or {}).get("url", ""),
                "source": "youtube",
            })
        return tracks

    def search(self, raw_query: str) -> list[dict[str, str]]:
        query = _clean_query(raw_query)
        cache_key = "yt-search:" + query.lower()
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached
        items = self._call(YOUTUBE_SEARCH_URL, {
            "part": "snippet", "type": "video", "videoCategoryId": "10",
            "maxResults": "20", "q": query,
        }, SEARCH_COST)
        tracks = self._map(items)
        self._cache.set(cache_key, tracks)
        return tracks

    def trending(self, region: str = "IN") -> list[dict[str, str]]:
        region = region.upper() if re.fullmatch(r"[A-Za-z]{2}", region or "") else "IN"
        cache_key = "yt-popular:" + region
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached
        items = self._call(YOUTUBE_VIDEOS_URL, {
            "part": "snippet", "chart": "mostPopular", "videoCategoryId": "10",
            "regionCode": region, "maxResults": "20",
        }, POPULAR_COST)
        tracks = self._map(items)
        self._cache.set(cache_key, tracks)
        return tracks


class AudiusProvider:
    """Read-only Audius search. No key is needed; failover tries each discovery node in turn."""

    name = "audius"

    def __init__(self, cache: TTLCache, fetch: FetchJson = fetch_json, bases: tuple[str, ...] = AUDIUS_BASES) -> None:
        self._cache = cache
        self._fetch = fetch
        self._bases = bases

    def _request(self, path: str, params: dict[str, str]) -> list[dict[str, Any]]:
        last_error: Exception | None = None
        for base in self._bases:
            url = base + path + "?" + urllib.parse.urlencode({**params, "app_name": AUDIUS_APP_NAME})
            try:
                status, payload = self._fetch(url)
                if status >= 400 or not isinstance(payload, dict) or payload.get("error"):
                    raise MusicError("Audius returned an error.", 502)
                data = payload.get("data")
                return data if isinstance(data, list) else []
            except MusicError as exc:
                last_error = exc
        raise MusicError(str(last_error) if last_error else "Audius is temporarily unavailable.", 502)

    @staticmethod
    def _map(tracks: list[dict[str, Any]]) -> list[dict[str, Any]]:
        mapped = []
        for track in tracks:
            artwork = track.get("artwork") or {}
            artist = track.get("user") or {}
            download_allowed = bool(track.get("is_downloadable")) and not track.get("is_stream_gated") and not track.get("download_conditions")
            mapped.append({
                "id": str(track.get("id", "")),
                "title": track.get("title") or "Untitled track",
                "artist": artist.get("name") or artist.get("handle") or "Unknown artist",
                "thumbnail": artwork.get("480x480") or artwork.get("150x150") or "",
                "duration": int(track.get("duration") or 0),
                "permalink": ("https://audius.co" + track["permalink"]) if track.get("permalink") else "",
                "stream_url": AUDIUS_BASES[0] + "/tracks/" + urllib.parse.quote(str(track.get("id", ""))) + "/stream?" +
                              urllib.parse.urlencode({"app_name": AUDIUS_APP_NAME}),
                "is_downloadable": download_allowed,
                "download_url": (AUDIUS_BASES[0] + "/tracks/" + urllib.parse.quote(str(track.get("id", ""))) +
                                 "/download?" + urllib.parse.urlencode({"app_name": AUDIUS_APP_NAME}))
                                if download_allowed else "",
                "source": "audius",
            })
        return [track for track in mapped if track["id"]]

    def search(self, raw_query: str) -> list[dict[str, Any]]:
        query = _clean_query(raw_query)
        cache_key = "audius-search:" + query.lower()
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached
        tracks = self._map(self._request("/tracks/search", {"query": query, "limit": "25", "sort_method": "relevant"}))
        self._cache.set(cache_key, tracks)
        return tracks

    def trending(self, region: str = "IN") -> list[dict[str, Any]]:
        cache_key = "audius-trending"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached
        tracks = self._map(self._request("/tracks/trending", {"time": "week", "limit": "50"}))
        self._cache.set(cache_key, tracks)
        return tracks

    def related(self, track_id: str, limit: int = 30) -> list[dict[str, Any]]:
        clean_id = str(track_id or "").strip()
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", clean_id):
            raise MusicError("That Audius track ID is invalid.", 400)
        bounded_limit = max(1, min(int(limit), 50))
        cache_key = f"audius-related:{clean_id}:{bounded_limit}"
        cached = self._cache.get(cache_key)
        if cached is not None:
            return cached
        tracks = self._map(self._request(f"/tracks/{urllib.parse.quote(clean_id)}/related",
                                         {"limit": str(bounded_limit)}))
        self._cache.set(cache_key, tracks)
        return tracks


class MusicService:
    """Single entry point the sidecar uses. Picks a provider by name and reports readiness."""

    def __init__(self, youtube_key: str, quota_path: Path,
                 fetch: FetchJson = fetch_json, clock: Callable[[], float] = time.time) -> None:
        cache = TTLCache(clock=clock, path=quota_path.with_name("music_cache.json"))
        self.quota = QuotaTracker(quota_path)
        self.youtube = YouTubeProvider(youtube_key, self.quota, cache, fetch) if youtube_key else None
        self.audius = AudiusProvider(cache, fetch)

    def _provider(self, source: str) -> YouTubeProvider | AudiusProvider:
        if source == "audius":
            return self.audius
        if source == "youtube":
            if self.youtube is None:
                raise MusicError("YouTube search is not configured. Add YOUTUBE_API_KEY to the Arcana .env file.", 503,
                                 "NOT_CONFIGURED")
            return self.youtube
        raise MusicError("Unknown music source.", 400)

    def search(self, source: str, query: str) -> list[dict[str, Any]]:
        return self._provider(source).search(query)

    def trending(self, source: str, region: str = "IN") -> list[dict[str, Any]]:
        return self._provider(source).trending(region)

    def related(self, source: str, track_id: str, limit: int = 30) -> list[dict[str, Any]]:
        if source != "audius":
            raise MusicError("Related-track discovery is currently available for Audius tracks.", 400)
        return self.audius.related(track_id, limit)

    def status(self) -> dict[str, Any]:
        return {
            "sources": {"youtube": self.youtube is not None, "audius": True},
            "quota": self.quota.snapshot(),
        }
