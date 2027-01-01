"""Low-cost FFmpeg proxy generation for processed desktop previews."""
from __future__ import annotations

from pathlib import Path
import shutil

from creative.render.ffmpeg import CreativeRenderError


def build_preview_proxy_args(
    source: str | Path,
    destination: str | Path,
    video_filter: str,
    ffmpeg: str | None = None,
) -> list[str]:
    """Build a safe FFmpeg command for a disposable, reduced-resolution preview.

    The source is read-only. Audio is omitted to keep preview proxies small; the
    player can retain the original source audio separately in a future adapter.
    """
    source_path = Path(source).expanduser().resolve()
    target = Path(destination).expanduser().resolve()
    if not source_path.is_file():
        raise CreativeRenderError(f"Source media does not exist: {source_path}")
    if source_path == target:
        raise CreativeRenderError("Preview output must be different from source media")
    if not isinstance(video_filter, str) or not video_filter.strip():
        raise CreativeRenderError("A non-empty video filter chain is required")
    executable = ffmpeg or shutil.which("ffmpeg")
    if not executable:
        raise CreativeRenderError("FFmpeg was not found on PATH")
    target.parent.mkdir(parents=True, exist_ok=True)
    filters = f"{video_filter},scale='min(960,iw)':-2:flags=fast_bilinear"
    return [
        str(executable), "-hide_banner", "-nostdin", "-y",
        "-i", str(source_path), "-map", "0:v:0", "-map", "0:a?", "-vf", filters,
        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "28", "-c:a", "copy",
        "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(target),
    ]
