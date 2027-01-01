"""AI Assistant analysis-summary integration tests."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication

from ai.models import JobState
from ai.speech.transcription import TranscriptSegment, Transcription
from ai.models import ModelInfo
from ai.scene_detection.detector import SceneBoundary
from ui.ai_assistant.panel import AIAssistantPanel


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    yield instance


def test_ai_panel_loads_latest_scene_and_transcription_results(tmp_path, monkeypatch, app):
    monkeypatch.setattr(
        "ui.ai_assistant.panel.QStandardPaths.writableLocation",
        staticmethod(lambda *_args: str(tmp_path)),
    )
    model = ModelInfo("fixture", "Fixture", "1", "test", "MIT")
    transcript = Transcription(
        "asset-1", "en",
        (TranscriptSegment("Welcome to the demo", 1.0, 2.5),),
        model,
    )
    jobs = [
        SimpleNamespace(state=JobState.SUCCEEDED,
                        result=[SceneBoundary(3.25, 0.91), SceneBoundary(8.5, 0.72)]),
        SimpleNamespace(state=JobState.SUCCEEDED, result=transcript),
    ]
    panel = AIAssistantPanel()
    try:
        panel.manager.list_jobs = lambda: jobs
        panel.use_latest_analysis()
        summary = panel.analysis_summary.text()
        assert "Scene detection: 2 cut(s)" in summary
        assert "3.25s (confidence 0.91)" in summary
        assert "Transcription: asset_id=asset-1; language=en" in summary
        assert "1.00-2.50s: Welcome to the demo" in summary
        assert "asset-1" not in summary
        assert str(tmp_path) not in summary
        assert "media paths and bytes are excluded" in panel.status.text()
    finally:
        panel.shutdown()
        panel.close()


def test_ai_panel_reports_when_no_analysis_results_exist(tmp_path, monkeypatch, app):
    monkeypatch.setattr(
        "ui.ai_assistant.panel.QStandardPaths.writableLocation",
        staticmethod(lambda *_args: str(tmp_path / "empty")),
    )
    panel = AIAssistantPanel()
    try:
        panel.manager.list_jobs = lambda: []
        panel.use_latest_analysis()
        assert panel.analysis_summary.text() == ""
        assert "No completed scene-detection or transcription results" in panel.status.text()
    finally:
        panel.shutdown()
        panel.close()



def test_ai_panel_skips_analysis_for_assets_not_in_current_project(tmp_path, monkeypatch, app):
    monkeypatch.setattr(
        "ui.ai_assistant.panel.QStandardPaths.writableLocation",
        staticmethod(lambda *_args: str(tmp_path / "stale")),
    )
    model = ModelInfo("fixture-stale", "Fixture", "1", "test", "MIT")
    transcript = Transcription(
        "removed-asset", "en",
        (TranscriptSegment("Old transcript", 0.0, 1.0),),
        model,
    )
    stale_scene = SimpleNamespace(
        name="Scene detection · removed.mp4",
        state=JobState.SUCCEEDED,
        result=[SceneBoundary(1.5, 0.8)],
    )
    stale_transcript = SimpleNamespace(state=JobState.SUCCEEDED, result=transcript)
    asset = SimpleNamespace(id="current-asset", original_path="/project/current.mp4")
    panel = AIAssistantPanel(asset_provider=lambda: [asset])
    try:
        panel.manager.list_jobs = lambda: [stale_scene, stale_transcript]
        panel.use_latest_analysis()
        summary = panel.analysis_summary.text()
        assert "could not be matched to current project media" in summary
        assert "asset no longer in the project" in summary
        assert "Old transcript" not in summary
    finally:
        panel.shutdown()
        panel.close()
