from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path
from unittest.mock import patch

from creative.color import ColorCorrection
from creative.effects.models import EffectInstance
from creative.titles.models import TitleOverlay, TitleTemplate

import pytest

from creative.render.multilayer import render_multilayer_timeline
from creative.render.timeline import render_timeline
from timeline.model.entities import Clip, Sequence, Track


def _run(command: list[str]) -> None:
    subprocess.run(command, check=True, capture_output=True, text=True)


def _make_video(ffmpeg: str, path: Path, color: str) -> None:
    _run([
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", f"color=c={color}:s=320x180:r=30:d=1",
        "-frames:v", "30", "-an", "-c:v", "libx264", "-preset", "ultrafast",
        "-pix_fmt", "yuv420p", str(path),
    ])


def test_clip_creative_settings_round_trip_and_legacy_default() -> None:
    sequence = Sequence.create("Settings persistence", 30, 1, 320, 180)
    track = Track.create("V1", "video")
    clip = Clip.create("media-1", 0, 0, 30, "Overlay")
    clip.creative_settings = {"opacity": 0.45, "x": 12, "y": 24, "scale_x": 0.8, "scale_y": 0.8}
    track.clips.append(clip)
    sequence.tracks.append(track)

    restored = Sequence.from_dict(sequence.to_dict())
    assert restored.tracks[0].clips[0].creative_settings == clip.creative_settings

    legacy = sequence.to_dict()
    legacy["tracks"][0]["clips"][0].pop("creative_settings")
    restored_legacy = Sequence.from_dict(legacy)
    assert restored_legacy.tracks[0].clips[0].creative_settings == {}


def test_multilayer_render_composites_two_tracks_and_applies_clip_settings(tmp_path: Path) -> None:
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        pytest.skip("FFmpeg and FFprobe are required for the real-render integration test")

    bottom = tmp_path / "bottom-red.mp4"
    top = tmp_path / "top-blue.mp4"
    output = tmp_path / "composite.mp4"
    _make_video(ffmpeg, bottom, "red")
    _make_video(ffmpeg, top, "blue")

    sequence = Sequence.create("Multi-layer integration", 30, 1, 320, 180)
    video_one = Track.create("V1", "video")
    video_two = Track.create("V2", "video")
    base_clip = Clip.create("red-media", 0, 0, 30, "Base red")
    overlay_clip = Clip.create("blue-media", 15, 0, 30, "Blue overlay")
    overlay_clip.creative_settings = {"opacity": 0.5, "x": 0, "y": 0, "scale_x": 1, "scale_y": 1}
    video_one.clips.append(base_clip)
    video_two.clips.append(overlay_clip)
    sequence.tracks.extend((video_one, video_two))

    result = render_multilayer_timeline(
        sequence, {"red-media": bottom, "blue-media": top}, output,
        ffmpeg=ffmpeg, preset="ultrafast", crf=28,
    )
    assert result == output.resolve()
    assert output.is_file() and output.stat().st_size > 0

    probe = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries", "stream=codec_type,width,height,duration",
         "-of", "json", str(output)],
        check=True, capture_output=True, text=True,
    )
    streams = json.loads(probe.stdout)["streams"]
    video = next(item for item in streams if item["codec_type"] == "video")
    assert (video["width"], video["height"]) == (320, 180)
    assert float(video["duration"]) == pytest.approx(1.5, abs=0.12)

    def sample_rgb(timestamp: str) -> tuple[int, int, int]:
        sampled = subprocess.run(
            [
                ffmpeg, "-hide_banner", "-loglevel", "error", "-ss", timestamp,
                "-i", str(output), "-vf", "crop=1:1:160:90,format=rgb24",
                "-frames:v", "1", "-f", "rawvideo", "-",
            ],
            check=True, capture_output=True,
        )
        return tuple(sampled.stdout[:3])

    before_overlay = sample_rgb("0.2")
    blended_overlay = sample_rgb("0.8")
    assert before_overlay[0] > 170 and before_overlay[2] < 70
    assert blended_overlay[0] > 70 and blended_overlay[2] > 70
    assert blended_overlay[1] < 70



def test_export_ignores_empty_visible_video_tracks(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    source = tmp_path / "source.mp4"
    source.write_bytes(b"placeholder")
    output = tmp_path / "single-track-export.mp4"

    sequence = Sequence.create("Empty track regression", 30, 1, 320, 180)
    populated = Track.create("V1", "video")
    empty = Track.create("V2", "video")
    populated.clips.append(Clip.create("media-1", 0, 0, 30, "Only clip"))
    sequence.tracks.extend((populated, empty))

    monkeypatch.setattr(
        "creative.render.timeline._run_atomic",
        lambda args, temporary, target, cancel, error: target,
    )
    result = render_timeline(
        sequence, {"media-1": source}, output, ffmpeg="fake-ffmpeg"
    )
    assert result == output.resolve()

def test_multilayer_dispatch_preserves_effects_color_lut_and_titles(tmp_path: Path) -> None:
    first = tmp_path / "first.mp4"
    second = tmp_path / "second.mp4"
    first.write_bytes(b"source")
    second.write_bytes(b"source")
    lut = tmp_path / "identity.cube"
    lut.write_text("LUT_3D_SIZE 2\n0 0 0\n1 0 0\n0 1 0\n1 1 0\n0 0 1\n1 0 1\n0 1 1\n1 1 1\n", encoding="utf-8")

    sequence = Sequence.create("Styled multilayer", 30, 1, 320, 180)
    bottom = Track.create("V1", "video")
    top = Track.create("V2", "video")
    base_clip = Clip.create("first", 0, 0, 30, "Base")
    overlay_clip = Clip.create("second", 0, 0, 30, "Overlay")
    bottom.clips.append(base_clip)
    top.clips.append(overlay_clip)
    sequence.tracks.extend((bottom, top))
    effect = EffectInstance("fx1", "grayscale", {})
    title = TitleOverlay("Layered title", 0, 30, template=TitleTemplate("t1", "Title"))
    captured: dict[str, str] = {}

    class Process:
        returncode = 0
        def __init__(self, args, **kwargs):
            captured["graph"] = args[args.index("-filter_complex") + 1]
            Path(args[-1]).write_bytes(b"rendered")
        def poll(self):
            return 0

    with patch("creative.render.ffmpeg.subprocess.Popen", Process):
        result = render_timeline(
            sequence, {"first": first, "second": second}, tmp_path / "styled-multilayer.mp4",
            effects_by_clip={overlay_clip.id: [effect]},
            color_correction=ColorCorrection(exposure=0.5),
            lut_path=lut, titles=[title], ffmpeg="fake-ffmpeg",
        )

    assert result == (tmp_path / "styled-multilayer.mp4").resolve()
    graph = captured["graph"]
    assert "hue=s=0" in graph
    assert graph.index("scale=320:180") < graph.index("hue=s=0")
    assert "eq=brightness=" in graph
    assert "lut3d=file=" in graph
    assert "drawtext=textfile=" in graph
