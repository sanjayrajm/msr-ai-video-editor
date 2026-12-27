"""Safe FFmpeg execution for non-destructive audio creative renders."""
from __future__ import annotations
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import time
from typing import Callable

from creative.audio.filters import AudioSettings, build_audio_filter


class CreativeRenderError(RuntimeError):
    """Raised when a creative render cannot be completed."""


def render_audio(source: str | Path, destination: str | Path, settings: AudioSettings,
                 cancel: Callable[[], bool] | None = None, ffmpeg: str | None = None) -> Path:
    """Render an audio-processed copy; the source is never modified.

    Video streams are copied when present; the audio stream is encoded to AAC.
    Output is written to a sibling temporary file and atomically replaced on success.
    """
    source_path = Path(source).expanduser().resolve()
    target = Path(destination).expanduser().resolve()
    if not source_path.is_file():
        raise CreativeRenderError(f"Source media does not exist: {source_path}")
    if source_path == target:
        raise CreativeRenderError("Output must be different from the source media")
    executable = ffmpeg or shutil.which("ffmpeg")
    if not executable:
        raise CreativeRenderError("FFmpeg was not found on PATH")
    filter_chain = build_audio_filter(settings)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{target.stem}-", suffix=target.suffix, dir=target.parent)
    os.close(fd)
    temporary = Path(temp_name)
    args = [str(executable), "-hide_banner", "-nostdin", "-y", "-i", str(source_path),
            "-map", "0:v?", "-map", "0:a:0", "-c:v", "copy", "-af", filter_chain,
            "-c:a", "aac", "-b:a", "192k", str(temporary)]
    try:
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                                   stderr=subprocess.PIPE, text=True)
        while process.poll() is None:
            if cancel and cancel():
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
                raise CreativeRenderError("Audio render cancelled")
            time.sleep(0.1)
        if process.returncode:
            detail = process.stderr.read()[-2000:] if process.stderr else ""
            raise CreativeRenderError(f"FFmpeg audio render failed: {detail.strip()}")
        if not temporary.exists() or temporary.stat().st_size == 0:
            raise CreativeRenderError("FFmpeg completed without producing an output file")
        os.replace(temporary, target)
        return target
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
