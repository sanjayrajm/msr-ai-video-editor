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
    monkeypatch.setattr(
        "ui.ai_assistant.panel.QStandardPaths.writableLocation",
        staticmethod(lambda *_args: str(tmp_path / "app-data")),
    )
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


def test_ai_panel_does_not_start_transcription_without_selected_model(tmp_path, monkeypatch, app):
    monkeypatch.setattr(
        "ui.ai_assistant.panel.QStandardPaths.writableLocation",
        staticmethod(lambda *_args: str(tmp_path / "isolated-app-data")),
    )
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


def test_ai_panel_restores_selected_local_whisper_model_after_restart(tmp_path, monkeypatch, app):
    model_dir = tmp_path / "models" / "base"
    model_dir.mkdir(parents=True)
    monkeypatch.setattr(
        "ui.ai_assistant.panel.QStandardPaths.writableLocation",
        staticmethod(lambda *_args: str(tmp_path / "app-data")),
    )
    monkeypatch.setattr(
        QFileDialog,
        "getExistingDirectory",
        staticmethod(lambda *_args, **_kwargs: str(model_dir)),
    )

    first_panel = AIAssistantPanel()
    first_panel.select_whisper_model()
    first_panel.shutdown()
    first_panel.close()

    restored_panel = AIAssistantPanel()
    try:
        assert restored_panel.selected_whisper_model_path == str(model_dir.resolve())
        assert "base" in restored_panel.model_status.text()
        models = restored_panel.model_registry.list_models(local_only=True, provider="Whisper")
        assert len(models) == 1
        assert models[0].notes == str(model_dir.resolve())
    finally:
        restored_panel.shutdown()
        restored_panel.close()


def test_ai_panel_ignores_missing_persisted_whisper_model_folder(tmp_path, monkeypatch, app):
    app_data = tmp_path / "app-data"
    app_data.mkdir()
    (app_data / "whisper-model.json").write_text(
        __import__("json").dumps({"path": str(tmp_path / "missing-model")}),
        encoding="utf-8",
    )
    monkeypatch.setattr(
        "ui.ai_assistant.panel.QStandardPaths.writableLocation",
        staticmethod(lambda *_args: str(app_data)),
    )

    panel = AIAssistantPanel()
    try:
        assert panel.selected_whisper_model_path is None
        assert panel.model_status.text() == "Whisper model: not selected"
        assert panel.model_registry.list_models(local_only=True, provider="Whisper") == []
    finally:
        panel.shutdown()
        panel.close()


def test_ai_panel_catalog_lists_and_filters_registered_models(tmp_path, monkeypatch, app):
    monkeypatch.setattr(
        "ui.ai_assistant.panel.QStandardPaths.writableLocation",
        staticmethod(lambda *_args: str(tmp_path / "catalog-app-data")),
    )
    model_dir = tmp_path / "whisper-base"
    model_dir.mkdir()
    monkeypatch.setattr(
        QFileDialog,
        "getExistingDirectory",
        staticmethod(lambda *_args, **_kwargs: str(model_dir)),
    )
    panel = AIAssistantPanel()
    try:
        panel.select_whisper_model()
        assert panel.model_catalog.count() == 1
        assert "Whisper" in panel.model_catalog.item(0).text()
        panel.model_catalog.setCurrentRow(0)
        assert "User-supplied" in panel.model_details.text()
        panel.model_provider_filter.setCurrentText("Whisper")
        assert panel.model_catalog.count() == 1
        panel.model_provider_filter.setCurrentText("All providers")
        assert panel.model_catalog.count() == 1
    finally:
        panel.shutdown()
        panel.close()


def test_ai_panel_removes_model_registration_without_deleting_model_files(tmp_path, monkeypatch, app):
    monkeypatch.setattr(
        "ui.ai_assistant.panel.QStandardPaths.writableLocation",
        staticmethod(lambda *_args: str(tmp_path / "remove-app-data")),
    )
    model_dir = tmp_path / "whisper-model"
    model_dir.mkdir()
    monkeypatch.setattr(
        QFileDialog,
        "getExistingDirectory",
        staticmethod(lambda *_args, **_kwargs: str(model_dir)),
    )
    panel = AIAssistantPanel()
    try:
        panel.select_whisper_model()
        panel.model_catalog.setCurrentRow(0)
        panel.remove_selected_model()
        assert panel.model_catalog.count() == 0
        assert panel.selected_whisper_model_path is None
        assert model_dir.is_dir()
        assert not panel.model_config_path.exists()
    finally:
        panel.shutdown()
        panel.close()
