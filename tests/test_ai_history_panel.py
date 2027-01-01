"""AI Assistant history UI tests."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QStandardPaths
from PySide6.QtWidgets import QApplication

from ai.history.store import AIHistoryStore
from ai.models import JobSnapshot, JobState
from ui.ai_assistant.panel import AIAssistantPanel


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    yield instance


def test_ai_panel_restores_persisted_jobs_as_read_only_history(tmp_path, monkeypatch, app):
    monkeypatch.setattr(
        QStandardPaths,
        "writableLocation",
        staticmethod(lambda _location: str(tmp_path)),
    )
    store = AIHistoryStore(tmp_path / "ai-history.sqlite3")
    store.save_job(
        JobSnapshot(
            "historical-job",
            "Scene scan · source.mp4",
            JobState.FAILED,
            0.65,
            "Decode failed",
            2,
            error="bad frame",
        )
    )

    panel = AIAssistantPanel()
    try:
        panel.refresh_jobs()
        assert panel.jobs.count() == 1
        assert "history" in panel.jobs.item(0).text()
        assert "Scene scan" in panel.job_details.text()
        assert "History only" in panel.job_details.text()
        assert "cannot be resumed" in panel.job_details.text()
        assert "bad frame" in panel.job_details.text()
        panel.cancel_selected()
        assert panel.jobs.count() == 1
    finally:
        panel.shutdown()
        panel.close()
