"""Deterministic silence detection over normalized mono PCM samples."""
from __future__ import annotations
from dataclasses import dataclass
from ai.models import TimeRange

@dataclass(frozen=True)
class SilenceRegion(TimeRange):
    peak_level: float = 0.0

def detect_silence(samples: list[float] | tuple[float, ...], sample_rate: int, threshold: float = 0.01, min_duration: float = 0.5, window_seconds: float = 0.05) -> list[SilenceRegion]:
    if sample_rate <= 0 or not 0 <= threshold <= 1 or min_duration < 0 or window_seconds <= 0: raise ValueError("Invalid silence detection settings")
    if not samples: return []
    window = max(1, round(sample_rate * window_seconds)); quiet_start = None; regions = []
    for offset in range(0, len(samples), window):
        chunk = samples[offset:offset + window]
        peak = max(abs(float(x)) for x in chunk)
        start, end = offset / sample_rate, min(len(samples), offset + len(chunk)) / sample_rate
        if peak <= threshold:
            if quiet_start is None: quiet_start = start
            quiet_peak = peak
        elif quiet_start is not None:
            if start - quiet_start >= min_duration: regions.append(SilenceRegion(quiet_start, start, quiet_peak))
            quiet_start = None
    if quiet_start is not None:
        end = len(samples) / sample_rate
        if end - quiet_start >= min_duration: regions.append(SilenceRegion(quiet_start, end, quiet_peak))
    return regions
