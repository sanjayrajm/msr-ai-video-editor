"""Typed references for placing child sequences in a parent sequence.

This model deliberately separates sequence references from media clips. Rendering
is not recursive yet; the compiler can preserve these references for downstream
planning without pretending they are rendered.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any
import uuid


def _new_id() -> str:
    return str(uuid.uuid4())


@dataclass
class NestedSequenceRef:
    """A timeline placement that references another sequence by stable ID."""

    sequence_id: str
    position: int
    source_in: int
    source_out: int
    id: str = ""
    name: str = "Nested Sequence"
    enabled: bool = True

    def __post_init__(self) -> None:
        if not self.id:
            self.id = _new_id()

    @property
    def duration(self) -> int:
        return self.source_out - self.source_in

    @property
    def end(self) -> int:
        return self.position + self.duration

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "NestedSequenceRef":
        return cls(**data)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "sequence_id": self.sequence_id,
            "name": self.name,
            "position": self.position,
            "source_in": self.source_in,
            "source_out": self.source_out,
            "enabled": self.enabled,
        }
