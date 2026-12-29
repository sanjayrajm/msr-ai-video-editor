"""Voice processing capability contracts and safe FFmpeg enhancement filters."""
from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
import math
from typing import Protocol

class CapabilityState(str,Enum):
    AVAILABLE="available"; OPTIONAL_DEPENDENCY_MISSING="optional_dependency_missing"; MODEL_NOT_INSTALLED="model_not_installed"; UNSUPPORTED="unsupported"

@dataclass(frozen=True)
class VoiceCapability:
    feature: str
    state: CapabilityState
    provider: str
    detail: str=""

@dataclass(frozen=True)
class VoiceEnhancementSettings:
    denoise_strength: float=0.5
    highpass_hz: int=80
    lowpass_hz: int=16000
    compressor_threshold_db: float=-18.0
    compressor_ratio: float=3.0
    target_loudness_lufs: float|None=-16.0
    def __post_init__(self):
        values=[self.denoise_strength,self.compressor_threshold_db,self.compressor_ratio]
        if self.target_loudness_lufs is not None: values.append(self.target_loudness_lufs)
        if not all(math.isfinite(v) for v in values): raise ValueError("Voice settings must be finite")
        if not 0<=self.denoise_strength<=1: raise ValueError("Denoise strength must be between 0 and 1")
        if not 20<=self.highpass_hz<self.lowpass_hz<=20000: raise ValueError("Voice filter frequency range is invalid")
        if not -60<=self.compressor_threshold_db<=0 or not 1<=self.compressor_ratio<=20: raise ValueError("Compressor settings are outside supported bounds")
        if self.target_loudness_lufs is not None and not -30<=self.target_loudness_lufs<=-5: raise ValueError("Target loudness must be between -30 and -5 LUFS")

def build_voice_enhancement_filter(settings: VoiceEnhancementSettings) -> str:
    """Build a conservative FFmpeg chain; caller must render to a new file."""
    filters=[f"highpass=f={settings.highpass_hz}",f"lowpass=f={settings.lowpass_hz}"]
    if settings.denoise_strength:
        noise_floor=-12.0-36.0*settings.denoise_strength
        filters.append(f"afftdn=nf={noise_floor:.1f}")
    filters.append(f"acompressor=threshold={settings.compressor_threshold_db:.1f}dB:ratio={settings.compressor_ratio:.2f}:makeup=1")
    if settings.target_loudness_lufs is not None: filters.append(f"loudnorm=I={settings.target_loudness_lufs:.1f}:TP=-1.5:LRA=11")
    return ",".join(filters)

class VoiceIsolationBackend(Protocol):
    @property
    def capability(self) -> VoiceCapability: ...
    def isolate_voice(self, source_path: str, output_path: str, *, cancel_token: object|None=None) -> str:
        """Write a new vocal stem; never overwrite source_path."""
        ...

def unavailable_isolation_capability() -> VoiceCapability:
    return VoiceCapability("voice_isolation",CapabilityState.MODEL_NOT_INSTALLED,"none","Install and configure a license-reviewed stem-separation backend.")
