"""Non-destructive FFmpeg audio processing runtime."""
from __future__ import annotations
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from creative.audio.voice import VoiceEnhancementSettings, build_voice_enhancement_filter

class AudioRuntimeError(RuntimeError):
    pass

def render_voice_enhanced(source: str | Path, destination: str | Path,
                          settings: VoiceEnhancementSettings,
                          *, executable: str | None = None,
                          timeout: float | None = None) -> Path:
    """Render an enhanced copy atomically; the source is never overwritten."""
    src = Path(source).expanduser().resolve(strict=True)
    dst = Path(destination).expanduser().resolve()
    if not src.is_file():
        raise AudioRuntimeError("Source must be a regular file.")
    if src == dst:
        raise AudioRuntimeError("Output must be different from the source.")
    if not dst.suffix:
        raise AudioRuntimeError("Output filename must include a media extension.")
    binary = executable or shutil.which("ffmpeg")
    if not binary:
        raise AudioRuntimeError("FFmpeg was not found on PATH.")
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{dst.stem}-", suffix=dst.suffix, dir=dst.parent)
    os.close(fd)
    temporary = Path(name)
    try:
        command = [str(binary), "-hide_banner", "-nostdin", "-y", "-i", str(src),
                   "-map", "0:v?", "-map", "0:a:0", "-c:v", "copy",
                   "-af", build_voice_enhancement_filter(settings),
                   "-c:a", "aac" if dst.suffix.lower() in {".mp4", ".mov", ".m4v"} else "pcm_s16le",
                   str(temporary)]
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "Unknown FFmpeg error")[-4000:]
            raise AudioRuntimeError(f"Voice enhancement failed: {detail}")
        if not temporary.is_file() or temporary.stat().st_size == 0:
            raise AudioRuntimeError("FFmpeg completed without producing a valid output file.")
        temporary.replace(dst)
        return dst
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise AudioRuntimeError(str(exc)) from exc
    finally:
        temporary.unlink(missing_ok=True)
