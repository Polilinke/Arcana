import tempfile
import time
import unittest
from pathlib import Path
from unittest.mock import patch

from windows import integration, system_controls


class WindowsIntegrationTests(unittest.TestCase):
    def test_app_discovery_is_empty_off_windows(self):
        with patch.object(integration, "IS_WINDOWS", False):
            self.assertEqual(integration.list_applications(), [])

    def test_actions_require_a_valid_one_time_confirmation(self):
        actions = integration.IntegrationActions()
        with patch.object(integration, "launch_application", return_value="Opened Editor.") as launch:
            proposal = actions.propose("launch_app", {"app_id": "a" * 32})
            self.assertEqual(actions.confirm(proposal["id"]), "Opened Editor.")
            launch.assert_called_once_with("a" * 32)
            with self.assertRaisesRegex(ValueError, "expired"):
                actions.confirm(proposal["id"])

    def test_cancelled_action_cannot_run(self):
        actions = integration.IntegrationActions()
        proposal = actions.propose("launch_app", {"app_id": "c" * 32})
        with patch.object(integration, "launch_application") as launch:
            self.assertTrue(actions.cancel(proposal["id"]))
            with self.assertRaisesRegex(ValueError, "expired"):
                actions.confirm(proposal["id"])
            launch.assert_not_called()

    def test_expired_action_cannot_run(self):
        actions = integration.IntegrationActions()
        proposal = actions.propose("launch_app", {"app_id": "b" * 32})
        actions._pending[proposal["id"]].created = time.monotonic() - 120
        with patch.object(integration, "launch_application") as launch:
            with self.assertRaisesRegex(ValueError, "expired"):
                actions.confirm(proposal["id"])
            launch.assert_not_called()

    def test_unknown_action_kind_is_rejected(self):
        with self.assertRaisesRegex(ValueError, "Unsupported"):
            integration.IntegrationActions().propose("shell", {"command": "whoami"})

    def test_file_search_matches_names_only_in_selected_roots(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "biology-notes.txt").write_text("secret contents are never searched", encoding="utf-8")
            (root / "maths.pdf").write_bytes(b"%PDF")
            with patch.object(integration, "_search_roots", return_value=[root]):
                rows = integration.search_files("biology")
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["name"], "biology-notes.txt")
            self.assertNotIn("contents", rows[0])

    def test_file_search_rejects_empty_query(self):
        with patch.object(integration, "_search_roots") as roots:
            self.assertEqual(integration.search_files("  "), [])
            roots.assert_not_called()

    def test_window_actions_are_allowlisted(self):
        with patch.object(integration, "IS_WINDOWS", True), patch.object(integration, "_windows_api") as api:
            with self.assertRaisesRegex(ValueError, "Unsupported"):
                integration.control_window(123, "close")
            api.assert_not_called()

    def test_clipboard_permission_starts_disabled(self):
        self.assertFalse(integration.IntegrationActions().clipboard_enabled)

    def test_folder_search_returns_openable_folder_results(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "biology-folder").mkdir()
            with patch.object(integration, "_search_roots", return_value=[root]):
                rows = integration.search_files("biology")
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["kind"], "folder")

    def test_system_action_uses_one_time_confirmation(self):
        actions = integration.IntegrationActions()
        with patch("windows.system_controls.perform_action", return_value="Audio settings updated.") as perform:
            proposal = actions.propose("system_action", {"action": "set_volume", "percent": 35})
            self.assertEqual(actions.confirm(proposal["id"]), "Audio settings updated.")
            perform.assert_called_once_with("set_volume", {"action": "set_volume", "percent": 35})

    def test_invalid_volume_is_rejected_before_device_access(self):
        with patch.object(system_controls, "IS_WINDOWS", True):
            with self.assertRaisesRegex(ValueError, "between 0 and 100"):
                system_controls.set_volume(percent=101)

    def test_invalid_brightness_is_rejected_before_device_access(self):
        with patch.object(system_controls, "IS_WINDOWS", True):
            with self.assertRaisesRegex(ValueError, "between 0 and 100"):
                system_controls.set_brightness(-1)

    def test_unknown_settings_page_is_rejected(self):
        with patch.object(system_controls, "IS_WINDOWS", True):
            with self.assertRaisesRegex(ValueError, "Unsupported"):
                system_controls.open_settings("arbitrary")

    def test_file_open_rejects_paths_outside_search_roots(self):
        with tempfile.TemporaryDirectory() as allowed, tempfile.TemporaryDirectory() as outside:
            candidate = Path(outside) / "private.txt"
            candidate.write_text("not opened", encoding="utf-8")
            with patch.object(system_controls, "IS_WINDOWS", True), patch.object(
                integration, "_search_roots", return_value=[Path(allowed)]
            ):
                with self.assertRaisesRegex(ValueError, "outside"):
                    system_controls.open_search_result(str(candidate))


if __name__ == "__main__":
    unittest.main()
