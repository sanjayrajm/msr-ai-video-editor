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
