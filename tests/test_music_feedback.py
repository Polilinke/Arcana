import tempfile
from pathlib import Path

import pytest

from music.library import LibraryError, MusicLibrary


def test_feedback_is_persisted_and_updated():
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "music.db"
        library = MusicLibrary(path)
        track = {"id": "track-1", "source": "audius", "title": "Blue Hour", "artist": "Nova"}
        library.set_feedback(track, 1)
        assert library.feedback()[0]["vote"] == 1
        library.set_feedback(track, -1)
        rows = library.feedback()
        assert len(rows) == 1
        assert rows[0]["vote"] == -1
        library.close()
        reopened = MusicLibrary(path)
        assert reopened.feedback()[0]["vote"] == -1
        reopened.close()


def test_feedback_rejects_invalid_vote():
    with tempfile.TemporaryDirectory() as directory:
        library = MusicLibrary(Path(directory) / "music.db")
        with pytest.raises(LibraryError):
            library.set_feedback({"id": "track-1", "source": "audius"}, 0)
        library.close()
