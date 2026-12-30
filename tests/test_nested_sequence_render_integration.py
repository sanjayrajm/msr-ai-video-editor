"""Real FFmpeg integration coverage for nested sequence rendering."""
from __future__ import annotations

import shutil
import subprocess
from pathlib import Path

import pytest

from creative.render.timeline import render_timeline_recursive
from timeline.model.entities import Clip, Sequence, Track
from timeline.model.nested import NestedSequenceRef


FFMPEG = shutil.which("ffmpeg")
FFPROBE = shutil.which("ffprobe")
pytestmark = pytest.mark.skipif(
    not FFMPEG or not FFPROBE,
    reason="FFmpeg and ffprobe are required for nested render integration tests",
)


def _make_av_source(path: Path, color: str, frequency: int, fps: int = 30) -> None:
    subprocess.run(
        [
            FFMPEG, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"color=c={color}:s=320x180:r={fps}:d=2",
            "-f", "lavfi", "-i", f"sine=frequency={frequency}:sample_rate=48000:duration=2",
            "-shortest", "-c:v", "libx264", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "96k", str(path),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.PIPE,
    )


def _sequence(name: str, media_id: str, duration: int, fps_num: int = 30, fps_den: int = 1) -> Sequence:
    sequence = Sequence.create(name, fps_num=fps_num, fps_den=fps_den, width=320, height=180)
    video = Track.create("V1", "video")
    video.clips.append(Clip.create(media_id, 0, 0, duration, name + " video"))
    audio = Track.create("A1", "audio")
    audio.clips.append(Clip.create(media_id, 0, 0, duration, name + " audio"))
    sequence.tracks.extend([video, audio])
    return sequence


def test_nested_sequence_renders_real_video_and_audio(tmp_path):
    parent_source = tmp_path / "parent-source.mp4"
    child_source = tmp_path / "child-source.mp4"
    _make_av_source(parent_source, "blue", 440)
    _make_av_source(child_source, "red", 880)

    parent = _sequence("Parent", "parent-media", 60)
    child = _sequence("Child", "child-media", 60)
    parent.nested_sequence_refs.append(
        NestedSequenceRef(
            child.id, position=30, source_in=0, source_out=30,
            name="Nested child",
        )
    )

    output = tmp_path / "nested-final.mp4"
    render_timeline_recursive(
        parent,
        {child.id: child},
        {"parent-media": parent_source, "child-media": child_source},
        output,
        ffmpeg=FFMPEG,
        preset="ultrafast",
        crf=28,
    )

    assert output.is_file()
    assert output.stat().st_size > 0
    probe = subprocess.run(
        [
            FFPROBE, "-v", "error", "-show_entries",
            "format=duration:stream=codec_type", "-of", "json", str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    import json
    metadata = json.loads(probe.stdout)
    duration = float(metadata["format"]["duration"])
    stream_types = {item["codec_type"] for item in metadata["streams"]}
    assert 1.8 <= duration <= 2.2
    assert "video" in stream_types
    assert "audio" in stream_types
    assert parent.nested_sequence_refs[0].sequence_id == child.id



def test_nested_sequence_conforms_child_frame_rate_to_parent(tmp_path):
    parent_source = tmp_path / "parent-30fps.mp4"
    child_source = tmp_path / "child-30fps.mp4"
    _make_av_source(parent_source, "blue", 440, fps=30)
    _make_av_source(child_source, "red", 880, fps=30)

    # Parent output is 24 fps; the nested child is 30 fps. The child range
    # [15, 45) is one second and maps to parent-rate source frames [12, 36).
    parent = _sequence("24 fps Parent", "parent-media", 60, fps_num=24)
    child = _sequence("30 fps Child", "child-media", 60, fps_num=30)
    parent.nested_sequence_refs.append(
        NestedSequenceRef(
            child.id, position=24, source_in=15, source_out=45,
            name="Mixed-rate nested child",
        )
    )

    output = tmp_path / "mixed-rate-final.mp4"
    render_timeline_recursive(
        parent,
        {child.id: child},
        {"parent-media": parent_source, "child-media": child_source},
        output,
        ffmpeg=FFMPEG,
        preset="ultrafast",
        crf=28,
    )

    probe = subprocess.run(
        [
            FFPROBE, "-v", "error", "-show_entries",
            "format=duration:stream=codec_type,avg_frame_rate",
            "-of", "json", str(output),
        ],
        check=True,
        capture_output=True,
        text=True,
    )
    import json
    metadata = json.loads(probe.stdout)
    duration = float(metadata["format"]["duration"])
    video_stream = next(item for item in metadata["streams"] if item["codec_type"] == "video")
    stream_types = {item["codec_type"] for item in metadata["streams"]}
    assert 2.4 <= duration <= 2.6
    assert video_stream["avg_frame_rate"] == "24/1"
    assert "audio" in stream_types
