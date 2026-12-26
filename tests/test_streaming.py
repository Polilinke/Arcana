import json
import tempfile
import unittest
from pathlib import Path

from brain.assistant import Jarvis
from memory.store import MemoryStore


class StreamProvider:
    def __init__(self, pieces=("Hel", "lo ", "there"), fail=False):
        self.pieces = list(pieces)
        self.fail = fail
        self.prompts = []

    def stream_reply(self, message, history, memories):
        self.prompts.append(history)
        for piece in self.pieces:
            yield piece
        if self.fail:
            raise RuntimeError("network down")

    def reply(self, message, history, memories):
        return "".join(self.pieces)


class StreamTests(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.store = MemoryStore(str(Path(self._dir.name) / "jarvis.db"))
        self.chat = self.store.create_conversation()

    def tearDown(self):
        self.store.close()
        self._dir.cleanup()

    def roles(self):
        return [(m["role"], m["content"]) for m in self.store.list_messages(self.chat)]

    def test_deltas_then_done_and_both_messages_saved(self):
        events = list(Jarvis(StreamProvider(), self.store).stream("hi", self.chat))
        deltas = [e["text"] for e in events if e["type"] == "delta"]
        self.assertEqual("".join(deltas), "Hello there")
        self.assertEqual(events[-1], {"type": "done", "reply": "Hello there", "should_exit": False})
        self.assertEqual(self.roles(), [("user", "hi"), ("assistant", "Hello there")])

    def test_failed_stream_reports_error_and_keeps_the_question(self):
        events = list(Jarvis(StreamProvider(fail=True), self.store).stream("question", self.chat))
        self.assertEqual(events[-1]["type"], "error")
        self.assertEqual(self.roles(), [("user", "question")])

    def test_regenerate_replaces_the_answer_without_repeating_the_question(self):
        assistant = Jarvis(StreamProvider(), self.store)
        list(assistant.stream("ask once", self.chat))
        old_answer = self.store.list_messages(self.chat)[1]["id"]
        self.store.truncate_from(self.chat, old_answer)  # what the endpoint does before regenerating
        list(assistant.stream("ask once", self.chat, save_user=False))
        self.assertEqual(self.roles(), [("user", "ask once"), ("assistant", "Hello there")])

    def test_regenerate_prompt_excludes_the_message_being_answered(self):
        provider = StreamProvider()
        assistant = Jarvis(provider, self.store)
        self.store.add_message("user", "only question", self.chat)
        list(assistant.stream("only question", self.chat, save_user=False))
        self.assertEqual(provider.prompts[-1], [])

    def test_prompt_contains_earlier_turns_but_not_the_current_one(self):
        provider = StreamProvider()
        assistant = Jarvis(provider, self.store)
        list(assistant.stream("first", self.chat))
        list(assistant.stream("second", self.chat))
        self.assertEqual(provider.prompts[-1], [("user", "first"), ("assistant", "Hello there")])

    def test_commands_stream_as_a_single_done_event(self):
        events = list(Jarvis(StreamProvider(), self.store).stream("/help", self.chat))
        self.assertEqual([e["type"] for e in events], ["done"])


class TruncateTests(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.store = MemoryStore(str(Path(self._dir.name) / "jarvis.db"))
        self.chat = self.store.create_conversation()
        self.store.add_message("user", "one", self.chat)
        self.store.add_message("assistant", "answer one", self.chat)
        self.store.add_message("user", "two", self.chat)
        self.store.add_message("assistant", "answer two", self.chat)

    def tearDown(self):
        self.store.close()
        self._dir.cleanup()

    def test_truncate_removes_message_and_everything_after(self):
        second_user = self.store.list_messages(self.chat)[2]["id"]
        self.assertTrue(self.store.truncate_from(self.chat, second_user))
        self.assertEqual([m["content"] for m in self.store.list_messages(self.chat)], ["one", "answer one"])

    def test_truncate_unknown_message_is_refused(self):
        self.assertFalse(self.store.truncate_from(self.chat, 99999))

    def test_last_user_message(self):
        self.assertEqual(self.store.last_user_message(self.chat), "two")


class StreamEndpointTests(unittest.TestCase):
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

    def test_stream_endpoint_sends_delta_and_done_events(self):
        original = self.service.assistant
        self.service.assistant = Jarvis(StreamProvider(), self.service.store)
        try:
            response = self.client.post("/chat/stream", json={"text": "hello"})
            self.assertEqual(response.status_code, 200)
            self.assertTrue(response.headers["content-type"].startswith("text/event-stream"))
            events = [json.loads(line[6:]) for line in response.text.split("\n\n") if line.startswith("data: ")]
            self.assertEqual(events[0]["type"], "delta")
            self.assertEqual(events[-1]["type"], "done")
            self.assertEqual(events[-1]["reply"], "Hello there")
            self.assertIn("conversation_id", events[-1])
        finally:
            self.service.assistant = original

    def test_regenerate_without_a_user_message_is_refused(self):
        original = self.service.assistant
        self.service.assistant = Jarvis(StreamProvider(), self.service.store)
        try:
            empty_chat = self.service.store.create_conversation("empty")
            self.assertEqual(self.client.post("/chat/stream", json={"regenerate": True, "conversation_id": empty_chat}).status_code, 400)
        finally:
            self.service.assistant = original

    def test_messages_endpoint_returns_ids(self):
        chat = self.service.store.create_conversation("ids")
        self.service.store.add_message("user", "with id", chat)
        rows = self.client.get(f"/conversations/{chat}/messages").json()
        self.assertIn("id", rows[0])
        self.assertEqual(rows[0]["text"], "with id")

    def test_edit_truncates_then_streams_the_new_text(self):
        original = self.service.assistant
        self.service.assistant = Jarvis(StreamProvider(), self.service.store)
        try:
            chat = self.service.store.create_conversation("edit")
            self.service.store.add_message("user", "old question", chat)
            self.service.store.add_message("assistant", "old answer", chat)
            user_id = self.service.store.list_messages(chat)[0]["id"]
            response = self.client.post("/chat/stream", json={"text": "new question", "conversation_id": chat, "truncate_from": user_id})
            self.assertEqual(response.status_code, 200)
            contents = [m["content"] for m in self.service.store.list_messages(chat)]
            self.assertEqual(contents, ["new question", "Hello there"])
        finally:
            self.service.assistant = original
