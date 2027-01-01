from pathlib import Path
from unittest.mock import patch

import pytest

from creative.effects.models import EffectInstance, EffectParameter
from creative.render.effects_transitions import (
    build_effect_filter, render_transition, render_with_effects,
)
from creative.render.ffmpeg import CreativeRenderError
from creative.transitions.models import Transition, TransitionType


def effect(kind, **values):
    return EffectInstance("fx", kind, {
        key: EffectParameter(key, value) for key, value in values.items()
    })


def test_effect_filter_compiles_allowlisted_ordered_stack():
    chain = build_effect_filter([
        effect("grayscale"),
        effect("blur", sigma=2.5),
        effect("brightness_contrast", brightness=0.1, contrast=1.2),
    ])
    assert chain == "hue=s=0,gblur=sigma=2.5,eq=brightness=0.1:contrast=1.2"


def test_effect_filter_rejects_unknown_type_and_injection():
    with pytest.raises(CreativeRenderError, match="Unsupported effect"):
        build_effect_filter([effect("movie", filename="bad")])
    with pytest.raises(CreativeRenderError, match="Unknown parameters"):
        build_effect_filter([effect("blur", sigma=2, expression=";quit")])
    with pytest.raises(CreativeRenderError, match="finite"):
        build_effect_filter([effect("blur", sigma=float("nan"))])


def test_disabled_effects_are_skipped():
    disabled = EffectInstance("off", "blur", {"sigma": EffectParameter("sigma", 2)}, enabled=False)
    assert build_effect_filter([disabled]) == ""


def test_render_effects_uses_filter_and_preserves_source(tmp_path):
    source = tmp_path / "input.mp4"
    source.write_bytes(b"source")
    target = tmp_path / "output.mp4"
    captured = {}

    class Process:
        returncode = 0
        def __init__(self, args, **kwargs):
            captured["args"] = args
            Path(args[-1]).write_bytes(b"rendered")
        def poll(self):
            return 0

    with patch("creative.render.ffmpeg.subprocess.Popen", Process):
        render_with_effects(source, target, [effect("grayscale")], ffmpeg="ffmpeg")
    assert "hue=s=0" in captured["args"]
    assert source.read_bytes() == b"source"
    assert target.read_bytes() == b"rendered"


@pytest.mark.parametrize("transition,expected", [
    (Transition(TransitionType.CUT), "concat=n=2:v=1:a=0"),
    (Transition(TransitionType.DISSOLVE, 30), "transition=fade"),
    (Transition(TransitionType.WIPE_LEFT, 30), "transition=wipeleft"),
    (Transition(TransitionType.WIPE_RIGHT, 30), "transition=wiperight"),
])
def test_transition_render_builds_expected_graph(tmp_path, transition, expected):
    first = tmp_path / "first.mp4"
    second = tmp_path / "second.mp4"
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    captured = {}

    class Process:
        returncode = 0
        def __init__(self, args, **kwargs):
            captured["args"] = args
            Path(args[-1]).write_bytes(b"joined")
        def poll(self):
            return 0

    with patch("creative.render.ffmpeg.subprocess.Popen", Process):
        render_transition(first, second, tmp_path / "joined.mp4", transition,
                          first_duration_seconds=5, fps=30, ffmpeg="ffmpeg")
    graph = captured["args"][captured["args"].index("-filter_complex") + 1]
    assert expected in graph


@pytest.mark.parametrize("audio_mode,expected", [
    ("concat", "[0:a:0][1:a:0]concat=n=2:v=0:a=1[a]"),
    ("crossfade", "acrossfade=d=1.00000000:c1=tri:c2=tri[a]"),
])
def test_transition_render_can_join_or_crossfade_both_audio_streams(
    tmp_path, audio_mode, expected
):
    first = tmp_path / "first-audio.mp4"
    second = tmp_path / "second-audio.mp4"
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    captured = {}

    class Process:
        returncode = 0
        def __init__(self, args, **kwargs):
            captured["args"] = args
            Path(args[-1]).write_bytes(b"joined")
        def poll(self):
            return 0

    with patch("creative.render.ffmpeg.subprocess.Popen", Process):
        render_transition(
            first, second, tmp_path / "audio-joined.mp4",
            Transition(TransitionType.DISSOLVE, 30), 5, fps=30,
            ffmpeg="ffmpeg", audio_mode=audio_mode,
        )
    graph = captured["args"][captured["args"].index("-filter_complex") + 1]
    assert expected in graph
    assert captured["args"][captured["args"].index("-map", captured["args"].index("-map") + 1) + 1] == "[a]"


def test_transition_rejects_invalid_audio_mode_and_cut_crossfade(tmp_path):
    first = tmp_path / "first-audio.mp4"
    second = tmp_path / "second-audio.mp4"
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    with pytest.raises(CreativeRenderError, match="Audio mode"):
        render_transition(first, second, tmp_path / "out.mp4",
                          Transition(TransitionType.CUT), 5,
                          ffmpeg="ffmpeg", audio_mode="mix")
    with pytest.raises(CreativeRenderError, match="requires a non-cut"):
        render_transition(first, second, tmp_path / "out.mp4",
                          Transition(TransitionType.CUT), 5,
                          ffmpeg="ffmpeg", audio_mode="crossfade")

def test_transition_rejects_short_first_clip_and_source_overwrite(tmp_path):
    first = tmp_path / "first.mp4"
    second = tmp_path / "second.mp4"
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    transition = Transition(TransitionType.DISSOLVE, 60)
    with pytest.raises(CreativeRenderError, match="at least as long"):
        render_transition(first, second, tmp_path / "out.mp4", transition, 1, fps=30, ffmpeg="ffmpeg")
    with pytest.raises(CreativeRenderError, match="different"):
        render_transition(first, second, first, Transition(TransitionType.CUT), 5, ffmpeg="ffmpeg")
