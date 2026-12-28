from pathlib import Path
import json

import pytest

from project.model import Project


def test_creative_settings_round_trip(tmp_path: Path):
    path = tmp_path / "creative.msrproj"
    project = Project.create("Creative", 30, 1, 1920, 1080)
    project.creative_settings = {
        "version": 1,
        "color_audio": {"exposure": 1.25, "gain": -3.0},
        "effects_transitions": {"effects": ["grayscale"], "transition_frames": 24},
        "audio_crossfade": {"first_source": "first.wav", "second_source": "second.wav"},
        "subtitles_titles": {"cues": [], "titles": []},
        "thumbnail": {"text": "Launch"},
    }

    project.save(path)
    loaded = Project.load(path)

    assert loaded.creative_settings == project.creative_settings
    assert json.loads(path.read_text(encoding="utf-8"))["creative_settings"]["version"] == 1


def test_legacy_project_without_creative_settings_loads(tmp_path: Path):
    path = tmp_path / "legacy.msrproj"
    project = Project.create("Legacy")
    payload = project.to_dict()
    payload.pop("creative_settings")
    path.write_text(json.dumps(payload), encoding="utf-8")

    loaded = Project.load(path)

    assert loaded.name == "Legacy"
    assert loaded.creative_settings == {}


def test_invalid_creative_settings_manifest_is_rejected(tmp_path: Path):
    path = tmp_path / "invalid.msrproj"
    payload = Project.create("Invalid").to_dict()
    payload["creative_settings"] = []
    path.write_text(json.dumps(payload), encoding="utf-8")

    with pytest.raises(ValueError, match="invalid Creative Studio settings"):
        Project.load(path)
