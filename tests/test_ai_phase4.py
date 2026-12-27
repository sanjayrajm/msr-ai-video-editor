"""Deterministic Phase 04 tests; no model downloads, network or GPU required."""
import time
import pytest
from ai.models import JobState, ModelInfo, TimeRange
from ai.orchestrator.manager import AIJobManager, JobCancelled
from ai.audio_analysis.silence import detect_silence
from ai.scene_detection.detector import detect_scene_boundaries
from ai.speech.transcription import Word, TranscriptSegment, Transcription, find_filler_words
from ai.highlights.scoring import score_highlights
from ai.edit_plans.plans import EditPlan, EditSuggestion, PlanState
from ai.providers.registry import ModelRegistry

MODEL = ModelInfo("fixture", "Fixture model", "1", "test", "MIT")

def test_silence_detection_returns_timestamped_regions():
    samples = [0.0] * 100 + [0.5] * 100 + [0.0] * 100
    found = detect_silence(samples, 100, threshold=0.01, min_duration=0.5, window_seconds=0.1)
    assert [(r.start, r.end) for r in found] == [(0.0, 1.0), (2.0, 3.0)]

def test_silence_rejects_invalid_configuration():
    with pytest.raises(ValueError): detect_silence([0.0], 0)

def test_scene_cut_detection_and_order_validation():
    frames = [(0.0, (0.0, 0.0)), (1.0, (0.0, 0.0)), (2.0, (1.0, 1.0))]
    assert detect_scene_boundaries(frames, threshold=0.5)[0].timestamp == 2.0
    with pytest.raises(ValueError): detect_scene_boundaries(list(reversed(frames)))

def test_transcript_word_validation_and_filler_detection():
    words = (Word("Hello", 0, .2), Word("um", .3, .5), Word("like", .6, .8))
    segment = TranscriptSegment("Hello um like", 0, 1, words=words)
    result = Transcription("asset-1", "en", (segment,), MODEL)
    assert [w.text for w in find_filler_words(result.segments[0].words)] == ["um", "like"]
    with pytest.raises(ValueError): Word("bad", 2, 1)

def test_highlight_scoring_is_explainable_and_ranked():
    candidates = [TimeRange(0, 5), TimeRange(5, 10)]
    ranked = score_highlights(candidates, {"speech": [0.2, 0.9], "motion": [0.4, 0.8]})
    assert ranked[0].time_range == candidates[1]
    assert "speech=0.90" in ranked[0].reasons

def test_edit_plan_requires_validation_and_explicit_approval():
    plan = EditPlan("p1", [EditSuggestion("asset-1", 0, 2, 10, explanation="Strong moment", confidence=.9)], MODEL)
    assert plan.state is PlanState.PROPOSED
    with pytest.raises(ValueError): plan.approve(set())
    plan.approve({"asset-1"}, {"asset-1": 3})
    assert plan.state is PlanState.APPROVED
    with pytest.raises(ValueError): plan.reject()

def test_edit_plan_rejects_source_range_past_duration():
    plan = EditPlan("p2", [EditSuggestion("asset-1", 0, 8, 0)], MODEL)
    assert plan.validate({"asset-1"}, {"asset-1": 5})

def test_model_registry_tracks_license_and_hardware():
    registry = ModelRegistry(); registry.register(MODEL)
    assert registry.compatible({"cpu"}) == [MODEL]
    assert registry.list_models(local_only=True) == [MODEL]
    with pytest.raises(ValueError): registry.register(ModelInfo("bad", "Bad", "1", "x", ""))

def test_job_manager_reports_success_retries_and_resume():
    manager = AIJobManager(); attempts = {"n": 0}
    def flaky(ctx):
        attempts["n"] += 1
        if attempts["n"] == 1: raise RuntimeError("temporary")
        ctx.report(.5, "working"); return 42
    try:
        job = manager.submit("flaky", flaky, retries=1)
        for _ in range(100):
            snap = manager.snapshot(job)
            if snap.state in {JobState.SUCCEEDED, JobState.FAILED}: break
            time.sleep(.01)
        assert snap.state is JobState.SUCCEEDED and snap.result == 42 and snap.attempt == 2
        failed = manager.submit("fail", lambda ctx: (_ for _ in ()).throw(RuntimeError("no")))
        for _ in range(100):
            failed_snap = manager.snapshot(failed)
            if failed_snap.state is JobState.FAILED: break
            time.sleep(.01)
        assert failed_snap.state is JobState.FAILED
        resumed = manager.resume(failed, lambda ctx: "recovered")
        for _ in range(100):
            resumed_snap = manager.snapshot(resumed)
            if resumed_snap.state is JobState.SUCCEEDED: break
            time.sleep(.01)
        assert resumed_snap.result == "recovered"
    finally: manager.shutdown()

def test_job_manager_cooperative_cancellation():
    manager = AIJobManager()
    def slow(ctx):
        while True:
            ctx.check_cancelled(); time.sleep(.005)
    try:
        job = manager.submit("slow", slow)
        assert manager.cancel(job)
        for _ in range(100):
            if manager.snapshot(job).state is JobState.CANCELLED: break
            time.sleep(.01)
        assert manager.snapshot(job).state is JobState.CANCELLED
    finally: manager.shutdown()

def test_voice_activity_and_vision_detection_contracts():
    from ai.audio_analysis.voice_activity import detect_voice_activity
    from ai.vision.detection import Detection
    active = detect_voice_activity([0.0] * 10 + [0.5] * 30 + [0.0] * 10, 10, threshold=0.1, window_seconds=0.5, min_duration=1.0)
    assert len(active) == 1 and active[0].start == 1.0
    detection = Detection(1.0, "person", 0.9, (0.1, 0.1, 0.2, 0.3))
    assert detection.label == "person"
    with pytest.raises(ValueError): Detection(1.0, "person", 0.9, (0.9, 0.1, 0.2, 0.3))

def test_smart_edit_rules_create_suggestions_not_timeline_mutations():
    from ai.edit_plans.rules import highlight_edit_plan
    from ai.highlights.scoring import HighlightCandidate
    from ai.models import TimeRange
    candidate = HighlightCandidate(TimeRange(2.0, 4.0), 0.9, ("motion=0.90",))
    plan = highlight_edit_plan("smart-1", "asset-1", [candidate], 30, 1, MODEL)
    assert plan.suggestions[0].timeline_position == 60
    assert plan.suggestions[0].operation == "highlight"
    assert plan.state is PlanState.PROPOSED
