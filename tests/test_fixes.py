import os
import tempfile
import unittest
from pathlib import Path

from brain.assistant import Jarvis
from memory.store import MemoryStore


class StubProvider:
    def __init__(self) -> None:
        self.calls = []

    def reply(self, message, history, memories) -> str:
        self.calls.append(history)
        return "ok"


class ScopedHistoryTests(unittest.TestCase):
    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.store = MemoryStore(str(Path(self._dir.name) / "jarvis.db"))

    def tearDown(self) -> None:
        self.store.close()
        self._dir.cleanup()

    def test_no_conversation_returns_no_history(self) -> None:
        chat = self.store.create_conversation()
        self.store.add_message("user", "private chat text", chat)
        self.assertEqual(self.store.recent_history(10, None), [])

    def test_chat_context_never_includes_other_chats(self) -> None:
        provider = StubProvider()
        assistant = Jarvis(provider, self.store)
        first = self.store.create_conversation()
        second = self.store.create_conversation()
        assistant.respond("secret from first chat", first)
        assistant.respond("hello in second chat", second)
        self.assertNotIn(("user", "secret from first chat"), provider.calls[-1])

    def test_clear_without_id_only_touches_unscoped_messages(self) -> None:
        chat = self.store.create_conversation()
        self.store.add_message("user", "keep me", chat)
        self.store.clear_recent_history(None)
        self.assertEqual(self.store.recent_history(10, chat), [("user", "keep me")])


class CommandPersistenceTests(unittest.TestCase):
    def test_commands_are_saved_to_their_conversation(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = MemoryStore(str(Path(directory) / "jarvis.db"))
            try:
                assistant = Jarvis(StubProvider(), store)
                chat = store.create_conversation()
                assistant.respond("/help", chat)
                history = store.recent_history(10, chat)
                self.assertEqual([role for role, _ in history], ["user", "assistant"])
                self.assertEqual(history[0][1], "/help")
            finally:
                store.close()


class AutoMemoryTests(unittest.TestCase):
    def test_questions_and_long_messages_are_not_saved(self) -> None:
        self.assertEqual(Jarvis._facts_to_remember("I'm going to the shop, what should I buy?"), [])
        self.assertEqual(Jarvis._facts_to_remember("I like " + "x" * 200), [])

    def test_short_statement_is_saved_as_first_sentence_only(self) -> None:
        self.assertEqual(
            Jarvis._facts_to_remember("I like tea. Also my card number is 1234."),
            ["I like tea"],
        )


class ServiceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from fastapi.testclient import TestClient

        cls._dir = tempfile.TemporaryDirectory()
        os.environ["ARCANA_DATA_DIR"] = cls._dir.name
        os.environ.pop("GEMINI_API_KEY", None)
        import arcana_service

        cls.service = arcana_service
        cls.client = TestClient(arcana_service.app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.client.__exit__(None, None, None)
        cls._dir.cleanup()

    def test_chat_without_key_is_rejected_cleanly(self) -> None:
        response = self.client.post("/chat", json={"text": "hi"})
        self.assertEqual(response.status_code, 503)

    def test_oversized_message_is_rejected(self) -> None:
        response = self.client.post("/chat", json={"text": "x" * 8001})
        self.assertEqual(response.status_code, 422)

    def test_invalid_settings_are_rejected(self) -> None:
        self.assertEqual(self.client.post("/settings", json={"accent": "#zzzzzz"}).status_code, 422)
        self.assertEqual(self.client.post("/settings", json={"response_style": "Shouty"}).status_code, 422)
        self.assertEqual(self.client.post("/settings", json={"voice_style": "Robotic"}).status_code, 422)

    def test_valid_settings_are_saved(self) -> None:
        response = self.client.post("/settings", json={"accent": "#112233", "response_style": "Concise"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(self.client.get("/settings").json()["accent"], "#112233")

    def test_music_status_reports_youtube_not_configured(self) -> None:
        body = self.client.get("/music/status").json()
        self.assertFalse(body["sources"]["youtube"])
        self.assertTrue(body["sources"]["audius"])

    def test_youtube_search_without_key_returns_clear_error(self) -> None:
        response = self.client.get("/music/search", params={"q": "anything", "source": "youtube"})
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json()["detail"]["code"], "NOT_CONFIGURED")

    def test_music_search_rejects_unknown_source(self) -> None:
        self.assertEqual(self.client.get("/music/search", params={"q": "abc", "source": "spotify"}).status_code, 422)

    def test_memory_can_be_deleted_over_http(self) -> None:
        self.service.store.remember("I prefer green tea", source="user")
        memory_id = self.service.store.search_memories("green", limit=1)[0].id
        self.assertTrue(self.client.delete(f"/memories/{memory_id}").json()["deleted"])
        self.assertFalse(self.client.delete(f"/memories/{memory_id}").json()["deleted"])


if __name__ == "__main__":
    unittest.main()


class VoiceStateTests(unittest.TestCase):
    def test_speaking_and_listening_flags_round_trip(self):
        from voice_state import VoiceState
        state = VoiceState()
        self.assertFalse(state.snapshot()["speaking"])
        state.set_speaking(True)
        self.assertTrue(state.snapshot()["speaking"])
        state.set_speaking(False, error="no voice installed")
        snapshot = state.snapshot()
        self.assertFalse(snapshot["speaking"])
        self.assertEqual(snapshot["last_error"], "no voice installed")
        state.set_listening(True)
        self.assertTrue(state.snapshot()["listening"])

    def test_voice_state_endpoint_reports_speaking(self):
        from fastapi.testclient import TestClient
        import arcana_service
        with TestClient(arcana_service.app) as client:
            arcana_service.voice_state.set_speaking(True)
            try:
                self.assertTrue(client.get("/voice/state").json()["speaking"])
            finally:
                arcana_service.voice_state.set_speaking(False)


class SetupMessageTests(unittest.TestCase):
    def setUp(self):
        import arcana_service
        self.service = arcana_service
        self._saved = dict(arcana_service.env_report)

    def tearDown(self):
        self.service.env_report = self._saved

    def test_missing_env_file_lists_where_to_create_it(self):
        self.service.env_report = {"checked": ["/a/.env", "/b/.env"], "found": []}
        message = self.service._gemini_setup_message()
        self.assertIn("No .env file was found", message)
        self.assertIn("/a/.env", message)
        self.assertIn("not .env.txt", message)

    def test_env_file_without_key_says_so(self):
        self.service.env_report = {"checked": ["/a/.env"], "found": ["/a/.env"]}
        self.assertIn("GEMINI_API_KEY is empty or missing", self.service._gemini_setup_message())


class ThemeSettingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import os
        from fastapi.testclient import TestClient
        cls._dir = tempfile.TemporaryDirectory()
        os.environ["ARCANA_DATA_DIR"] = cls._dir.name
        os.environ.pop("GEMINI_API_KEY", None)
        import arcana_service
        cls.client = TestClient(arcana_service.app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls._dir.cleanup()

    def test_preset_and_overrides_are_saved(self):
        response = self.client.post("/settings", json={
            "theme_preset": "retro", "theme_overrides": {"text": "#ffcc00", "line": "#ff0000"}})
        self.assertEqual(response.status_code, 200)
        saved = self.client.get("/settings").json()
        self.assertEqual(saved["theme_preset"], "retro")
        self.assertEqual(saved["theme_overrides"]["text"], "#ffcc00")

    def test_unknown_preset_is_rejected(self):
        self.assertEqual(self.client.post("/settings", json={"theme_preset": "neon"}).status_code, 422)

    def test_unknown_token_is_rejected(self):
        self.assertEqual(self.client.post("/settings", json={"theme_overrides": {"javascript": "#fff"}}).status_code, 422)

    def test_invalid_colour_is_rejected(self):
        self.assertEqual(self.client.post("/settings", json={"theme_overrides": {"text": "red; background:url(x)"}}).status_code, 422)
        self.assertEqual(self.client.post("/settings", json={"theme_overrides": {"text": "#fff"}}).status_code, 422)


class MemorySearchEditTests(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.store = MemoryStore(str(Path(self._dir.name) / "jarvis.db"))
        for text in ["I like green tea", "My sister is called Priya", "I prefer dark mode"]:
            self.store.remember(text, source="user")

    def tearDown(self):
        self.store.close()
        self._dir.cleanup()

    def texts(self, query):
        return [m.content for m in self.store.search_memories(query, 20)]

    def test_empty_query_returns_all(self):
        self.assertEqual(len(self.texts("")), 3)

    def test_short_words_still_match_by_phrase(self):
        self.assertIn("I like green tea", self.texts("tea"))

    def test_phrase_match_ranks_first(self):
        self.store.remember("green tea is my favourite", source="user")
        self.assertEqual(self.texts("green tea")[0], "green tea is my favourite")

    def test_word_search_is_case_insensitive(self):
        self.assertIn("My sister is called Priya", self.texts("PRIYA"))

    def test_update_changes_text_and_keeps_id(self):
        memory_id = self.store.search_memories("tea", 1)[0].id
        self.assertTrue(self.store.update_memory(memory_id, "I like jasmine tea"))
        self.assertEqual(self.texts("jasmine"), ["I like jasmine tea"])

    def test_update_to_duplicate_text_raises(self):
        import sqlite3
        memory_id = self.store.search_memories("tea", 1)[0].id
        with self.assertRaises(sqlite3.IntegrityError):
            self.store.update_memory(memory_id, "I prefer dark mode")

    def test_update_missing_memory_returns_false(self):
        self.assertFalse(self.store.update_memory(9999, "anything"))


class MemoryEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import os
        from fastapi.testclient import TestClient
        cls._dir = tempfile.TemporaryDirectory()
        os.environ["ARCANA_DATA_DIR"] = cls._dir.name
        os.environ.pop("GEMINI_API_KEY", None)
        import arcana_service
        cls.service = arcana_service
        cls.client = TestClient(arcana_service.app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls._dir.cleanup()

    def test_search_endpoint_filters(self):
        self.service.store.remember("Lives in Bengaluru", source="user")
        items = self.client.get("/memories", params={"q": "bengaluru"}).json()
        self.assertEqual([item["text"] for item in items], ["Lives in Bengaluru"])
        self.assertIn("created_at", items[0])

    def test_patch_updates_memory(self):
        self.service.store.remember("Drinks coffee", source="user")
        memory_id = self.service.store.search_memories("coffee", 1)[0].id
        response = self.client.patch(f"/memories/{memory_id}", json={"text": "  Drinks   tea now  "})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["text"], "Drinks tea now")

    def test_patch_duplicate_is_409(self):
        self.service.store.remember("Unique fact A", source="user")
        self.service.store.remember("Unique fact B", source="user")
        memory_id = self.service.store.search_memories("fact B", 1)[0].id
        self.assertEqual(self.client.patch(f"/memories/{memory_id}", json={"text": "Unique fact A"}).status_code, 409)

    def test_patch_empty_or_too_long_is_rejected(self):
        self.service.store.remember("Some fact", source="user")
        memory_id = self.service.store.search_memories("Some fact", 1)[0].id
        self.assertEqual(self.client.patch(f"/memories/{memory_id}", json={"text": "   "}).status_code, 422)
        self.assertEqual(self.client.patch(f"/memories/{memory_id}", json={"text": "x" * 501}).status_code, 422)

    def test_patch_missing_is_404(self):
        self.assertEqual(self.client.patch("/memories/999999", json={"text": "hello"}).status_code, 404)
