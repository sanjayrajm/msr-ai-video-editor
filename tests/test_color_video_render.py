from pathlib import Path
from unittest.mock import patch

import pytest

from creative.color import ColorCorrection
from creative.render.ffmpeg import CreativeRenderError, render_with_color_grade


IDENTITY_LUT = """TITLE "Identity"
LUT_3D_SIZE 2
0 0 0
1 0 0
0 1 0
1 1 0
0 0 1
1 0 1
0 1 1
1 1 1
"""


def test_color_render_applies_grade_and_lut_to_new_output(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"original")
    lut = tmp_path / "identity.cube"
    lut.write_text(IDENTITY_LUT, encoding="utf-8")
    target = tmp_path / "graded.mp4"
    captured = {}

    class Process:
        returncode = 0

        def __init__(self, args, **kwargs):
            captured["args"] = args
            captured["filter"] = args[args.index("-vf") + 1]
            Path(args[-1]).write_bytes(b"graded-video")

        def poll(self):
            return 0

    settings = ColorCorrection(exposure=1.0, contrast=1.2, saturation=0.9)
    with patch("creative.render.ffmpeg.subprocess.Popen", Process):
        result = render_with_color_grade(source, target, settings, lut_path=lut, ffmpeg="ffmpeg")

    assert result == target.resolve()
    assert target.read_bytes() == b"graded-video"
    assert source.read_bytes() == b"original"
    assert "eq=brightness=0.12500:contrast=1.2000:saturation=0.9000" in captured["filter"]
    assert "lut3d=file=" in captured["filter"]
    assert captured["args"][captured["args"].index("-map") + 1] == "0:v:0"


def test_color_render_without_lut_uses_color_filter_only(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"original")
    target = tmp_path / "graded.mp4"
    captured = {}

    class Process:
        returncode = 0

        def __init__(self, args, **kwargs):
            captured["filter"] = args[args.index("-vf") + 1]
            Path(args[-1]).write_bytes(b"graded-video")

        def poll(self):
            return 0

    with patch("creative.render.ffmpeg.subprocess.Popen", Process):
        render_with_color_grade(source, target, ColorCorrection(), ffmpeg="ffmpeg")

    assert "eq=" in captured["filter"]
    assert "lut3d=" not in captured["filter"]


def test_color_render_rejects_invalid_lut_before_starting_ffmpeg(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"original")
    lut = tmp_path / "broken.cube"
    lut.write_text("LUT_3D_SIZE 2\\n0 0 0\\n", encoding="utf-8")

    with patch("creative.render.ffmpeg.subprocess.Popen") as process:
        with pytest.raises(CreativeRenderError, match="Invalid 3D LUT"):
            render_with_color_grade(source, tmp_path / "graded.mp4", ColorCorrection(),
                                    lut_path=lut, ffmpeg="ffmpeg")
    process.assert_not_called()


def test_color_render_rejects_source_overwrite(tmp_path):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"original")
    with pytest.raises(CreativeRenderError, match="different"):
        render_with_color_grade(source, source, ColorCorrection(), ffmpeg="ffmpeg")
