"""AI Assistant local model selection UI tests."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QFileDialog

from ui.ai_assistant.panel import AIAssistantPanel


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    yield instance


def test_ai_panel_registers_and_selects_existing_local_whisper_model(tmp_path, monkeypatch, app):
    model_dir = tmp_path / "tiny.en"
    model_dir.mkdir()
    monkeypatch.setattr(
        QFileDialog,
        "getExistingDirectory",
        staticmethod(lambda *_args, **_kwargs: str(model_dir)),
    )

    panel = AIAssistantPanel()
    try:
        panel.select_whisper_model()

        assert panel.selected_whisper_model_path == str(model_dir.resolve())
        assert "tiny.en" in panel.model_status.text()
        registered = panel.model_registry.list_models(local_only=True, provider="Whisper")
        assert len(registered) == 1
        assert registered[0].name == "tiny.en"
        assert panel.model_registry.select(
            registered[0].id,
            local_only=True,
            available_hardware={"cpu"},
        ) == registered[0]
    finally:
        panel.shutdown()
        panel.close()


def test_ai_panel_does_not_start_transcription_without_selected_model(monkeypatch, app):
    messages = []
    monkeypatch.setattr(
        QFileDialog,
        "getOpenFileName",
        staticmethod(lambda *_args, **_kwargs: ("sample.wav", "")),
    )
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(
        QMessageBox,
        "information",
        staticmethod(lambda _parent, title, message: messages.append((title, message))),
    )

    panel = AIAssistantPanel()
    try:
        panel.transcribe_audio()
        assert messages
        assert "local Whisper model" in messages[0][1]
        assert panel.manager.list_jobs() == []
    finally:
        panel.shutdown()
        panel.close()
