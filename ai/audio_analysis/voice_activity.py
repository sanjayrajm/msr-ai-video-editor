"""Lightweight energy-based voice-activity regions for mono PCM samples."""
from __future__ import annotations
from dataclasses import dataclass
from ai.models import TimeRange

@dataclass(frozen=True)
class VoiceActivity(TimeRange):
    mean_level: float = 0.0

def detect_voice_activity(samples: list[float] | tuple[float, ...], sample_rate: int, threshold: float = 0.025, window_seconds: float = 0.03, min_duration: float = 0.12) -> list[VoiceActivity]:
    if sample_rate <= 0 or threshold < 0 or window_seconds <= 0 or min_duration < 0: raise ValueError("Invalid voice activity settings")
    width = max(1, round(sample_rate * window_seconds)); active_start = None; active_energy = [] ; regions = []
    for offset in range(0, len(samples), width):
        chunk = samples[offset:offset + width]
        rms = (sum(float(x) ** 2 for x in chunk) / len(chunk)) ** 0.5 if chunk else 0.0
        timestamp = offset / sample_rate
        if rms >= threshold:
            if active_start is None: active_start = timestamp; active_energy = []
            active_energy.append(rms)
        elif active_start is not None:
            end = timestamp
            if end - active_start >= min_duration: regions.append(VoiceActivity(active_start, end, sum(active_energy) / len(active_energy)))
            active_start = None
    if active_start is not None:
        end = len(samples) / sample_rate
        if end - active_start >= min_duration: regions.append(VoiceActivity(active_start, end, sum(active_energy) / len(active_energy)))
    return regions
