import tempfile
import time
import unittest
import zipfile
from pathlib import Path

from providers.speech_input import MODEL_NAME, extract_model_archive, transcribe_pcm
from providers.speech_output import (
    SPEAK_SCRIPT, SpeechOutput, choose_voice, clamp, parse_voice_list,
)
from providers.voice_diagnostics import run_diagnostics
from voice_state import VoiceState

VOICES = [
    {"name": "Zira", "culture": "en-US", "gender": "Female"},
    {"name": "Hazel", "culture": "en-GB", "gender": "Female"},
    {"name": "George", "culture": "en-GB", "gender": "Male"},
    {"name": "Pavel", "culture": "ru-RU", "gender": "Male"},
]


class FakeRunner:
    """Stands in for PowerShell. Each call records its command and returns a scripted exit code."""

    def __init__(self, codes=None, delay=0.0):
        self.calls = []
        self.codes = list(codes or [])
        self.delay = delay

    def __call__(self, command, timeout, cancel):
        self.calls.append((command, timeout))
        deadline = time.monotonic() + self.delay
        while time.monotonic() < deadline:
            if cancel.is_set():
                return -1, ""
            time.sleep(0.01)
        return (self.codes.pop(0) if self.codes else 0), ""


class ChoiceTests(unittest.TestCase):
    def test_picks_matching_language_and_gender(self):
        self.assertEqual(choose_voice("British Male", VOICES), "George")
        self.assertEqual(choose_voice("Russian Male", VOICES), "Pavel")

    def test_no_match_returns_empty_not_a_wrong_voice(self):
        self.assertEqual(choose_voice("Russian Male", VOICES[:3]), "")

    def test_parses_powershell_json_including_single_object(self):
        self.assertEqual(parse_voice_list('{"name":"George","culture":"en-GB","gender":"Male"}')[0]["name"], "George")
        self.assertEqual(parse_voice_list("not json"), [])
        self.assertEqual(parse_voice_list(""), [])

    def test_clamp(self):
        self.assertEqual(clamp(99, -10, 10), 10)
        self.assertEqual(clamp(-99, -10, 10), -10)


class SpeechOutputTests(unittest.TestCase):
    def setUp(self):
        self._dir = tempfile.TemporaryDirectory()
        self.workdir = Path(self._dir.name) / "voice"
        self.state = VoiceState()

    def tearDown(self):
        self._dir.cleanup()

    def make(self, runner):
        return SpeechOutput(self.state, self.workdir, runner=runner, query_voices=lambda: VOICES)

    def test_success_sets_and_clears_speaking_state(self):
        output = self.make(FakeRunner())
        error = output.speak_blocking("Hello there", "George")
        self.assertEqual(error, "")
        self.assertFalse(self.state.snapshot()["speaking"])
        self.assertEqual(self.state.snapshot()["last_error"], "")

    def test_text_goes_to_a_file_not_the_command_line(self):
        long_text = "Hello. " * 5000
        runner = FakeRunner()
        self.make(runner).speak_blocking(long_text, "George")
        command = runner.calls[0][0]
        self.assertNotIn(long_text[:50], " ".join(command))
        self.assertIn("-File", command)
        self.assertEqual(list(self.workdir.glob("utterance-*.txt")), [], "temporary text file must be removed")

    def test_voice_not_found_is_reported_clearly(self):
        error = self.make(FakeRunner(codes=[3])).speak_blocking("Hi", "Nobody")
        self.assertIn("couldn't select the voice 'Nobody'", error)
        self.assertEqual(self.state.snapshot()["last_error"], error)

    def test_script_is_written_to_disk(self):
        self.make(FakeRunner()).speak_blocking("Hi", "George")
        self.assertEqual((self.workdir / "speak_text.ps1").read_text(encoding="utf-8"), SPEAK_SCRIPT)

    def test_speaking_state_tracks_synthesis_start_and_completion_events(self):
        def event_runner(command, timeout, cancel):
            state_path = Path(command[command.index("-StatePath") + 1])
            state_path.write_text("speaking", encoding="utf-8")
            deadline = time.monotonic() + 2
            while not self.state.snapshot()["speaking"] and time.monotonic() < deadline:
                time.sleep(0.01)
            self.assertTrue(self.state.snapshot()["speaking"])
            self.assertEqual(self.state.snapshot()["speech_phase"], "speaking")
            state_path.write_text("completed", encoding="utf-8")
            deadline = time.monotonic() + 2
            while self.state.snapshot()["speech_phase"] != "idle" and time.monotonic() < deadline:
                time.sleep(0.01)
            return 0, ""

        self.assertEqual(self.make(event_runner).speak_blocking("Hello", "George"), "")
        self.assertFalse(self.state.snapshot()["speaking"])
        self.assertEqual(self.state.snapshot()["speech_phase"], "idle")

    def test_newer_reply_supersedes_the_current_one(self):
        runner = FakeRunner(delay=0.5)
        output = self.make(runner)
        first = output.enqueue("First long reply", "George")
        time.sleep(0.1)
        second = output.enqueue("Second reply", "George")
        self.assertTrue(first.done.wait(10))
        self.assertTrue(second.done.wait(10))
        self.assertEqual(first.error, "", "being replaced is not an error")
        self.assertEqual(second.error, "")
        self.assertEqual(len(runner.calls), 2, "both utterances reached PowerShell, one after the other")

    def test_queued_reply_is_dropped_when_a_newer_one_arrives(self):
        runner = FakeRunner(delay=0.3)
        output = self.make(runner)
        output.enqueue("one", "George")
        time.sleep(0.05)
        waiting = output.enqueue("two", "George")
        third = output.enqueue("three", "George")
        self.assertTrue(waiting.done.wait(5))
        self.assertTrue(third.done.wait(5))
        self.assertEqual(len([c for c in runner.calls]), 2, "the middle reply must never be played")

    def test_stop_cuts_speech_off(self):
        runner = FakeRunner(delay=5)
        output = self.make(runner)
        item = output.enqueue("long", "George")
        time.sleep(0.1)
        output.stop()
        self.assertTrue(item.done.wait(5))
        self.assertFalse(self.state.snapshot()["speaking"])

    def test_missing_powershell_gives_a_plain_message(self):
        def missing(command, timeout, cancel):
            raise FileNotFoundError(command[0])
        error = self.make(missing).speak_blocking("Hi", "George")
        self.assertIn("PowerShell isn't available", error)

    def test_voice_lookup_is_cached_until_refreshed(self):
        calls = []
        output = SpeechOutput(self.state, self.workdir, runner=FakeRunner(),
                              query_voices=lambda: calls.append(1) or VOICES)
        output.installed_voices()
        output.installed_voices()
        self.assertEqual(len(calls), 1)
        output.installed_voices(refresh=True)
        self.assertEqual(len(calls), 2)


class SpeechInputTests(unittest.TestCase):
    def test_transcribe_uses_decoder_result(self):
        class FakeDecoder:
            def __init__(self, model, rate):
                self.model, self.rate, self.audio = model, rate, b""
            def AcceptWaveform(self, pcm):
                self.audio = pcm
            def FinalResult(self):
                return '{"text": " open the window "}'
        self.assertEqual(transcribe_pcm(b"\x00\x01", model="m", decoder_factory=FakeDecoder), "open the window")

    def test_empty_transcription_is_empty_string(self):
        class Silent:
            def __init__(self, *_): pass
            def AcceptWaveform(self, _): pass
            def FinalResult(self): return '{"text": ""}'
        self.assertEqual(transcribe_pcm(b"", model="m", decoder_factory=Silent), "")

    def test_unsafe_archive_path_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "bad.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr("../escape.txt", "x")
            staging = Path(directory) / "staging"
            staging.mkdir()
            with self.assertRaises(RuntimeError) as caught:
                extract_model_archive(archive, staging)
            self.assertIn("unsafe path", str(caught.exception))

    def test_oversized_archive_is_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "big.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr(f"{MODEL_NAME}/conf/model.conf", "x" * 1000)
            staging = Path(directory) / "staging"
            staging.mkdir()
            with self.assertRaises(RuntimeError):
                extract_model_archive(archive, staging, limit=10)

    def test_valid_model_archive_extracts(self):
        with tempfile.TemporaryDirectory() as directory:
            archive = Path(directory) / "ok.zip"
            with zipfile.ZipFile(archive, "w") as zf:
                zf.writestr(f"{MODEL_NAME}/conf/model.conf", "x")
            staging = Path(directory) / "staging"
            staging.mkdir()
            self.assertTrue((extract_model_archive(archive, staging) / "conf").is_dir())


class DiagnosticsTests(unittest.TestCase):
    def checks_by_name(self, **overrides):
        options = dict(
            profile="British Male", voices=VOICES, data_dir=Path(tempfile.mkdtemp()),
            module_available=lambda name: True, microphones=lambda: ["Mic"],
            platform="win32", which=lambda name: "C:/powershell.exe",
        )
        options.update(overrides)
        return {c["name"]: c for c in run_diagnostics(**options)}

    def test_everything_ready(self):
        checks = self.checks_by_name()
        self.assertTrue(all(c["ok"] for c in checks.values() if c["name"] != "Offline speech model"))

    def test_missing_voice_points_at_the_fix(self):
        checks = self.checks_by_name(voices=VOICES[:2])
        self.assertFalse(checks["Voice for British Male"]["ok"])
        self.assertIn("Windows Settings", checks["Voice for British Male"]["detail"])

    def test_missing_packages_and_mic_are_reported(self):
        checks = self.checks_by_name(module_available=lambda name: False)
        self.assertFalse(checks["Speech input packages"]["ok"])
        self.assertFalse(checks["Microphone"]["ok"])

    def test_non_windows_and_no_powershell(self):
        checks = self.checks_by_name(platform="linux", which=lambda name: None)
        self.assertFalse(checks["Windows"]["ok"])
        self.assertFalse(checks["PowerShell"]["ok"])

    def test_microphone_query_failure_does_not_crash(self):
        def broken():
            raise OSError("no audio driver")
        checks = self.checks_by_name(microphones=broken)
        self.assertFalse(checks["Microphone"]["ok"])
        self.assertIn("no audio driver", checks["Microphone"]["detail"])


if __name__ == "__main__":
    unittest.main()


class VoiceEndpointTests(unittest.TestCase):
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

    def test_diagnostics_returns_named_checks(self):
        body = self.client.get("/voice/diagnostics", params={"profile": "British Male"}).json()
        names = [c["name"] for c in body["checks"]]
        self.assertIn("Voice for British Male", names)
        self.assertIn("Offline speech model", names)
        self.assertTrue(all({"name", "ok", "detail"} <= set(c) for c in body["checks"]))

    def test_diagnostics_rejects_unknown_profile(self):
        self.assertEqual(self.client.get("/voice/diagnostics", params={"profile": "Pirate"}).status_code, 422)

    def test_stop_endpoint_responds(self):
        self.assertEqual(self.client.post("/voice/stop").json(), {"stopped": True})

    def test_reply_without_voice_reports_error_in_voice_state(self):
        self.service._speak_reply("Hello", "Russian Male", "Natural")
        state = self.client.get("/voice/state").json()
        self.assertFalse(state["speaking"])
        self.assertIn("Russian Male", state["last_error"] or "No")
