import json
import unittest

from providers.wake_word import WAKE_GRAMMAR, is_wake_candidate, transcribe_wake_phrase


class FakeRecognizer:
    def __init__(self, model, rate, grammar):
        self.grammar = grammar
        self.pcm = b""

    def AcceptWaveform(self, pcm):
        self.pcm = pcm

    def FinalResult(self):
        return json.dumps({"text": "hey arcana [unk]" if self.pcm == b"candidate" else "hello there"})


class WakeWordTests(unittest.TestCase):
    def test_grammar_contains_only_wake_phrases_and_unknown_tail(self):
        phrases = json.loads(WAKE_GRAMMAR)
        self.assertEqual(phrases, ["arcana", "hey arcana", "[unk]"])

    def test_matches_only_at_the_start_of_a_transcript(self):
        self.assertTrue(is_wake_candidate("Arcana"))
        self.assertTrue(is_wake_candidate("Hey Arcana, open settings"))
        self.assertFalse(is_wake_candidate("I heard Arcana yesterday"))
        self.assertFalse(is_wake_candidate("hello there"))

    def test_two_pass_confirmation_returns_full_command(self):
        full = lambda pcm, model: "hey arcana open settings"
        result = transcribe_wake_phrase(
            b"candidate", object(), recognizer_factory=FakeRecognizer, full_transcriber=full
        )
        self.assertEqual(result, "hey arcana open settings")

    def test_rejects_when_full_model_disagrees(self):
        full = lambda pcm, model: "hello there"
        result = transcribe_wake_phrase(
            b"candidate", object(), recognizer_factory=FakeRecognizer, full_transcriber=full
        )
        self.assertEqual(result, "")

    def test_does_not_run_full_decode_without_grammar_candidate(self):
        calls = []
        def full(pcm, model):
            calls.append(True)
            return "arcana"
        result = transcribe_wake_phrase(
            b"not-candidate", object(), recognizer_factory=FakeRecognizer, full_transcriber=full
        )
        self.assertEqual(result, "")
        self.assertEqual(calls, [])


if __name__ == "__main__":
    unittest.main()
