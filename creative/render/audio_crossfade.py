"""Non-destructive FFmpeg rendering for two-source audio crossfades."""
from __future__ import annotations

from pathlib import Path
from typing import Callable

from creative.audio.crossfade import (
    AudioCrossfadeSettings,
    build_audio_crossfade_filter,
)
from creative.render.ffmpeg import (
    CreativeRenderError,
    _prepare_output,
    _run_atomic,
)


def render_audio_crossfade(
    first_source: str | Path,
    second_source: str | Path,
    destination: str | Path,
    settings: AudioCrossfadeSettings | None = None,
    cancel: Callable[[], bool] | None = None,
    ffmpeg: str | None = None,
) -> Path:
    """Overlap two audio streams and render their linear crossfade to a new file.

    Both inputs must contain an audio stream. The output is an AAC audio-only
    file (M4A is recommended). Neither source is modified.
    """
    selected = settings or AudioCrossfadeSettings()
    if not isinstance(selected, AudioCrossfadeSettings):
        raise CreativeRenderError("Crossfade settings must be AudioCrossfadeSettings")

    first = Path(first_source).expanduser().resolve()
    second = Path(second_source).expanduser().resolve()
    if first == second:
        raise CreativeRenderError("Choose two different audio source files")
    if not second.is_file():
        raise CreativeRenderError(f"Second audio source does not exist: {second}")

    _, target, executable, temporary = _prepare_output(first, destination, ffmpeg)
    try:
        if second == target:
            raise CreativeRenderError("Output must be different from both source files")
        filter_chain = build_audio_crossfade_filter(selected)
        graph = f"[0:a:0][1:a:0]{filter_chain}[aout]"
        args = [
            executable, "-hide_banner", "-nostdin", "-y",
            "-i", str(first), "-i", str(second),
            "-filter_complex", graph, "-map", "[aout]", "-vn",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            str(temporary),
        ]
        return _run_atomic(
            args, temporary, target, cancel,
            "FFmpeg audio crossfade failed; verify both inputs contain audio streams "
            "and the crossfade duration is shorter than each input.",
        )
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
