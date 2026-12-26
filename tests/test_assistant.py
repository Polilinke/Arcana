import tempfile
import unittest
from pathlib import Path

from brain.assistant import Jarvis
from memory.store import MemoryStore


class StubProvider:
    def reply(self, message, history, memories) -> str:
        return "Hello"


class AssistantTests(unittest.TestCase):
    def test_auto_memory_only_saves_low_risk_preferences(self) -> None:
        self.assertEqual(Jarvis._facts_to_remember("I prefer concise answers."), ["I prefer concise answers"])
        self.assertEqual(Jarvis._facts_to_remember("I live in Bengaluru."), [])
        self.assertEqual(Jarvis._facts_to_remember("I am taking medication."), [])
        self.assertEqual(Jarvis._facts_to_remember("I like biology, what should I study?"), [])

    def test_context_budgets_keep_newest_history(self) -> None:
        history = [("user", "x" * 7000), ("assistant", "newest")]
        bounded = Jarvis._bounded_history(history)
        self.assertEqual(bounded[-1], ("assistant", "newest"))
        self.assertLessEqual(sum(len(text) for _, text in bounded), 10000)

    def test_memory_commands(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            store = MemoryStore(str(Path(directory) / "jarvis.db"))
            assistant = Jarvis(StubProvider(), store)
            try:
                reply, should_exit = assistant.respond("/remember I prefer tea")
                self.assertEqual(reply, "I'll remember that.")
                self.assertFalse(should_exit)

                reply, _ = assistant.respond("/memories tea")
                self.assertIn("I prefer tea", reply)

                memory_id = store.search_memories("tea", limit=10)[0].id
                reply, _ = assistant.respond(f"/forget {memory_id}")
                self.assertEqual(reply, "Forgot that memory.")
            finally:
                store.close()
