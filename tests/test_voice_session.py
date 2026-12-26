import unittest

from providers.voice_session import VoiceSession
from voice_state import VoiceState


class VoiceSessionTextTests(unittest.TestCase):
    def setUp(self):
        self.interruptions = 0

        def interrupt():
            self.interruptions += 1

        self.session = VoiceSession(VoiceState(), on_interrupt=interrupt)

    def events(self):
        return self.session.drain_events(32)

    def test_ignores_speech_until_wake_word(self):
        self.session.process_text("hello Arcana, are you there?")
        self.assertEqual(self.events(), [])
        self.assertFalse(self.session.status()["active"])

    def test_wake_word_starts_session_and_keeps_following_words(self):
        self.session.process_text("Hey Arcana, what time is it?")
        events = self.events()
        self.assertEqual([item["type"] for item in events], ["wake", "transcript"])
        self.assertEqual(events[1]["text"], "what time is it?")
        self.assertTrue(self.session.status()["active"])

    def test_wake_word_alone_starts_session(self):
        self.session.process_text("Arcana")
        self.assertEqual([item["type"] for item in self.events()], ["wake"])
        self.assertTrue(self.session.status()["active"])

    def test_stop_phrase_interrupts_speech(self):
        self.session.process_text("Arcana")
        self.session.drain_events()
        self.session.process_text("stop speaking")
        self.assertEqual(self.interruptions, 1)
        self.assertEqual([item["type"] for item in self.events()], ["interrupted"])
        self.assertTrue(self.session.status()["active"])

    def test_end_phrase_pauses_until_wake_word_again(self):
        self.session.process_text("Arcana")
        self.session.drain_events()
        self.session.process_text("end voice session")
        self.assertFalse(self.session.status()["active"])
        self.assertEqual([item["type"] for item in self.events()], ["session_end"])
        self.session.process_text("Arcana, hello again")
        self.assertTrue(self.session.status()["active"])

    def test_assistant_audio_is_ignored_during_speech(self):
        self.session.process_text("Arcana")
        self.session.drain_events()
        self.session.voice_state.set_speaking(True)
        self.session.process_text("This is the assistant speaking")
        self.assertEqual(self.events(), [])

    def test_unrelated_speech_is_not_sent_to_the_assistant(self):
        self.session.process_text("Arcana")
        self.session.drain_events()
        self.session.process_text("the weather is nice")
        self.assertEqual(self.events(), [{"type": "transcript", "text": "the weather is nice"}])


if __name__ == "__main__":
    unittest.main()
