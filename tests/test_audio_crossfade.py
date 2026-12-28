from pathlib import Path
from unittest.mock import patch

import pytest

from creative.audio.crossfade import (
    AudioCrossfadeSettings,
    build_audio_crossfade_filter,
)
from creative.render.audio_crossfade import render_audio_crossfade
from creative.render.ffmpeg import CreativeRenderError


def test_default_crossfade_is_one_second_linear():
    assert AudioCrossfadeSettings().duration_seconds == 1.0
    assert build_audio_crossfade_filter() == "acrossfade=d=1.000:c1=tri:c2=tri"


@pytest.mark.parametrize("duration", [0, -1, 60.01, float("nan"), float("inf"), True, "1"])
def test_crossfade_duration_rejects_invalid_values(duration):
    with pytest.raises(ValueError):
        AudioCrossfadeSettings(duration)


def test_crossfade_filter_uses_custom_duration():
    settings = AudioCrossfadeSettings(2.5)
    assert build_audio_crossfade_filter(settings) == "acrossfade=d=2.500:c1=tri:c2=tri"


def test_render_audio_crossfade_builds_graph_and_preserves_sources(tmp_path):
    first = tmp_path / "first.wav"
    second = tmp_path / "second.wav"
    target = tmp_path / "joined.m4a"
    first.write_bytes(b"first-audio")
    second.write_bytes(b"second-audio")
    captured = {}

    class Process:
        returncode = 0

        def __init__(self, args, **kwargs):
            captured["args"] = args
            Path(args[-1]).write_bytes(b"crossfaded-audio")

        def poll(self):
            return 0

    with patch("creative.render.ffmpeg.subprocess.Popen", Process):
        result = render_audio_crossfade(
            first, second, target, AudioCrossfadeSettings(1.5), ffmpeg="ffmpeg"
        )

    args = captured["args"]
    graph = args[args.index("-filter_complex") + 1]
    assert graph == "[0:a:0][1:a:0]acrossfade=d=1.500:c1=tri:c2=tri[aout]"
    assert args[args.index("-map") + 1] == "[aout]"
    assert args[args.index("-i") + 1] == str(first.resolve())
    assert args[args.index("-i", args.index("-i") + 1) + 1] == str(second.resolve())
    assert result == target
    assert first.read_bytes() == b"first-audio"
    assert second.read_bytes() == b"second-audio"
    assert target.read_bytes() == b"crossfaded-audio"


def test_render_audio_crossfade_rejects_missing_second_source(tmp_path):
    first = tmp_path / "first.wav"
    first.write_bytes(b"first")
    with pytest.raises(CreativeRenderError, match="Second audio source"):
        render_audio_crossfade(first, tmp_path / "missing.wav", tmp_path / "out.m4a", ffmpeg="ffmpeg")


def test_render_audio_crossfade_rejects_source_overwrite(tmp_path):
    first = tmp_path / "first.wav"
    second = tmp_path / "second.wav"
    first.write_bytes(b"first")
    second.write_bytes(b"second")
    with pytest.raises(CreativeRenderError, match="different"):
        render_audio_crossfade(first, second, first, ffmpeg="ffmpeg")
