"""Scene cut detection from timestamped normalized frame descriptors."""
from __future__ import annotations
from dataclasses import dataclass

@dataclass(frozen=True)
class SceneBoundary:
    timestamp: float
    score: float
    def __post_init__(self):
        if self.timestamp < 0 or not 0 <= self.score <= 1: raise ValueError("Invalid scene boundary")

def detect_scene_boundaries(frame_descriptors: list[tuple[float, tuple[float, ...]]], threshold: float = 0.35, min_gap: float = 0.5) -> list[SceneBoundary]:
    if not 0 <= threshold <= 1 or min_gap < 0: raise ValueError("Invalid scene detection settings")
    if any(frame_descriptors[i][0] > frame_descriptors[i + 1][0] for i in range(len(frame_descriptors) - 1)): raise ValueError("Frames must be timestamp ordered")
    result = []; last = float("-inf")
    for (timestamp, previous), (next_time, current) in zip(frame_descriptors, frame_descriptors[1:]):
        if len(previous) != len(current) or not previous: continue
        distance = sum(abs(a - b) for a, b in zip(previous, current)) / len(previous)
        score = min(1.0, distance)
        if score >= threshold and next_time - last >= min_gap:
            result.append(SceneBoundary(next_time, score)); last = next_time
    return result
