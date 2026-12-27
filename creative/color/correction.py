"""Validated, non-destructive color correction settings."""
from __future__ import annotations
from dataclasses import dataclass
import math


@dataclass(frozen=True)
class ColorCorrection:
    exposure: float = 0.0
    contrast: float = 1.0
    saturation: float = 1.0
    temperature: float = 0.0
    tint: float = 0.0

    def __post_init__(self) -> None:
        values = (self.exposure, self.contrast, self.saturation, self.temperature, self.tint)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("Color correction values must be finite")
        if not -4 <= self.exposure <= 4:
            raise ValueError("Exposure must be between -4 and +4 EV")
        if not 0 <= self.contrast <= 3 or not 0 <= self.saturation <= 3:
            raise ValueError("Contrast and saturation must be between 0 and 3")
        if not -1 <= self.temperature <= 1 or not -1 <= self.tint <= 1:
            raise ValueError("Temperature and tint must be between -1 and 1")


def build_color_filter(settings: ColorCorrection) -> str:
    """Build a safe FFmpeg filter chain from validated numeric settings."""
    brightness = settings.exposure * 0.125
    filters = [f"eq=brightness={brightness:.5f}:contrast={settings.contrast:.4f}:saturation={settings.saturation:.4f}"]
    if settings.temperature or settings.tint:
        red = settings.temperature * 0.20 + settings.tint * 0.08
        blue = -settings.temperature * 0.20 + settings.tint * 0.08
        green = -settings.tint * 0.16
        filters.append(f"colorbalance=rs={red:.4f}:gs={green:.4f}:bs={blue:.4f}")
    return ",".join(filters)
