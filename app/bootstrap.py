"""Composition root for application services."""
from core.config.settings import SettingsService
from core.events.bus import EventBus
from core.logging.setup import configure_logging
from project.service import ProjectService
from storage.database.connection import Database
from storage.database.migrations import migrate
from system.diagnostics import DiagnosticsService
from media.probe.service import MediaProbe
from media.repository import MediaRepository
from media.importer.service import MediaImporter
from ui.shell.main_window import MainWindow

class ApplicationBootstrap:
    def __init__(self): self.settings=None; self.database=None; self.window=None
    def start(self):
        settings_service=SettingsService(); settings=settings_service.load()
        configure_logging(settings.data_dir/"logs"); self.settings=settings
        self.database=Database(settings.data_dir/"msr_editor.sqlite3"); migrate(self.database)
        events=EventBus(); projects=ProjectService(settings,self.database,events)
        diagnostics=DiagnosticsService(settings); media_repository=MediaRepository(self.database.connection)
        media_importer=MediaImporter(media_repository,MediaProbe())
        self.window=MainWindow(settings_service,projects,diagnostics,media_repository,media_importer)
        return self.window
    def shutdown(self):
        if self.database is not None: self.database.close(); self.database=None
