from intelligence.action_engine import understand


def test_volume_status_intent():
    intent = understand("what is my volume?")
    assert intent is not None
    assert intent.kind == "status"
    assert intent.params == {"target": "volume"}


def test_volume_change_is_bounded():
    intent = understand("set volume to 35%")
    assert intent is not None
    assert intent.kind == "system_action"
    assert intent.params == {"action": "set_volume", "percent": 35}


def test_out_of_range_volume_is_rejected():
    intent = understand("set volume to 140")
    assert intent is not None
    assert intent.kind == "invalid"


def test_mute_and_unmute_are_distinct():
    assert understand("mute my laptop").params["muted"] is True
    assert understand("unmute").params["muted"] is False


def test_brightness_intent():
    intent = understand("set brightness to 60")
    assert intent is not None
    assert intent.params == {"action": "set_brightness", "percent": 60}


def test_file_search_intent():
    intent = understand("find my biology notes")
    assert intent is not None
    assert intent.kind == "file_search"
    assert intent.params["query"] == "biology notes"


def test_app_launch_intent():
    intent = understand("open chrome")
    assert intent is not None
    assert intent.kind == "launch_app"
    assert intent.params["query"] == "chrome"


def test_unknown_text_is_not_an_action():
    assert understand("tell me about black holes") is None


def test_oversized_text_is_not_an_action():
    assert understand("open " + "x" * 400) is None


import pytest

@pytest.mark.parametrize(("phrase", "action"), [
    ("open wifi settings", "open_wifi_settings"),
    ("show bluetooth settings", "open_bluetooth_settings"),
    ("manage notifications", "open_notification_settings"),
    ("open battery settings", "open_battery_settings"),
])
def test_windows_settings_navigation_intents(phrase, action):
    intent = understand(phrase)
    assert intent is not None
    assert intent.kind == "system_action"
    assert intent.params["action"] == action
