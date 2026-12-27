from types import SimpleNamespace
import pytest
from ai.edit_plans.plans import EditPlan, EditSuggestion
from ai.edit_plans.timeline_adapter import build_timeline_clips
from ai.models import ModelInfo
from timeline.model.entities import Sequence

MODEL = ModelInfo("fixture", "Fixture", "1", "test", "MIT")

def test_approved_ai_plan_builds_frame_accurate_timeline_clips():
    sequence = Sequence.create("Timeline", 30, 1)
    plan = EditPlan("p1", [EditSuggestion("asset-1", 1.0, 3.5, 90, "highlight")], MODEL)
    plan.approve({"asset-1"})
    asset = SimpleNamespace(id="asset-1", media_type="video", original_path="/media/source.mp4")
    prepared = build_timeline_clips(plan, sequence, {"asset-1": asset})
    kind, clip = prepared[0]
    assert kind == "video"
    assert (clip.position, clip.source_in, clip.source_out) == (90, 30, 105)
    assert clip.media_id == "asset-1"

def test_timeline_adapter_rejects_unapproved_or_missing_assets():
    sequence = Sequence.create("Timeline")
    plan = EditPlan("p2", [EditSuggestion("asset-1", 0, 2, 0)], MODEL)
    with pytest.raises(ValueError, match="Approve"):
        build_timeline_clips(plan, sequence, {})
    plan.approve({"asset-1"})
    with pytest.raises(ValueError, match="unavailable"):
        build_timeline_clips(plan, sequence, {})


def test_timeline_adapter_rejects_source_ranges_beyond_asset_duration():
    sequence = Sequence.create("Timeline")
    plan = EditPlan("p3", [EditSuggestion("asset-1", 0, 8, 0)], MODEL)
    plan.approve({"asset-1"})
    asset = SimpleNamespace(id="asset-1", media_type="video", original_path="source.mp4", metadata=SimpleNamespace(duration=5.0))
    with pytest.raises(ValueError, match="exceeds duration"):
        build_timeline_clips(plan, sequence, {"asset-1": asset})
