"""Saved tracks and playlists for the Music tab, stored in their own small SQLite file."""
from __future__ import annotations

import re
import sqlite3
import threading
from pathlib import Path
from typing import Any

SOURCES = ("youtube", "audius")
MAX_PLAYLISTS = 100
MAX_PLAYLIST_TRACKS = 500
TRACK_ID_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class LibraryError(Exception):
    def __init__(self, message: str, status: int = 400) -> None:
        super().__init__(message)
        self.status = status


def clean_track(track: dict[str, Any]) -> dict[str, Any]:
    """Accept only the fields we store, with simple limits, so nothing unexpected reaches the database."""
    source = str(track.get("source", ""))
    if source not in SOURCES:
        raise LibraryError("Unknown music source.")
    track_id = str(track.get("id", ""))
    if not TRACK_ID_PATTERN.fullmatch(track_id):
        raise LibraryError("That track has an invalid ID.")
    thumbnail = str(track.get("thumbnail", "") or "")[:500]
    if thumbnail and not thumbnail.startswith("https://"):
        thumbnail = ""
    stream_url = str(track.get("stream_url", "") or "")
    if source == "audius" and stream_url and not stream_url.startswith("https://api.audius.co/"):
        stream_url = ""
    if source == "youtube":
        stream_url = ""
    is_downloadable = bool(track.get("is_downloadable")) and source == "audius"
    download_url = str(track.get("download_url", "") or "")
    expected_download = f"https://api.audius.co/v1/tracks/{track_id}/download"
    if not is_downloadable or not download_url.startswith(expected_download):
        is_downloadable = False
        download_url = ""
    return {
        "source": source,
        "track_id": track_id,
        "title": (str(track.get("title", "")) or "Untitled track")[:200],
        "artist": (str(track.get("artist", "")) or "Unknown artist")[:200],
        "thumbnail": thumbnail,
        "stream_url": stream_url,
        "is_downloadable": is_downloadable,
        "download_url": download_url,
    }


class MusicLibrary:
    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._connection = sqlite3.connect(path, check_same_thread=False)
        self._connection.row_factory = sqlite3.Row
        self._lock = threading.RLock()
        with self._lock:
            self._connection.executescript(
                """
                CREATE TABLE IF NOT EXISTS saved_tracks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL, track_id TEXT NOT NULL,
                    title TEXT NOT NULL, artist TEXT NOT NULL, thumbnail TEXT NOT NULL DEFAULT '',
                    stream_url TEXT NOT NULL DEFAULT '',
                    is_downloadable INTEGER NOT NULL DEFAULT 0,
                    download_url TEXT NOT NULL DEFAULT '',
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(source, track_id)
                );
                CREATE TABLE IF NOT EXISTS recent_plays (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL, track_id TEXT NOT NULL,
                    title TEXT NOT NULL, artist TEXT NOT NULL, thumbnail TEXT NOT NULL DEFAULT '',
                    played_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS playlists (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL UNIQUE,
                    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS playlist_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    playlist_id INTEGER NOT NULL REFERENCES playlists(id) ON DELETE CASCADE,
                    source TEXT NOT NULL, track_id TEXT NOT NULL,
                    title TEXT NOT NULL, artist TEXT NOT NULL, thumbnail TEXT NOT NULL DEFAULT '',
                    stream_url TEXT NOT NULL DEFAULT '',
                    is_downloadable INTEGER NOT NULL DEFAULT 0,
                    download_url TEXT NOT NULL DEFAULT '',
                    position INTEGER NOT NULL
                );
                CREATE TABLE IF NOT EXISTS track_feedback (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    source TEXT NOT NULL, track_id TEXT NOT NULL,
                    title TEXT NOT NULL, artist TEXT NOT NULL,
                    vote INTEGER NOT NULL CHECK(vote IN (-1, 1)),
                    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(source, track_id)
                );
                """
            )
            # Additive migrations keep existing user libraries intact.
            for table in ("saved_tracks", "playlist_items"):
                columns = {row["name"] for row in self._connection.execute(f"PRAGMA table_info({table})")}
                if "is_downloadable" not in columns:
                    self._connection.execute(f"ALTER TABLE {table} ADD COLUMN is_downloadable INTEGER NOT NULL DEFAULT 0")
                if "download_url" not in columns:
                    self._connection.execute(f"ALTER TABLE {table} ADD COLUMN download_url TEXT NOT NULL DEFAULT ''")
            self._connection.commit()

    def close(self) -> None:
        self._connection.close()

    @staticmethod
    def _track_json(row: sqlite3.Row) -> dict[str, Any]:
        return {"id": row["track_id"], "source": row["source"], "title": row["title"], "artist": row["artist"],
                "thumbnail": row["thumbnail"], "stream_url": row["stream_url"],
                "is_downloadable": bool(row["is_downloadable"]), "download_url": row["download_url"]}

    def saved_tracks(self) -> list[dict[str, str]]:
        with self._lock:
            rows = self._connection.execute("SELECT * FROM saved_tracks ORDER BY id DESC").fetchall()
        return [self._track_json(row) for row in rows]

    def save_track(self, track: dict[str, Any]) -> None:
        t = clean_track(track)
        with self._lock:
            self._connection.execute(
                """INSERT INTO saved_tracks(source, track_id, title, artist, thumbnail, stream_url, is_downloadable, download_url)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?) ON CONFLICT(source, track_id) DO UPDATE SET
                   title=excluded.title, artist=excluded.artist, thumbnail=excluded.thumbnail, stream_url=excluded.stream_url,
                   is_downloadable=excluded.is_downloadable, download_url=excluded.download_url""",
                (t["source"], t["track_id"], t["title"], t["artist"], t["thumbnail"], t["stream_url"],
                 int(t["is_downloadable"]), t["download_url"]),
            )
            self._connection.commit()

    def unsave_track(self, source: str, track_id: str) -> bool:
        with self._lock:
            cursor = self._connection.execute("DELETE FROM saved_tracks WHERE source=? AND track_id=?", (source, track_id))
            self._connection.commit()
            return cursor.rowcount > 0

    def is_saved(self, source: str, track_id: str) -> bool:
        with self._lock:
            return self._connection.execute(
                "SELECT 1 FROM saved_tracks WHERE source=? AND track_id=?", (source, track_id)).fetchone() is not None


    def record_play(self, track: dict[str, Any]) -> None:
        t = clean_track(track)
        with self._lock:
            self._connection.execute(
                "INSERT INTO recent_plays(source,track_id,title,artist,thumbnail) VALUES(?,?,?,?,?)",
                (t["source"], t["track_id"], t["title"], t["artist"], t["thumbnail"]),
            )
            self._connection.execute(
                """DELETE FROM recent_plays WHERE id NOT IN
                   (SELECT id FROM recent_plays ORDER BY id DESC LIMIT 100)"""
            )
            self._connection.commit()

    def clear_history(self) -> None:
        with self._lock:
            self._connection.execute("DELETE FROM recent_plays")
            self._connection.commit()

    def recent_plays(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT * FROM recent_plays ORDER BY id DESC LIMIT 100"
            ).fetchall()
        return [{"id": row["track_id"], "source": row["source"], "title": row["title"],
                 "artist": row["artist"], "thumbnail": row["thumbnail"],
                 "played_at": row["played_at"]} for row in rows]

    def set_feedback(self, track: dict[str, Any], vote: int) -> None:
        if vote not in (-1, 1):
            raise LibraryError("Feedback must be a thumbs-up or thumbs-down.")
        t = clean_track(track)
        with self._lock:
            self._connection.execute(
                """INSERT INTO track_feedback(source, track_id, title, artist, vote, updated_at)
                   VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
                   ON CONFLICT(source, track_id) DO UPDATE SET
                   title=excluded.title, artist=excluded.artist, vote=excluded.vote,
                   updated_at=CURRENT_TIMESTAMP""",
                (t["source"], t["track_id"], t["title"], t["artist"], vote),
            )
            self._connection.commit()

    def feedback(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT source, track_id AS id, title, artist, vote, updated_at FROM track_feedback ORDER BY updated_at DESC"
            ).fetchall()
        return [dict(row) for row in rows]

    def playlists(self) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._connection.execute(
                """SELECT p.id, p.name, (SELECT COUNT(*) FROM playlist_items i WHERE i.playlist_id = p.id) AS count
                   FROM playlists p ORDER BY p.name COLLATE NOCASE""").fetchall()
        return [{"id": row["id"], "name": row["name"], "count": row["count"]} for row in rows]

    def create_playlist(self, name: str) -> int:
        clean = " ".join(name.split())[:60]
        if not clean:
            raise LibraryError("A playlist needs a name.")
        with self._lock:
            count = self._connection.execute("SELECT COUNT(*) AS c FROM playlists").fetchone()["c"]
            if count >= MAX_PLAYLISTS:
                raise LibraryError(f"You can have at most {MAX_PLAYLISTS} playlists.")
            try:
                cursor = self._connection.execute("INSERT INTO playlists(name) VALUES (?)", (clean,))
            except sqlite3.IntegrityError as exc:
                raise LibraryError("A playlist with that name already exists.", 409) from exc
            self._connection.commit()
            return int(cursor.lastrowid)

    def delete_playlist(self, playlist_id: int) -> bool:
        with self._lock:
            cursor = self._connection.execute("DELETE FROM playlists WHERE id=?", (playlist_id,))
            self._connection.commit()
            return cursor.rowcount > 0

    def playlist_tracks(self, playlist_id: int) -> list[dict[str, Any]] | None:
        with self._lock:
            exists = self._connection.execute("SELECT 1 FROM playlists WHERE id=?", (playlist_id,)).fetchone()
            if not exists:
                return None
            rows = self._connection.execute(
                "SELECT * FROM playlist_items WHERE playlist_id=? ORDER BY position", (playlist_id,)).fetchall()
        return [{**self._track_json(row), "item_id": row["id"]} for row in rows]

    def add_to_playlist(self, playlist_id: int, track: dict[str, Any]) -> int:
        t = clean_track(track)
        with self._lock:
            exists = self._connection.execute("SELECT 1 FROM playlists WHERE id=?", (playlist_id,)).fetchone()
            if not exists:
                raise LibraryError("That playlist no longer exists.", 404)
            count, last = self._connection.execute(
                "SELECT COUNT(*), COALESCE(MAX(position), 0) FROM playlist_items WHERE playlist_id=?", (playlist_id,)).fetchone()
            if count >= MAX_PLAYLIST_TRACKS:
                raise LibraryError(f"A playlist can hold at most {MAX_PLAYLIST_TRACKS} tracks.")
            cursor = self._connection.execute(
                """INSERT INTO playlist_items(playlist_id, source, track_id, title, artist, thumbnail, stream_url,
                   is_downloadable, download_url, position) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (playlist_id, t["source"], t["track_id"], t["title"], t["artist"], t["thumbnail"], t["stream_url"],
                 int(t["is_downloadable"]), t["download_url"], last + 1),
            )
            self._connection.commit()
            return int(cursor.lastrowid)

    def remove_from_playlist(self, playlist_id: int, item_id: int) -> bool:
        with self._lock:
            cursor = self._connection.execute("DELETE FROM playlist_items WHERE id=? AND playlist_id=?", (item_id, playlist_id))
            self._connection.commit()
            return cursor.rowcount > 0
