"""Translate approved AI edit suggestions into editable timeline clip objects."""
from __future__ import annotations
from pathlib import Path
from ai.edit_plans.plans import EditPlan, PlanState
from timeline.model.entities import Clip, Sequence

def build_timeline_clips(plan: EditPlan, sequence: Sequence, assets: dict[str, object]) -> list[tuple[str, Clip]]:
    if plan.state is not PlanState.APPROVED:
        raise ValueError("Approve the AI edit plan before applying it")
    source_durations = {asset_id: float(asset.metadata.duration) for asset_id, asset in assets.items() if getattr(getattr(asset, "metadata", None), "duration", 0)}
    issues = plan.validate(set(assets), source_durations)
    if issues:
        raise ValueError("AI plan references unavailable media: " + "; ".join(issues))
    prepared = []
    for suggestion in plan.suggestions:
        if suggestion.operation not in {"insert", "highlight", "keep"}:
            continue
        asset = assets[suggestion.asset_id]
        kind = "audio" if getattr(asset, "media_type", "") == "audio" else "video"
        source_in = round(suggestion.source_start * float(sequence.frame_rate))
        source_out = round(suggestion.source_end * float(sequence.frame_rate))
        if source_out <= source_in:
            raise ValueError(f"AI suggestion for {suggestion.asset_id} is shorter than one timeline frame")
        clip = Clip.create(suggestion.asset_id, suggestion.timeline_position, source_in, source_out, f"AI · {Path(asset.original_path).name}")
        prepared.append((kind, clip))
    return prepared
