from pathlib import Path
from unittest.mock import patch

import pytest

from creative.render.ffmpeg import CreativeRenderError, render_with_titles
from creative.titles.models import TitleOverlay, TitleTemplate


def test_title_render_uses_textfile_and_frame_timing(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"original")
    target = tmp_path / "titled.mp4"
    captured = {}

    class Process:
        returncode = 0

        def __init__(self, args, **kwargs):
            captured["args"] = args
            captured["filter"] = args[args.index("-vf") + 1]
            textfile_option = captured["filter"].split("textfile=", 1)[1].split(":", 1)[0]
            text_path = Path(textfile_option.strip("'"))
            captured["text"] = text_path.read_text(encoding="utf-8")
            Path(args[-1]).write_bytes(b"rendered-video")

        def poll(self):
            return 0

    title = TitleOverlay(
        "Hello, title: 100%\nSecond line",
        30,
        90,
        0.5,
        0.8,
        TitleTemplate("main", "Main title", font_size=72, color="#FFAA00"),
    )
    with patch("creative.render.ffmpeg.subprocess.Popen", Process):
        result = render_with_titles(source, target, [title], fps=30, ffmpeg="ffmpeg")

    assert result == target.resolve()
    assert target.read_bytes() == b"rendered-video"
    assert source.read_bytes() == b"original"
    assert captured["text"] == title.text
    assert "fontsize=72" in captured["filter"]
    assert "between(t\\,1.00000000\\,3.00000000)" in captured["filter"]


def test_title_render_rejects_empty_titles(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"original")
    with pytest.raises(CreativeRenderError, match="(?i)at least one"):
        render_with_titles(source, tmp_path / "out.mp4", [], ffmpeg="ffmpeg")


@pytest.mark.parametrize("fps", [0, -1, float("nan"), 241])
def test_title_render_rejects_invalid_fps(tmp_path, fps):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"original")
    title = TitleOverlay("Title", 0, 30)
    with pytest.raises(CreativeRenderError, match="FPS"):
        render_with_titles(source, tmp_path / "out.mp4", [title], fps=fps, ffmpeg="ffmpeg")


def test_title_render_rejects_source_overwrite(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"original")
    title = TitleOverlay("Title", 0, 30)
    with pytest.raises(CreativeRenderError, match="different"):
        render_with_titles(source, source, [title], ffmpeg="ffmpeg")
