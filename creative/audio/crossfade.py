"""Validated settings and FFmpeg filter generation for audio crossfades."""
from __future__ import annotations

from dataclasses import dataclass
import math


@dataclass(frozen=True)
class AudioCrossfadeSettings:
    """Settings for overlapping two audio streams with a linear crossfade."""

    duration_seconds: float = 1.0

    def __post_init__(self) -> None:
        value = self.duration_seconds
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise ValueError("Crossfade duration must be a number")
        if not math.isfinite(value) or not 0 < value <= 60:
            raise ValueError("Crossfade duration must be greater than 0 and at most 60 seconds")


def build_audio_crossfade_filter(
    settings: AudioCrossfadeSettings | None = None,
) -> str:
    """Build a linear (triangular-curve) FFmpeg acrossfade filter."""
    selected = settings or AudioCrossfadeSettings()
    if not isinstance(selected, AudioCrossfadeSettings):
        raise ValueError("Settings must be AudioCrossfadeSettings")
    return f"acrossfade=d={selected.duration_seconds:.3f}:c1=tri:c2=tri"
