import json
import shutil
import subprocess
from pathlib import Path

import pytest

from creative.render.timeline import render_timeline
from timeline.model.entities import Clip, Sequence, Track, Transition


def _run(command: list[str]) -> None:
    subprocess.run(command, check=True, capture_output=True, text=True)


def test_real_ffmpeg_dissolve_and_audio_mix(tmp_path: Path) -> None:
    """Exercise a real MP4 export, xfade, audio mix and probe the resulting streams."""
    ffmpeg = shutil.which("ffmpeg")
    ffprobe = shutil.which("ffprobe")
    if not ffmpeg or not ffprobe:
        pytest.skip("FFmpeg and FFprobe are required for the real-render integration test")

    first = tmp_path / "red.mp4"
    second = tmp_path / "blue.mp4"
    music = tmp_path / "music.wav"
    output = tmp_path / "timeline-output.mp4"

    for destination, color in ((first, "red"), (second, "blue")):
        _run([
            ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", f"color=c={color}:s=320x180:r=30:d=1",
            "-frames:v", "30", "-an", "-c:v", "libx264", "-preset", "ultrafast",
            "-pix_fmt", "yuv420p", str(destination),
        ])
    _run([
        ffmpeg, "-hide_banner", "-loglevel", "error", "-y",
        "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=2",
        "-c:a", "pcm_s16le", str(music),
    ])

    sequence = Sequence.create("Real FFmpeg integration", 30, 1, 320, 180)
    video = Track.create("V1", "video")
    audio = Track.create("A1", "audio")
    left = Clip.create("red-media", 0, 0, 30, "Red clip")
    right = Clip.create("blue-media", 30, 0, 30, "Blue clip")
    audio_clip = Clip.create("music-media", 0, 0, 60, "Music")
    video.clips.extend((left, right))
    audio.clips.append(audio_clip)
    sequence.tracks.extend((video, audio))
    sequence.transitions.append(Transition("dissolve-1", left.id, right.id, 15, "dissolve"))

    result = render_timeline(
        sequence,
        {"red-media": first, "blue-media": second, "music-media": music},
        output,
        ffmpeg=ffmpeg,
        video_codec="libx264",
        preset="ultrafast",
        crf=28,
    )

    assert result == output.resolve()
    assert output.is_file() and output.stat().st_size > 0
    probe = subprocess.run(
        [ffprobe, "-v", "error", "-show_entries",
         "stream=codec_type,width,height,duration", "-of", "json", str(output)],
        check=True, capture_output=True, text=True,
    )
    streams = json.loads(probe.stdout)["streams"]
    video_stream = next(stream for stream in streams if stream["codec_type"] == "video")
    audio_stream = next(stream for stream in streams if stream["codec_type"] == "audio")
    assert (video_stream["width"], video_stream["height"]) == (320, 180)
    assert float(video_stream["duration"]) == pytest.approx(1.5, abs=0.12)
    assert float(audio_stream["duration"]) == pytest.approx(2.0, abs=0.12)
