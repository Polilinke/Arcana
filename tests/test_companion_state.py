"""Tests for expressive companion state and Windows TTS viseme mapping."""
from providers.speech_output import SAPI_VISEME_MAP, SPEAK_SCRIPT
from voice_state import VoiceState


def test_companion_emotions_are_validated_and_clamped():
    state = VoiceState()
    state.set_emotion("excited", 1.4)
    snapshot = state.snapshot()
    assert snapshot["emotion"] == "excited"
    assert snapshot["emotion_intensity"] == 1.0

    state.set_emotion("not-a-real-emotion", 0.9)
    assert state.snapshot()["emotion"] == "neutral"


def test_companion_gesture_sequence_only_advances_for_supported_gestures():
    state = VoiceState()
    state.set_gesture("wave")
    first = state.snapshot()
    assert first["gesture"] == "wave"
    assert first["gesture_sequence"] == 1

    state.set_gesture("run-arbitrary-animation")
    assert state.snapshot()["gesture_sequence"] == 1


def test_viseme_state_is_timed_and_returns_to_silence_after_speech():
    state = VoiceState()
    state.set_speaking(True)
    state.set_viseme("aa", 180)
    speaking = state.snapshot()
    assert speaking["speaking"] is True
    assert speaking["viseme"] == "aa"
    assert speaking["viseme_duration_ms"] == 180

    state.set_speaking(False)
    finished = state.snapshot()
    assert finished["speaking"] is False
    assert finished["viseme"] == "sil"
    assert finished["viseme_sequence"] > speaking["viseme_sequence"]


def test_sapi_viseme_map_covers_all_twenty_one_windows_shapes_plus_silence():
    assert set(SAPI_VISEME_MAP) == set(range(22))
    assert SAPI_VISEME_MAP[0] == "sil"
    assert SAPI_VISEME_MAP[21] == "PP"
    assert set(SAPI_VISEME_MAP.values()) <= {
        "sil", "PP", "FF", "TH", "DD", "kk", "CH", "SS", "nn",
        "RR", "aa", "E", "I", "O", "U",
    }


def test_windows_tts_script_emits_viseme_timing_events():
    assert "add_VisemeReached" in SPEAK_SCRIPT
    assert "$e.AudioPosition.TotalMilliseconds" in SPEAK_SCRIPT
    assert "$e.Duration.TotalMilliseconds" in SPEAK_SCRIPT



def test_companion_state_waits_for_changes_and_includes_thinking():
    state = VoiceState()
    initial = state.snapshot()
    assert initial["thinking"] is False
    assert state.wait_for_update(initial["version"], timeout=0.01) is None

    state.set_thinking(True)
    update = state.wait_for_update(initial["version"], timeout=0.01)
    assert update is not None
    version, snapshot = update
    assert version > initial["version"]
    assert snapshot["thinking"] is True


def test_companion_gesture_catalog_matches_character_pack_gestures():
    from voice_state import COMPANION_GESTURES

    assert {
        "wave", "wave-left", "raise-hand", "raise-hand-left", "point",
        "point-left", "cheer", "shrug", "ok", "ok-left", "ng",
        "thank-you", "nod", "shake", "bounce",
    } <= COMPANION_GESTURES


def test_companion_intensity_rejects_non_finite_values():
    state = VoiceState()
    state.set_emotion("happy", float("nan"))
    assert state.snapshot()["emotion_intensity"] == 0.9


def test_companion_snapshot_reports_gesture_and_viseme_age():
    state = VoiceState()
    state.set_gesture("wave-left")
    state.set_viseme("aa", 160)
    snapshot = state.snapshot()
    assert snapshot["gesture_age_ms"] < 1000
    assert snapshot["viseme_age_ms"] < 1000


def test_all_bundled_companion_emotions_are_accepted():
    from voice_state import COMPANION_EMOTIONS

    state = VoiceState()
    assert len(COMPANION_EMOTIONS) == 32
    for emotion in COMPANION_EMOTIONS:
        state.set_emotion(emotion, 0.85)
        assert state.snapshot()["emotion"] == emotion
