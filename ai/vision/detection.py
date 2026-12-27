"""Optional face/object detector contract with normalized timestamped results."""
from __future__ import annotations
from dataclasses import dataclass
from typing import Protocol
from ai.models import ModelInfo

@dataclass(frozen=True)
class Detection:
    timestamp: float
    label: str
    confidence: float
    box: tuple[float, float, float, float]
    def __post_init__(self):
        if self.timestamp < 0 or not self.label or not 0 <= self.confidence <= 1: raise ValueError("Invalid detection")
        x, y, width, height = self.box
        if min(x, y, width, height) < 0 or x + width > 1 or y + height > 1: raise ValueError("Detection box must be normalized to 0..1")

class VisionProvider(Protocol):
    @property
    def model_info(self) -> ModelInfo: ...
    def detect(self, video_path: str, labels: set[str] | None = None) -> list[Detection]: ...
