from pathlib import Path
from unittest.mock import patch

import pytest

from creative.color import ColorCorrection
from creative.render.ffmpeg import CreativeRenderError
from creative.render.timeline import render_timeline
from creative.titles.models import TitleOverlay, TitleTemplate
from timeline.model.entities import Clip, Sequence, Track, Transition


def make_sequence(tmp_path):
    first = tmp_path / "first.mp4"
    second = tmp_path / "second.mp4"
    music = tmp_path / "music.wav"
    for path in (first, second, music):
        path.write_bytes(b"source")
    sequence = Sequence.create("Export test", fps_num=30, fps_den=1, width=1280, height=720)
    video = Track.create("V1", "video")
    audio = Track.create("A1", "audio")
    one = Clip.create("m1", 0, 30, 90, "one")
    two = Clip.create("m2", 90, 0, 60, "two")
    music_clip = Clip.create("music", 0, 0, 150, "music")
    video.clips.extend([one, two])
    audio.clips.append(music_clip)
    sequence.tracks.extend([video, audio])
    return sequence, {"m1": first, "m2": second, "music": music}, one, two, first, second, music


def fake_process(captured):
    class Process:
        returncode = 0

        def __init__(self, args, **kwargs):
            captured["args"] = args
            captured["graph"] = args[args.index("-filter_complex") + 1]
            Path(args[-1]).write_bytes(b"rendered")

        def poll(self):
            return 0
    return Process


def test_timeline_render_trims_concatenates_mixes_and_preserves_sources(tmp_path):
    sequence, paths, _, _, first, second, music = make_sequence(tmp_path)
    captured = {}
    with patch("creative.render.ffmpeg.subprocess.Popen", fake_process(captured)):
        result = render_timeline(sequence, paths, tmp_path / "final.mp4", ffmpeg="ffmpeg")
    assert result == (tmp_path / "final.mp4").resolve()
    assert (tmp_path / "final.mp4").read_bytes() == b"rendered"
    assert first.read_bytes() == second.read_bytes() == music.read_bytes() == b"source"
    assert "trim=start=1.00000000:duration=2.00000000" in captured["graph"]
    assert "concat=n=2:v=1:a=0" in captured["graph"]
    assert "amix=inputs=1" in captured["graph"]


def test_timeline_render_applies_transition_effect_color_lut_and_titles(tmp_path):
    sequence, paths, one, two, *_ = make_sequence(tmp_path)
    two.position = one.end
    sequence.transitions.append(Transition("tr1", one.id, two.id, 15, "dissolve"))
    effect = __import__("creative.effects.models", fromlist=["EffectInstance"]).EffectInstance(
        "fx1", "grayscale", {}
    )
    title = TitleOverlay("Main title", 0, 30, template=TitleTemplate("t1", "Title"))
    lut = tmp_path / "identity.cube"
    lut.write_text("LUT_3D_SIZE 2\n0 0 0\n1 0 0\n0 1 0\n1 1 0\n0 0 1\n1 0 1\n0 1 1\n1 1 1\n", encoding="utf-8")
    captured = {}
    with patch("creative.render.ffmpeg.subprocess.Popen", fake_process(captured)):
        render_timeline(
            sequence, paths, tmp_path / "styled.mp4",
            effects_by_clip={one.id: [effect]}, titles=[title],
            color_correction=ColorCorrection(exposure=0.5), lut_path=lut, ffmpeg="ffmpeg"
        )
    graph = captured["graph"]
    assert "hue=s=0" in graph
    assert graph.index("scale=1280:720") < graph.index("hue=s=0")
    assert "xfade=transition=fade" in graph
    assert "drawtext=textfile=" in graph
    assert "eq=brightness=" in graph
    assert "lut3d=file=" in graph


def test_timeline_render_rejects_missing_media_and_ignores_empty_video_track(tmp_path):
    sequence, paths, *_ = make_sequence(tmp_path)
    with pytest.raises(CreativeRenderError, match="validation failed"):
        render_timeline(sequence, {"m1": paths["m1"]}, tmp_path / "bad.mp4", ffmpeg="ffmpeg")

    # An empty visible track must not force multilayer rendering or require a
    # system FFmpeg binary when the only populated video track is renderable.
    sequence.tracks.append(Track.create("V2", "video"))
    captured = {}
    with patch("creative.render.ffmpeg.subprocess.Popen", fake_process(captured)):
        result = render_timeline(sequence, paths, tmp_path / "single-active-track.mp4", ffmpeg="ffmpeg")

    assert result == (tmp_path / "single-active-track.mp4").resolve()
    assert (tmp_path / "single-active-track.mp4").read_bytes() == b"rendered"
    assert "concat=n=2:v=1:a=0" in captured["graph"]


def test_timeline_render_rejects_output_overwriting_source(tmp_path):
    sequence, paths, *_ = make_sequence(tmp_path)
    with pytest.raises(CreativeRenderError, match="different"):
        render_timeline(sequence, paths, paths["m1"], ffmpeg="ffmpeg")
