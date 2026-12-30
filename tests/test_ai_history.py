import pytest\n\nfrom ai.history.store import AIHistoryStore
from ai.models import JobSnapshot, JobState, ModelInfo
from ai.edit_plans.plans import EditPlan, EditSuggestion, PlanState


def test_job_history_survives_store_reopen_and_omits_runtime_result(tmp_path):
    path = tmp_path / "state" / "ai-history.sqlite3"
    store = AIHistoryStore(path)
    store.save_job(JobSnapshot("job-1", "Scene scan", JobState.FAILED, .4,
                               "Decode failed", 2, result=object(), error="bad frame"))

    reopened = AIHistoryStore(path)
    jobs = reopened.list_jobs()
    assert len(jobs) == 1
    assert jobs[0]["id"] == "job-1"
    assert jobs[0]["state"] == "failed"
    assert jobs[0]["attempt"] == 2
    assert jobs[0]["error"] == "bad frame"
    assert "result" not in jobs[0]


def test_edit_plan_history_round_trips_model_suggestions_and_review_state(tmp_path):
    store = AIHistoryStore(tmp_path / "history.sqlite3")
    model = ModelInfo("whisper-local", "Whisper", "large-v3", "faster-whisper",
                      "MIT", ("cpu", "cuda"), True, "Local inference")
    plan = EditPlan("plan-1", [
        EditSuggestion("asset-1", 1.25, 3.5, 90, "highlight",
                       "High-energy moment", .92, ("Review cut",))
    ], model, warnings=["Check context"])
    plan.approve({"asset-1"}, {"asset-1": 10.0})
    store.save_plan(plan)

    restored = AIHistoryStore(tmp_path / "history.sqlite3").list_plans()[0]
    assert restored.id == plan.id
    assert restored.state is PlanState.APPROVED
    assert restored.model == model
    assert restored.suggestions == plan.suggestions
    assert restored.warnings == ["Check context"]


def test_history_rejects_invalid_job_progress_and_limit(tmp_path):
    store = AIHistoryStore(tmp_path / "history.sqlite3")
    with pytest.raises(ValueError):
        store.save_job(JobSnapshot("bad", "Bad", JobState.RUNNING, 2.0))
    with pytest.raises(ValueError):
        store.list_jobs(0)
