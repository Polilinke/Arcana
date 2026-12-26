import json
import os
import tempfile
import unittest
from pathlib import Path

from memory.store import MemoryStore


class TagStoreTests(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.store = MemoryStore(str(Path(self._dir.name) / "jarvis.db"))
        self.store.remember("I like green tea", source="user")
        self.store.remember("My sister is called Priya", source="user")
        self.ids = {m.content: m.id for m in self.store.search_memories("", 10)}

    def tearDown(self):
        self.store.close()
        self._dir.cleanup()

    def test_tags_are_saved_and_listed_with_counts(self):
        self.store.update_memory(self.ids["I like green tea"], "I like green tea", "drinks,food")
        self.store.update_memory(self.ids["My sister is called Priya"], "My sister is called Priya", "family")
        counts = {row["tag"]: row["count"] for row in self.store.list_tags()}
        self.assertEqual(counts, {"drinks": 1, "food": 1, "family": 1})

    def test_tag_filter_returns_only_tagged_memories(self):
        self.store.update_memory(self.ids["My sister is called Priya"], "My sister is called Priya", "family")
        results = [m.content for m in self.store.search_memories("", 10, tag="family")]
        self.assertEqual(results, ["My sister is called Priya"])

    def test_untagged_update_keeps_existing_tags(self):
        memory_id = self.ids["I like green tea"]
        self.store.update_memory(memory_id, "I like green tea", "drinks")
        self.store.update_memory(memory_id, "I like jasmine tea")
        self.assertEqual(self.store.search_memories("jasmine", 1)[0].tags, "drinks")

    def test_existing_database_gets_tags_column(self):
        import sqlite3
        path = Path(self._dir.name) / "old.db"
        connection = sqlite3.connect(path)
        connection.executescript("CREATE TABLE memories (id INTEGER PRIMARY KEY AUTOINCREMENT, content TEXT NOT NULL UNIQUE, source TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP); INSERT INTO memories(content, source) VALUES ('old fact','user');")
        connection.commit(); connection.close()
        migrated = MemoryStore(str(path))
        try:
            self.assertEqual(migrated.search_memories("old", 1)[0].tags, "")
        finally:
            migrated.close()


class Phase3EndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        cls._dir = tempfile.TemporaryDirectory()
        os.environ["ARCANA_DATA_DIR"] = cls._dir.name
        os.environ.pop("GEMINI_API_KEY", None)
        os.environ["YOUTUBE_API_KEY"] = "SECRETKEY1234"
        import arcana_service
        cls.service = arcana_service
        cls.client = TestClient(arcana_service.app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls._dir.cleanup()
        os.environ.pop("YOUTUBE_API_KEY", None)

    def memory_id(self, text):
        self.service.store.remember(text, source="user")
        return self.service.store.search_memories(text, 1)[0].id

    def test_tags_are_normalised_and_returned(self):
        memory_id = self.memory_id("Likes hiking in the hills")
        response = self.client.patch(f"/memories/{memory_id}", json={"text": "Likes hiking", "tags": ["  Hobbies ", "outdoors", "hobbies"]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["tags"], ["hobbies", "outdoors"])
        listed = self.client.get("/memories", params={"tag": "outdoors"}).json()
        self.assertTrue(any(item["id"] == memory_id for item in listed))

    def test_bad_tag_is_rejected(self):
        memory_id = self.memory_id("Tagged memory check")
        self.assertEqual(self.client.patch(f"/memories/{memory_id}", json={"text": "x", "tags": ["<script>"]}).status_code, 422)
        self.assertEqual(self.client.patch(f"/memories/{memory_id}", json={"text": "x", "tags": [str(i) for i in range(9)]}).status_code, 422)

    def test_tag_counts_endpoint(self):
        self.assertIsInstance(self.client.get("/memories/tags").json(), list)

    def test_voice_rate_and_volume_validated_and_saved(self):
        self.assertEqual(self.client.post("/settings", json={"voice_rate": 11}).status_code, 422)
        self.assertEqual(self.client.post("/settings", json={"voice_volume": 101}).status_code, 422)
        self.assertEqual(self.client.post("/settings", json={"voice_rate": 3, "voice_volume": 80}).status_code, 200)
        saved = self.client.get("/settings").json()
        self.assertEqual((saved["voice_rate"], saved["voice_volume"]), (3, 80))

    def test_auto_memory_switch_reaches_the_assistant(self):
        from brain.assistant import Jarvis
        from tests.test_streaming import StreamProvider
        original = self.service.assistant
        self.service.assistant = Jarvis(StreamProvider(), self.service.store)
        try:
            self.client.post("/settings", json={"auto_memory": False})
            self.assertFalse(self.service.assistant.auto_memory)
            self.client.post("/settings", json={"auto_memory": True})
            self.assertTrue(self.service.assistant.auto_memory)
        finally:
            self.service.assistant = original

    def test_key_status_never_returns_the_full_key(self):
        body = self.client.get("/keys").json()
        self.assertTrue(body["youtube"]["configured"])
        self.assertEqual(body["youtube"]["hint"], "1234")
        self.assertNotIn("SECRETKEY1234", json.dumps(body))
        self.assertFalse(body["gemini"]["configured"])

    def test_export_contains_conversations_and_memories(self):
        chat = self.service.store.create_conversation("Export test")
        self.service.store.add_message("user", "exported question", chat)
        self.memory_id("Exported memory fact")
        response = self.client.get("/export")
        self.assertEqual(response.status_code, 200)
        self.assertIn("attachment", response.headers["content-disposition"])
        data = json.loads(response.text)
        titles = [c["title"] for c in data["conversations"]]
        self.assertIn("Export test", titles)
        self.assertIn("Exported memory fact", [m["text"] for m in data["memories"]])


class MusicLibraryTests(unittest.TestCase):
    def setUp(self):
        from music.library import MusicLibrary
        self._dir = tempfile.TemporaryDirectory()
        self.library = MusicLibrary(Path(self._dir.name) / "music.db")

    def tearDown(self):
        self.library.close()
        self._dir.cleanup()

    def track(self, **overrides):
        base = {"source": "youtube", "id": "abc123", "title": "Song", "artist": "Artist",
                "thumbnail": "https://i.ytimg.com/x.jpg", "stream_url": ""}
        base.update(overrides)
        return base

    def test_save_and_unsave(self):
        self.library.save_track(self.track())
        self.assertTrue(self.library.is_saved("youtube", "abc123"))
        self.assertTrue(self.library.unsave_track("youtube", "abc123"))
        self.assertFalse(self.library.is_saved("youtube", "abc123"))

    def test_saving_twice_updates_instead_of_duplicating(self):
        self.library.save_track(self.track(title="First"))
        self.library.save_track(self.track(title="Second"))
        self.assertEqual([t["title"] for t in self.library.saved_tracks()], ["Second"])

    def test_playlist_lifecycle(self):
        playlist = self.library.create_playlist("  Road   trip ")
        self.library.add_to_playlist(playlist, self.track(id="one"))
        self.library.add_to_playlist(playlist, self.track(id="two"))
        tracks = self.library.playlist_tracks(playlist)
        self.assertEqual([t["id"] for t in tracks], ["one", "two"])
        self.assertEqual(self.library.playlists()[0]["name"], "Road trip")
        self.assertTrue(self.library.remove_from_playlist(playlist, tracks[0]["item_id"]))
        self.assertEqual([t["id"] for t in self.library.playlist_tracks(playlist)], ["two"])

    def test_duplicate_and_empty_names_are_refused(self):
        from music.library import LibraryError
        self.library.create_playlist("Mix")
        with self.assertRaises(LibraryError) as duplicate:
            self.library.create_playlist("Mix")
        self.assertEqual(duplicate.exception.status, 409)
        with self.assertRaises(LibraryError):
            self.library.create_playlist("   ")

    def test_invalid_track_ids_and_sources_are_refused(self):
        from music.library import LibraryError
        with self.assertRaises(LibraryError):
            self.library.save_track(self.track(id="../../etc"))
        with self.assertRaises(LibraryError):
            self.library.save_track(self.track(source="spotify"))

    def test_untrusted_urls_are_dropped(self):
        from music.library import clean_track
        cleaned = clean_track(self.track(thumbnail="javascript:alert(1)", source="audius", id="7",
                                         stream_url="https://evil.example/stream"))
        self.assertEqual(cleaned["thumbnail"], "")
        self.assertEqual(cleaned["stream_url"], "")

    def test_deleting_a_playlist_removes_its_tracks(self):
        playlist = self.library.create_playlist("Temp")
        self.library.add_to_playlist(playlist, self.track())
        self.library.delete_playlist(playlist)
        self.assertIsNone(self.library.playlist_tracks(playlist))


class MusicEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        cls._dir = tempfile.TemporaryDirectory()
        os.environ["ARCANA_DATA_DIR"] = cls._dir.name
        import arcana_service
        cls.client = TestClient(arcana_service.app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls._dir.cleanup()

    def test_save_playlist_and_overview_round_trip(self):
        track = {"source": "youtube", "id": "vid_1", "title": "T", "artist": "A", "thumbnail": ""}
        self.assertEqual(self.client.post("/music/saved", json=track).status_code, 200)
        playlist = self.client.post("/music/playlists", json={"name": "Endpoint list"}).json()
        self.assertEqual(self.client.post(f"/music/playlists/{playlist['id']}/tracks", json=track).status_code, 200)
        overview = self.client.get("/music/library").json()
        self.assertIn("vid_1", [t["id"] for t in overview["saved"]])
        detail = self.client.get(f"/music/playlists/{playlist['id']}").json()
        self.assertEqual(detail["tracks"][0]["id"], "vid_1")

    def test_bad_track_is_rejected_with_422(self):
        self.assertEqual(self.client.post("/music/saved", json={"source": "youtube", "id": "bad id!"}).status_code, 400)
        self.assertEqual(self.client.post("/music/saved", json={"source": "nope", "id": "x"}).status_code, 422)

    def test_duplicate_playlist_is_409(self):
        self.client.post("/music/playlists", json={"name": "Dup"})
        self.assertEqual(self.client.post("/music/playlists", json={"name": "Dup"}).status_code, 409)

    def test_unknown_playlist_is_404(self):
        self.assertEqual(self.client.get("/music/playlists/999999").status_code, 404)
