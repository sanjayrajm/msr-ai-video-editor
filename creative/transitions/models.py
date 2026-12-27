"""Frame-based transition definitions."""
from dataclasses import dataclass
from enum import Enum


class TransitionType(str, Enum):
    CUT = "cut"
    DISSOLVE = "dissolve"
    WIPE_LEFT = "wipe_left"
    WIPE_RIGHT = "wipe_right"


@dataclass(frozen=True)
class Transition:
    transition_type: TransitionType
    duration_frames: int = 0
    softness: float = 0.0

    def __post_init__(self) -> None:
        if self.duration_frames < 0:
            raise ValueError("Transition duration cannot be negative")
        if self.transition_type is TransitionType.CUT and self.duration_frames != 0:
            raise ValueError("A cut has zero duration")
        if self.transition_type is not TransitionType.CUT and self.duration_frames < 1:
            raise ValueError("A non-cut transition needs at least one frame")
        if not 0.0 <= self.softness <= 1.0:
            raise ValueError("Transition softness must be between 0 and 1")
