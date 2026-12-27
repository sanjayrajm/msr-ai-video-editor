"""Composition root for application services."""
from __future__ import annotations

from pathlib import Path

from core.config.settings import SettingsService
from core.events.bus import EventBus
from core.logging.setup import configure_logging
from project.service import ProjectService
from storage.database.connection import Database
from storage.database.migrations import migrate
from system.diagnostics import DiagnosticsService
from ui.shell.main_window import MainWindow


class ApplicationBootstrap:
    def __init__(self) -> None:
        self.settings = None
        self.database = None
        self.window = None

    def start(self) -> MainWindow:
        settings_service = SettingsService()
        settings = settings_service.load()
        configure_logging(settings.data_dir / "logs")
        self.settings = settings
        self.database = Database(settings.data_dir / "msr_editor.sqlite3")
        migrate(self.database)
        events = EventBus()
        projects = ProjectService(settings, self.database, events)
        diagnostics = DiagnosticsService(settings)
        self.window = MainWindow(settings_service, projects, diagnostics)
        return self.window

    def shutdown(self) -> None:
        if self.database is not None:
            self.database.close()
            self.database = None
