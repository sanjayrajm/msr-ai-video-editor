"""Shared AI task and provenance models."""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Any

class JobState(str, Enum):
    QUEUED = "queued"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    FAILED = "failed"
    CANCELLING = "cancelling"
    CANCELLED = "cancelled"

@dataclass
class JobSnapshot:
    id: str
    name: str
    state: JobState
    progress: float = 0.0
    message: str = ""
    attempt: int = 0
    result: Any = None
    error: str | None = None

@dataclass(frozen=True)
class ModelInfo:
    id: str
    name: str
    version: str
    provider: str
    license: str
    hardware: tuple[str, ...] = ("cpu",)
    local: bool = True
    notes: str = ""

@dataclass(frozen=True)
class TimeRange:
    start: float
    end: float
    def __post_init__(self) -> None:
        if self.start < 0 or self.end <= self.start:
            raise ValueError("Time range must be positive and end after start")
