from pathlib import Path
from unittest.mock import patch

import pytest

from creative.render.ffmpeg import CreativeRenderError, render_with_subtitles
from creative.subtitles.formats import SubtitleCue


def test_subtitle_render_burns_srt_to_new_video_and_keeps_source(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"original")
    target = tmp_path / "with-captions.mp4"
    captured = {}

    class Process:
        returncode = 0

        def __init__(self, args, **kwargs):
            captured["args"] = args
            captured["filter"] = args[args.index("-vf") + 1]
            Path(args[-1]).write_bytes(b"rendered-video")

        def poll(self):
            return 0

    cue = SubtitleCue(1000, 2500, "Hello, subtitles")
    with patch("creative.render.ffmpeg.subprocess.Popen", Process):
        result = render_with_subtitles(source, target, [cue], ffmpeg="ffmpeg")

    assert result == target.resolve()
    assert target.read_bytes() == b"rendered-video"
    assert source.read_bytes() == b"original"
    assert "subtitles=filename=" in captured["filter"]
    assert "-vf" in captured["args"]


def test_subtitle_render_rejects_empty_cues(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"original")
    with pytest.raises(CreativeRenderError, match="(?i)at least one"):
        render_with_subtitles(source, tmp_path / "out.mp4", [], ffmpeg="ffmpeg")


def test_subtitle_render_rejects_invalid_encoding_options(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"original")
    with pytest.raises(CreativeRenderError, match="codec"):
        render_with_subtitles(source, tmp_path / "out.mp4",
                              [SubtitleCue(0, 1000, "Text")],
                              ffmpeg="ffmpeg", video_codec="copy")
