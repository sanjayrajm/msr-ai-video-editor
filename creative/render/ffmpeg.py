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


def render_with_titles(source: str | Path, destination: str | Path,
                       titles: list["TitleOverlay"], fps: float = 30.0,
                       cancel: Callable[[], bool] | None = None,
                       ffmpeg: str | None = None, video_codec: str = "libx264",
                       crf: int = 18, preset: str = "medium") -> Path:
    """Render frame-timed title overlays into a new video using FFmpeg drawtext.

    Overlay text is written to temporary text files instead of being interpolated
    into the FFmpeg filter expression, preventing filter injection from user text.
    Frame positions are converted to seconds using the supplied sequence frame rate.
    """
    import math
    from creative.titles.models import TitleOverlay

    if not titles:
        raise CreativeRenderError("At least one title overlay is required")
    if not math.isfinite(fps) or not 0 < fps <= 240:
        raise CreativeRenderError("FPS must be greater than 0 and at most 240")
    if video_codec not in {"libx264", "libx265"}:
        raise CreativeRenderError("Unsupported video codec")
    if not 0 <= crf <= 51:
        raise CreativeRenderError("CRF must be between 0 and 51")
    if preset not in {"ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"}:
        raise CreativeRenderError("Unsupported encoding preset")
    if any(not isinstance(title, TitleOverlay) for title in titles):
        raise CreativeRenderError("All title entries must be TitleOverlay instances")

    source_path, target, executable, temporary = _prepare_output(source, destination, ffmpeg)
    try:
        with tempfile.TemporaryDirectory(prefix="msr-titles-") as folder:
            filters: list[str] = []
            for index, title in enumerate(titles):
                template = title.template
                text_path = Path(folder) / f"title-{index}.txt"
                text_path.write_text(title.text.replace("\\r\\n", "\\n").replace("\\r", "\\n"),
                                     encoding="utf-8")
                font_size = template.font_size if template else 64
                color = template.color if template else "#FFFFFF"
                alignment = template.alignment if template else "center"
                font_color = color[:7]
                x_expression = {
                    "left": f"w*{title.x:.8f}",
                    "center": f"w*{title.x:.8f}-text_w/2",
                    "right": f"w*{title.x:.8f}-text_w",
                }[alignment]
                y_expression = f"h*{title.y:.8f}-text_h/2"
                start_seconds = title.start_frame / fps
                end_seconds = title.end_frame / fps
                enable = f"between(t\\,{start_seconds:.8f}\\,{end_seconds:.8f})"
                item = (
                    "drawtext=textfile=" + _escape_filter_path(text_path)
                    + f":fontcolor={font_color}:fontsize={font_size}"
                    + f":x={x_expression}:y={y_expression}:enable='{enable}'"
                )
                if template and template.background_color[-2:] != "00" and len(template.background_color) == 9:
                    item += f":box=1:boxcolor={template.background_color[:7]}@{int(template.background_color[7:9], 16) / 255:.3f}:boxborderw=12"
                elif template and len(template.background_color) == 7 and template.background_color.upper() != "#000000":
                    item += f":box=1:boxcolor={template.background_color}:boxborderw=12"
                filters.append(item)

            args = [executable, "-hide_banner", "-nostdin", "-y", "-i", str(source_path),
                    "-vf", ",".join(filters), "-c:v", video_codec, "-preset", preset,
                    "-crf", str(crf), "-c:a", "aac", "-b:a", "192k",
                    "-movflags", "+faststart", str(temporary)]
            return _run_atomic(args, temporary, target, cancel,
                               "FFmpeg title render failed; verify FFmpeg has the drawtext filter enabled.")
    except Exception:
        temporary.unlink(missing_ok=True)
        raise


def render_with_color_grade(source: str | Path, destination: str | Path,
                            settings: "ColorCorrection", lut_path: str | Path | None = None,
                            cancel: Callable[[], bool] | None = None,
                            ffmpeg: str | None = None, video_codec: str = "libx264",
                            crf: int = 18, preset: str = "medium") -> Path:
    """Render color correction and an optional 3D .cube LUT into a new video.

    The color correction filter is applied first, followed by the LUT when supplied.
    LUT files are validated before FFmpeg is launched. The source is never overwritten.
    """
    from creative.color import ColorCorrection, build_color_filter
    from creative.lut.cube import load_cube

    if not isinstance(settings, ColorCorrection):
        raise CreativeRenderError("Color settings must be a ColorCorrection instance")
    if video_codec not in {"libx264", "libx265"}:
        raise CreativeRenderError("Unsupported video codec")
    if not 0 <= crf <= 51:
        raise CreativeRenderError("CRF must be between 0 and 51")
    if preset not in {"ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"}:
        raise CreativeRenderError("Unsupported encoding preset")

    filters = [build_color_filter(settings)]
    if lut_path is not None:
        lut_file = Path(lut_path).expanduser().resolve()
        if not lut_file.is_file():
            raise CreativeRenderError(f"LUT file does not exist: {lut_file}")
        try:
            load_cube(lut_file)
        except (OSError, ValueError) as exc:
            raise CreativeRenderError(f"Invalid 3D LUT: {exc}") from exc
        filters.append("lut3d=file=" + _escape_filter_path(lut_file))

    source_path, target, executable, temporary = _prepare_output(source, destination, ffmpeg)
    args = [executable, "-hide_banner", "-nostdin", "-y", "-i", str(source_path),
            "-map", "0:v:0", "-map", "0:a?", "-vf", ",".join(filters),
            "-c:v", video_codec, "-preset", preset, "-crf", str(crf),
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(temporary)]
    return _run_atomic(args, temporary, target, cancel,
                       "FFmpeg color render failed; verify FFmpeg has the lut3d filter enabled when using a LUT.")
