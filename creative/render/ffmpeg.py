"""Safe FFmpeg rendering helpers for creative video and audio workflows."""
from __future__ import annotations

import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from typing import Callable

from creative.audio.filters import AudioSettings, build_audio_filter
from creative.subtitles.formats import SubtitleCue, export_srt


class CreativeRenderError(RuntimeError):
    """Raised when a creative render cannot be completed."""


def _run_atomic(args: list[str], temporary: Path, target: Path,
                cancel: Callable[[], bool] | None, failure_message: str) -> Path:
    try:
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.DEVNULL, text=True)
        while process.poll() is None:
            if cancel and cancel():
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                raise CreativeRenderError("Creative render cancelled")
            time.sleep(0.1)
        if process.returncode:
            raise CreativeRenderError(failure_message)
        if not temporary.exists() or temporary.stat().st_size == 0:
            raise CreativeRenderError("FFmpeg completed without producing an output file")
        os.replace(temporary, target)
        return target
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def _prepare_output(source: str | Path, destination: str | Path, ffmpeg: str | None) -> tuple[Path, Path, str, Path]:
    source_path = Path(source).expanduser().resolve()
    target = Path(destination).expanduser().resolve()
    if not source_path.is_file():
        raise CreativeRenderError(f"Source media does not exist: {source_path}")
    if source_path == target:
        raise CreativeRenderError("Output must be different from the source media")
    executable = ffmpeg or shutil.which("ffmpeg")
    if not executable:
        raise CreativeRenderError("FFmpeg was not found on PATH")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{target.stem}-", suffix=target.suffix, dir=target.parent)
    os.close(fd)
    return source_path, target, str(executable), Path(temp_name)


def _escape_filter_path(path: Path) -> str:
    """Escape a path for a single-quoted FFmpeg filter option value."""
    value = str(path.resolve()).replace("\\", "\\\\").replace("'", "\\\\'")
    return "'" + value.replace(":", "\\\\:") + "'"


def render_audio(source: str | Path, destination: str | Path, settings: AudioSettings,
                 cancel: Callable[[], bool] | None = None, ffmpeg: str | None = None) -> Path:
    """Render an audio-processed copy; source media is never modified."""
    source_path, target, executable, temporary = _prepare_output(source, destination, ffmpeg)
    filter_chain = build_audio_filter(settings)
    args = [executable, "-hide_banner", "-nostdin", "-y", "-i", str(source_path),
            "-map", "0:v?", "-map", "0:a:0", "-c:v", "copy", "-af", filter_chain,
            "-c:a", "aac", "-b:a", "192k", str(temporary)]
    return _run_atomic(args, temporary, target, cancel, "FFmpeg audio render failed; check the source media and FFmpeg installation.")


def render_with_subtitles(source: str | Path, destination: str | Path,
                          cues: list[SubtitleCue], cancel: Callable[[], bool] | None = None,
                          ffmpeg: str | None = None, video_codec: str = "libx264",
                          crf: int = 18, preset: str = "medium") -> Path:
    """Burn SRT cues into a new video file using FFmpeg's subtitles filter.

    The generated SRT is stored in a temporary directory and its path is escaped
    before being embedded in the filter expression. The source is never overwritten.
    """
    if not cues:
        raise CreativeRenderError("At least one subtitle cue is required")
    if video_codec not in {"libx264", "libx265"}:
        raise CreativeRenderError("Unsupported video codec")
    if not 0 <= crf <= 51:
        raise CreativeRenderError("CRF must be between 0 and 51")
    if preset not in {"ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"}:
        raise CreativeRenderError("Unsupported encoding preset")
    source_path, target, executable, temporary = _prepare_output(source, destination, ffmpeg)
    try:
        with tempfile.TemporaryDirectory(prefix="msr-subtitles-") as folder:
            subtitle_path = Path(folder) / "captions.srt"
            subtitle_path.write_text(export_srt(cues), encoding="utf-8-sig")
            subtitle_filter = "subtitles=filename=" + _escape_filter_path(subtitle_path)
            args = [executable, "-hide_banner", "-nostdin", "-y", "-i", str(source_path),
                    "-vf", subtitle_filter, "-c:v", video_codec, "-preset", preset,
                    "-crf", str(crf), "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
                    str(temporary)]
            return _run_atomic(args, temporary, target, cancel,
                               "FFmpeg subtitle render failed; verify FFmpeg has the subtitles filter enabled.")
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
