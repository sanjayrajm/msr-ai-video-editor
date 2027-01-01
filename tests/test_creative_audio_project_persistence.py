from types import SimpleNamespace

import pytest

from creative.audio.project import AudioProject, AudioTrack
from creative.audio.sfx import SFXPlacement
from project.creative_settings import (
    capture_audio_studio_settings,
    restore_audio_studio_settings,
)


class ValueControl:
    def __init__(self, value=0.0):
        self.current = value

    def value(self):
        return self.current

    def setValue(self, value):
        self.current = value


def make_panel():
    panel = SimpleNamespace(
        project=AudioProject(
            "audio-1",
            "Sound Design",
            30000,
            1001,
            placements=[SFXPlacement("whoosh", 90, 45, -4.0, 5, 10)],
            tracks=[AudioTrack("voice-1", "Voice", "/media/voice.wav", 12, -2.0)],
            master_gain_db=-1.5,
            target_loudness_lufs=-14.0,
            true_peak_db=-1.0,
        ),
        master_gain=ValueControl(-1.5),
        lufs=ValueControl(-14.0),
        true_peak=ValueControl(-1.0),
        refresh_count=0,
    )
    panel.refresh_placements = lambda: setattr(panel, "refresh_count", panel.refresh_count + 1)
    return panel


def test_audio_studio_settings_capture_and_restore_round_trip():
    source = make_panel()
    payload = capture_audio_studio_settings(source)

    restored = make_panel()
    restored.project = AudioProject("old", "Old project", 24)
    restored.master_gain.setValue(0)
    restored.lufs.setValue(-16)
    restored.true_peak.setValue(-1.5)

    restore_audio_studio_settings(restored, payload)

    assert restored.project == source.project
    assert restored.master_gain.value() == -1.5
    assert restored.lufs.value() == -14.0
    assert restored.true_peak.value() == -1.0
    assert restored.refresh_count == 1


def test_audio_studio_restore_without_data_does_not_mutate_panel():
    panel = make_panel()
    original = panel.project

    restore_audio_studio_settings(panel, None)
    restore_audio_studio_settings(panel, {})

    assert panel.project is original
    assert panel.refresh_count == 0


def test_audio_studio_restore_rejects_invalid_track_data():
    panel = make_panel()
    payload = capture_audio_studio_settings(panel)
    payload["tracks"] = [{"track_id": "", "name": "Invalid", "source_path": ""}]

    with pytest.raises(ValueError, match="required"):
        restore_audio_studio_settings(panel, payload)


def test_audio_studio_restore_rejects_invalid_mastering_settings():
    panel = make_panel()
    payload = capture_audio_studio_settings(panel)
    payload["target_loudness_lufs"] = -99

    with pytest.raises(ValueError, match="loudness"):
        restore_audio_studio_settings(panel, payload)
