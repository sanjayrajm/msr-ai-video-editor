"""Deterministic smart-edit rules that generate suggestions, never mutate timelines."""
from __future__ import annotations
from ai.models import ModelInfo, TimeRange
from ai.highlights.scoring import HighlightCandidate
from ai.edit_plans.plans import EditPlan, EditSuggestion

def highlight_edit_plan(plan_id: str, asset_id: str, candidates: list[HighlightCandidate], fps_num: int, fps_den: int, model: ModelInfo, min_score: float = 0.5) -> EditPlan:
    if fps_num <= 0 or fps_den <= 0 or not 0 <= min_score <= 1: raise ValueError("Invalid smart-edit settings")
    suggestions = []
    for candidate in candidates:
        if candidate.score < min_score: continue
        position = round(candidate.time_range.start * fps_num / fps_den)
        suggestions.append(EditSuggestion(asset_id, candidate.time_range.start, candidate.time_range.end, position, "highlight", "; ".join(candidate.reasons) or "High-scoring highlight", candidate.score))
    return EditPlan(plan_id, suggestions, model)
