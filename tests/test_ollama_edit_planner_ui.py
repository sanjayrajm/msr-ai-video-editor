"""Ollama edit-planning UI integration tests."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QApplication

from ai.models import ModelInfo
from ui.ai_assistant.panel import AIAssistantPanel


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    yield instance


def test_ollama_controls_only_offer_registered_local_ollama_models(tmp_path, monkeypatch, app):
    monkeypatch.setattr(QStandardPaths, "writableLocation",
                        staticmethod(lambda _location: str(tmp_path)))
    panel = AIAssistantPanel()
    try:
        panel.model_registry.register(ModelInfo(
            "ollama:qwen2.5", "qwen2.5", "local", "Ollama",
            "Verify license", ("cpu",), True, "Installed locally",
        ))
        panel.model_registry.register(ModelInfo(
            "remote:gpt", "Remote model", "latest", "Cloud",
            "Provider terms", ("cpu",), False, "Remote",
        ))
        panel.refresh_ollama_model_choices()
        assert panel.ollama_model.count() == 1
        assert panel.ollama_model.itemData(0) == "ollama:qwen2.5"
        assert panel.analysis_summary.placeholderText()
        assert panel.editing_goal.placeholderText()
        assert panel.generate_ollama_plan_button.isEnabled()
    finally:
        panel.shutdown()
        panel.close()


def test_generate_plan_requires_discovered_local_model(tmp_path, monkeypatch, app):
    monkeypatch.setattr(QStandardPaths, "writableLocation",
                        staticmethod(lambda _location: str(tmp_path)))
    messages = []
    monkeypatch.setattr("ui.ai_assistant.panel.QMessageBox.information",
                        lambda *args: messages.append(args[2]))
    panel = AIAssistantPanel()
    try:
        panel.analysis_summary.setText("Two scene changes and a clear voiceover.")
        panel.editing_goal.setText("Create a concise product promo.")
        panel.generate_ollama_plan()
        assert messages
        assert "already-installed local Ollama model" in messages[0]
    finally:
        panel.shutdown()
        panel.close()


def test_ollama_plan_generation_runs_in_background_and_persists_proposal(tmp_path, monkeypatch, app):
    from types import SimpleNamespace
    from ai.edit_plans.plans import EditPlan, EditSuggestion
    from ai.orchestrator.manager import JobState
    import time
    import ai.providers.ollama_edit_planner as planner_module

    monkeypatch.setattr(QStandardPaths, "writableLocation",
                        staticmethod(lambda _location: str(tmp_path)))
    asset = SimpleNamespace(id="asset-1", metadata=SimpleNamespace(duration=120.0))
    model = ModelInfo("ollama:qwen2.5", "qwen2.5", "local", "Ollama",
                      "Verify license", ("cpu",), True, "Installed locally")

    class FakePlanner:
        def __init__(self, selected_model):
            assert selected_model.id == model.id

        def create_plan(self, *, assets, analysis_summary, editing_goal):
            assert assets == {"asset-1": 120.0}
            assert analysis_summary == "Two scene changes."
            assert editing_goal == "Create a short promo."
            return EditPlan("generated-plan", [
                EditSuggestion("asset-1", 2.0, 5.0, 0, "highlight", "Strong moment", .9)
            ], model)

    monkeypatch.setattr(planner_module, "OllamaEditPlanner", FakePlanner)
    panel = AIAssistantPanel(asset_provider=lambda: [asset])
    try:
        panel.model_registry.register(model)
        panel.refresh_ollama_model_choices()
        panel.analysis_summary.setText("Two scene changes.")
        panel.editing_goal.setText("Create a short promo.")
        panel.generate_ollama_plan()
        assert not panel.generate_ollama_plan_button.isEnabled()

        deadline = time.monotonic() + 3
        snapshots = panel.manager.list_jobs()
        while snapshots and snapshots[0].state not in {
            JobState.SUCCEEDED, JobState.FAILED, JobState.CANCELLED
        } and time.monotonic() < deadline:
            time.sleep(.01)
            snapshots = panel.manager.list_jobs()

        assert snapshots[0].state is JobState.SUCCEEDED
        panel.refresh_jobs()
        assert "generated-plan" in panel.plans
        assert panel.plan_list.count() == 1
        assert panel.plans["generated-plan"].state.value == "proposed"
        assert "Generated proposed plan" in panel.status.text()
        assert len(panel.history.list_plans()) == 1
        assert panel.generate_ollama_plan_button.isEnabled()
    finally:
        panel.shutdown()
        panel.close()


def test_restored_plan_can_be_approved_against_current_project_assets(tmp_path, monkeypatch, app):
    from types import SimpleNamespace
    from ai.edit_plans.plans import EditPlan, EditSuggestion, PlanState

    monkeypatch.setattr(QStandardPaths, "writableLocation",
                        staticmethod(lambda _location: str(tmp_path)))
    model = ModelInfo("ollama:qwen2.5", "qwen2.5", "local", "Ollama",
                      "Verify license", ("cpu",), True, "Installed locally")
    plan = EditPlan("restored-plan", [
        EditSuggestion("asset-1", 1.0, 4.0, 0, "insert", "Opening shot", .8)
    ], model)
    panel = AIAssistantPanel(asset_provider=lambda: [
        SimpleNamespace(id="asset-1", metadata=SimpleNamespace(duration=60.0))
    ])
    try:
        panel.add_plan(plan, {"asset-1"})
        panel.close()
        panel.shutdown()

        restored = AIAssistantPanel(asset_provider=lambda: [
            SimpleNamespace(id="asset-1", metadata=SimpleNamespace(duration=60.0))
        ])
        try:
            restored.plan_list.setCurrentRow(0)
            restored.approve_selected()
            assert restored.plans["restored-plan"].state is PlanState.APPROVED
            assert restored.history.list_plans()[0].state is PlanState.APPROVED
        finally:
            restored.shutdown()
            restored.close()
    finally:
        # The first panel was already shut down before constructing the restored view.
        pass
