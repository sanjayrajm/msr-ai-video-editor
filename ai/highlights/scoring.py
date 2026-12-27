"""Explainable highlight candidate scoring from normalized analysis signals."""
from __future__ import annotations
from dataclasses import dataclass
from ai.models import TimeRange

@dataclass(frozen=True)
class HighlightCandidate:
    time_range: TimeRange
    score: float
    reasons: tuple[str, ...]
    def __post_init__(self):
        if not 0 <= self.score <= 1: raise ValueError("Highlight score must be between 0 and 1")

def score_highlights(candidates: list[TimeRange], signals: dict[str, list[float]], weights: dict[str, float] | None = None) -> list[HighlightCandidate]:
    if not candidates: return []
    weights = weights or {key: 1.0 for key in signals}
    if any(weight < 0 for weight in weights.values()) or sum(weights.values()) <= 0: raise ValueError("Signal weights must be non-negative with a positive total")
    output = []
    for index, interval in enumerate(candidates):
        parts = [(name, max(0.0, min(1.0, values[index]))) for name, values in signals.items() if name in weights and index < len(values)]
        total = sum(weights[name] for name, _ in parts)
        if not parts or total <= 0: score = 0.0
        else: score = sum(value * weights[name] for name, value in parts) / total
        reasons = tuple(f"{name}={value:.2f}" for name, value in parts if value >= 0.5)
        output.append(HighlightCandidate(interval, score, reasons))
    return sorted(output, key=lambda item: item.score, reverse=True)
