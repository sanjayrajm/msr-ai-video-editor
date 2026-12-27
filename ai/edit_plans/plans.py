"""Validated, explainable, human-approved edit-plan contract."""
from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Any
from ai.models import ModelInfo

class PlanState(str, Enum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"

@dataclass(frozen=True)
class EditSuggestion:
    asset_id: str
    source_start: float
    source_end: float
    timeline_position: int
    operation: str = "insert"
    explanation: str = ""
    confidence: float | None = None
    warnings: tuple[str, ...] = ()
    def __post_init__(self):
        if not self.asset_id or self.source_start < 0 or self.source_end <= self.source_start or self.timeline_position < 0: raise ValueError("Invalid edit suggestion range or asset")
        if self.operation not in {"insert", "keep", "remove", "highlight"}: raise ValueError("Unsupported edit operation")
        if self.confidence is not None and not 0 <= self.confidence <= 1: raise ValueError("Confidence must be between 0 and 1")

@dataclass
class EditPlan:
    id: str
    suggestions: list[EditSuggestion]
    model: ModelInfo
    state: PlanState = PlanState.PROPOSED
    warnings: list[str] = field(default_factory=list)
    def validate(self, known_asset_ids: set[str], source_durations: dict[str, float] | None = None) -> list[str]:
        issues = []
        for item in self.suggestions:
            if item.asset_id not in known_asset_ids: issues.append(f"Unknown source asset: {item.asset_id}")
            if source_durations and item.asset_id in source_durations and item.source_end > source_durations[item.asset_id]: issues.append(f"Source range exceeds duration for {item.asset_id}")
        return issues
    def approve(self, known_asset_ids: set[str], source_durations: dict[str, float] | None = None) -> None:
        if self.state is not PlanState.PROPOSED: raise ValueError("Only proposed plans can be reviewed")
        issues = self.validate(known_asset_ids, source_durations)
        if issues: raise ValueError("Invalid edit plan: " + "; ".join(issues))
        self.state = PlanState.APPROVED
    def reject(self) -> None:
        if self.state is not PlanState.PROPOSED: raise ValueError("Only proposed plans can be reviewed")
        self.state = PlanState.REJECTED
    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "state": self.state.value, "model": {"id": self.model.id, "version": self.model.version, "provider": self.model.provider, "license": self.model.license}, "warnings": list(self.warnings), "suggestions": [{"asset_id": s.asset_id, "source_start": s.source_start, "source_end": s.source_end, "timeline_position": s.timeline_position, "operation": s.operation, "explanation": s.explanation, "confidence": s.confidence, "warnings": list(s.warnings)} for s in self.suggestions]}
