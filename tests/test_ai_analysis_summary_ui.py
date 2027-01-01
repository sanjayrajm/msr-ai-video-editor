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
        assert "Transcription: language=en" in summary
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
