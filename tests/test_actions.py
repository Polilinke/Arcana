import unittest
from pathlib import Path

from actions.quick import PROPOSAL_LIFETIME, QuickActions


class Recorder:
    def __init__(self):
        self.commands = []
        self.timers = []

    def launch(self, command):
        self.commands.append(command)

    def schedule(self, seconds, callback):
        self.timers.append((seconds, callback))
        return object()


def make(platform="win32"):
    recorder = Recorder()
    done = []
    actions = QuickActions(launch=recorder.launch, schedule=recorder.schedule,
                           on_timer_done=done.append, platform=platform, downloads=Path("C:/Users/x/Downloads"))
    actions._open_folder = lambda path: recorder.commands.append(["folder", str(path)])
    return actions, recorder, done


class MatchingTests(unittest.TestCase):
    def test_recognised_phrases(self):
        self.assertEqual(QuickActions.match("Open Notes")[0], "open_notes")
        self.assertEqual(QuickActions.match("launch the calculator app")[0], "open_calculator")
        self.assertEqual(QuickActions.match("show my downloads folder")[0], "open_downloads")
        self.assertEqual(QuickActions.match("set a timer for 5 minutes"), ("set_timer", {"seconds": 300}))
        self.assertEqual(QuickActions.match("set a timer for 30 seconds"), ("set_timer", {"seconds": 30}))

    def test_ordinary_chat_is_not_an_action(self):
        self.assertIsNone(QuickActions.match("what is the capital of France"))
        self.assertIsNone(QuickActions.match("open notes and delete everything"))

    def test_injection_attempts_do_not_match(self):
        self.assertIsNone(QuickActions.match("open notes && del C:\\important"))
        self.assertIsNone(QuickActions.match("open ../../windows/system32/cmd.exe"))

    def test_timer_bounds(self):
        self.assertEqual(QuickActions.match("set a timer for 0 seconds")[0], "set_timer_invalid")
        self.assertEqual(QuickActions.match("set a timer for 25 hours")[0], "set_timer_invalid")


class ProposalTests(unittest.TestCase):
    def test_proposal_does_not_run_anything(self):
        actions, recorder, _ = make()
        proposal = actions.propose("open notes")
        self.assertTrue(proposal["matched"])
        self.assertEqual(recorder.commands, [])

    def test_confirm_runs_exactly_once(self):
        actions, recorder, _ = make()
        proposal = actions.propose("open calculator")
        self.assertEqual(actions.confirm(proposal["id"]), "Opened Calculator.")
        self.assertEqual(recorder.commands, [["calc.exe"]])
        with self.assertRaises(ValueError):
            actions.confirm(proposal["id"])

    def test_cancel_prevents_running(self):
        actions, recorder, _ = make()
        proposal = actions.propose("open notes")
        self.assertTrue(actions.cancel(proposal["id"]))
        with self.assertRaises(ValueError):
            actions.confirm(proposal["id"])
        self.assertEqual(recorder.commands, [])

    def test_expired_proposal_is_refused(self):
        actions, recorder, _ = make()
        proposal = actions.propose("open notes")
        pending = actions._pending[proposal["id"]]
        pending.created -= PROPOSAL_LIFETIME + 1
        with self.assertRaises(ValueError):
            actions.confirm(proposal["id"])
        self.assertEqual(recorder.commands, [])

    def test_unknown_or_invented_ids_are_refused(self):
        actions, recorder, _ = make()
        with self.assertRaises(ValueError):
            actions.confirm("made-up-id")
        self.assertEqual(recorder.commands, [])

    def test_non_windows_refuses_cleanly(self):
        actions, recorder, _ = make(platform="linux")
        proposal = actions.propose("open notes")
        with self.assertRaises(ValueError) as caught:
            actions.confirm(proposal["id"])
        self.assertIn("Windows", str(caught.exception))
        self.assertEqual(recorder.commands, [])

    def test_downloads_opens_the_folder(self):
        actions, recorder, _ = make()
        proposal = actions.propose("open downloads")
        actions.confirm(proposal["id"])
        self.assertEqual(recorder.commands, [["folder", str(Path("C:/Users/x/Downloads"))]])

    def test_ordinary_text_returns_none(self):
        actions, _, _ = make()
        self.assertIsNone(actions.propose("tell me a joke"))


class TimerTests(unittest.TestCase):
    def test_timer_schedules_and_speaks_when_done(self):
        actions, recorder, done = make()
        proposal = actions.propose("set a timer for 2 minutes")
        message = actions.confirm(proposal["id"])
        self.assertIn("120 seconds", message)
        seconds, callback = recorder.timers[0]
        self.assertEqual(seconds, 120)
        callback()
        self.assertEqual(done, ["Your timer is done."])


if __name__ == "__main__":
    unittest.main()


class ActionEndpointTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import os, tempfile
        from fastapi.testclient import TestClient
        cls._dir = tempfile.TemporaryDirectory()
        os.environ["ARCANA_DATA_DIR"] = cls._dir.name
        import arcana_service
        cls.service = arcana_service
        cls.client = TestClient(arcana_service.app)
        cls.client.__enter__()

    @classmethod
    def tearDownClass(cls):
        cls.client.__exit__(None, None, None)
        cls._dir.cleanup()

    def test_propose_then_cancel(self):
        body = self.client.post("/actions/propose", json={"text": "open notes"}).json()
        self.assertTrue(body["matched"])
        self.assertTrue(self.client.post(f"/actions/{body['id']}/cancel").json()["cancelled"])

    def test_ordinary_message_is_not_matched(self):
        self.assertFalse(self.client.post("/actions/propose", json={"text": "hello there"}).json()["matched"])

    def test_confirm_unknown_id_is_409(self):
        self.assertEqual(self.client.post("/actions/not-real/confirm").status_code, 409)
