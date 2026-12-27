"""Validated FFmpeg audio filter-chain generation."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class AudioSettings:
    gain_db: float = 0.0
    fade_in_seconds: float = 0.0
    fade_out_seconds: float = 0.0
    fade_out_start_seconds: float | None = None
    highpass_hz: float | None = None
    lowpass_hz: float | None = None
    compressor_threshold_db: float | None = None
    compressor_ratio: float = 2.0

    def __post_init__(self) -> None:
        numbers = [self.gain_db, self.fade_in_seconds, self.fade_out_seconds, self.compressor_ratio]
        numbers += [v for v in (self.fade_out_start_seconds, self.highpass_hz, self.lowpass_hz, self.compressor_threshold_db) if v is not None]
        if not all(math.isfinite(v) for v in numbers): raise ValueError("Audio parameters must be finite")
        if not -60 <= self.gain_db <= 24: raise ValueError("Gain must be between -60 and 24 dB")
        if self.fade_in_seconds < 0 or self.fade_out_seconds < 0: raise ValueError("Fade durations cannot be negative")
        if self.fade_out_start_seconds is not None and self.fade_out_start_seconds < 0: raise ValueError("Fade-out start cannot be negative")
        if self.highpass_hz is not None and not 10 <= self.highpass_hz <= 20000: raise ValueError("Invalid high-pass frequency")
        if self.lowpass_hz is not None and not 10 <= self.lowpass_hz <= 20000: raise ValueError("Invalid low-pass frequency")
        if self.highpass_hz is not None and self.lowpass_hz is not None and self.highpass_hz >= self.lowpass_hz: raise ValueError("High-pass must be below low-pass")
        if self.compressor_threshold_db is not None and not -60 <= self.compressor_threshold_db <= 0: raise ValueError("Invalid compressor threshold")
        if not 1 <= self.compressor_ratio <= 20: raise ValueError("Compressor ratio must be between 1 and 20")


def build_audio_filter(settings: AudioSettings) -> str:
    """Return an FFmpeg audio filter chain; no shell interpolation is performed."""
    filters = []
    if settings.gain_db: filters.append(f"volume={settings.gain_db:.3f}dB")
    if settings.fade_in_seconds: filters.append(f"afade=t=in:st=0:d={settings.fade_in_seconds:.3f}")
    if settings.fade_out_seconds:
        if settings.fade_out_start_seconds is None: raise ValueError("Fade-out start is required when fade-out is enabled")
        filters.append(f"afade=t=out:st={settings.fade_out_start_seconds:.3f}:d={settings.fade_out_seconds:.3f}")
    if settings.highpass_hz is not None: filters.append(f"highpass=f={settings.highpass_hz:.1f}")
    if settings.lowpass_hz is not None: filters.append(f"lowpass=f={settings.lowpass_hz:.1f}")
    if settings.compressor_threshold_db is not None:
        filters.append(f"acompressor=threshold={settings.compressor_threshold_db:.1f}dB:ratio={settings.compressor_ratio:.2f}:makeup=1")
    return ",".join(filters) if filters else "anull"
