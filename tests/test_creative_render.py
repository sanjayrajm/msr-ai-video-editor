from pathlib import Path
from unittest.mock import patch

import pytest

from creative.audio.filters import AudioSettings
from creative.render.ffmpeg import CreativeRenderError, render_audio


def test_render_audio_uses_argument_list_and_atomic_output(tmp_path):
    source = tmp_path / "input.mp4"
    source.write_bytes(b"source")
    target = tmp_path / "output.mp4"

    class Process:
        returncode = 0
        stderr = None
        def __init__(self, args, **kwargs):
            self.args = args
            Path(args[-1]).write_bytes(b"rendered")
        def poll(self):
            return 0

    with patch("creative.render.ffmpeg.subprocess.Popen", Process):
        result = render_audio(source, target, AudioSettings(gain_db=2), ffmpeg="ffmpeg")
    assert result == target.resolve()
    assert target.read_bytes() == b"rendered"
    assert source.read_bytes() == b"source"


def test_render_audio_rejects_overwriting_source(tmp_path):
    source = tmp_path / "input.mp4"
    source.write_bytes(b"source")
    with pytest.raises(CreativeRenderError, match="different"):
        render_audio(source, source, AudioSettings(), ffmpeg="ffmpeg")


def test_render_audio_cleans_temporary_file_on_failure(tmp_path):
    source = tmp_path / "input.mp4"
    source.write_bytes(b"source")
    class Failed:
        returncode = 1
        stderr = None
        def __init__(self, args, **kwargs):
            self.args = args
        def poll(self):
            return 1
    with patch("creative.render.ffmpeg.subprocess.Popen", Failed):
        with pytest.raises(CreativeRenderError, match="failed"):
            render_audio(source, tmp_path / "output.mp4", AudioSettings(), ffmpeg="ffmpeg")
    assert not list(tmp_path.glob(".output-*.mp4"))
