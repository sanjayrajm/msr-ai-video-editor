"""Main desktop shell with media browser, preview and timeline workspaces."""
from pathlib import Path
import logging
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFileDialog,QInputDialog,QLabel,QListWidget,QMainWindow,QMessageBox,QPushButton,QStatusBar,QVBoxLayout,QWidget,QTabWidget,QHBoxLayout
from ui.shell.dialogs import AboutDialog,SettingsDialog
from ui.shell.theme import DARK_STYLESHEET,LIGHT_STYLESHEET
from ui.media_browser.panel import MediaBrowserPanel
from ui.preview.player import PreviewPlayer
from ui.timeline.panel import TimelinePanel
from ui.ai_assistant.panel import AIAssistantPanel
from ui.creative_studio.panel import CreativeStudioPanel
from ui.creative_studio.subtitle_title_panel import SubtitleTitlePanel
from ui.creative_studio.thumbnail_panel import ThumbnailCreatorPanel
from ui.creative_studio.effects_transition_panel import EffectsTransitionsPanel
from ui.creative_studio.audio_crossfade_panel import AudioCrossfadePanel
from ui.creative_studio.audio_workflow_panel import AudioWorkflowPanel\nfrom ui.creative_studio.audio_studio_panel import AudioStudioPanel
logger=logging.getLogger(__name__)

class MainWindow(QMainWindow):
    def __init__(self,settings_service,projects,diagnostics,media_repository=None,media_importer=None):
        super().__init__(); self.settings_service=settings_service; self.settings=settings_service.load()
        self.projects=projects; self.diagnostics=diagnostics; self.media_repository=media_repository; self.media_importer=media_importer
        self.setWindowTitle("MSR AI Video Editor"); self.resize(1360,850); self.setMinimumSize(1000,650)
        central=QWidget(); root=QVBoxLayout(central)
        root.addWidget(QLabel("<h1>MSR AI Video Editor</h1><p>Editing workspace · Creative Studio + AI</p>"))
        actions=QHBoxLayout()
        for label,callback in [("New Project",self._new_project),("Open Project",self._open_project),("Save Project",self._save_project),("Settings",self._settings),("System Diagnostics",self._diagnostics),("About",self._about)]:
            button=QPushButton(label); button.clicked.connect(callback); actions.addWidget(button)
        root.addLayout(actions); self.tabs=QTabWidget(); root.addWidget(self.tabs,1)
        project_page=QWidget(); pl=QVBoxLayout(project_page); pl.addWidget(QLabel("Recent projects")); self.recent_list=QListWidget(); self.recent_list.itemDoubleClicked.connect(self._open_recent); pl.addWidget(self.recent_list,1); self.project_label=QLabel("No project open"); pl.addWidget(self.project_label); self.tabs.addTab(project_page,"Project")
        self.media_panel=MediaBrowserPanel(media_repository,media_importer) if media_repository and media_importer else QWidget()
        self.preview=PreviewPlayer(); media_page=QWidget(); ml=QVBoxLayout(media_page); ml.addWidget(self.media_panel,3); ml.addWidget(self.preview,2); self.tabs.addTab(media_page,"Media & Preview")
        self.timeline_panel=TimelinePanel(media_repository) if media_repository else QWidget(); self.tabs.addTab(self.timeline_panel,"Timeline")
        self.ai_panel=AIAssistantPanel(self, self.timeline_panel.apply_ai_plan if hasattr(self.timeline_panel, "apply_ai_plan") else None, lambda: self.media_repository.list_for_project(self.projects.current.id) if self.media_repository and self.projects.current else [], lambda: getattr(self.timeline_panel, "sequence", None)); self.tabs.addTab(self.ai_panel,"AI Assistant")
        self.creative_panel=CreativeStudioPanel(self)
        self.tabs.addTab(self.creative_panel,"Creative Studio")
        self.effects_transitions_panel=EffectsTransitionsPanel(self)
        self.tabs.addTab(self.effects_transitions_panel,"Effects & Transitions")
        self.audio_crossfade_panel=AudioCrossfadePanel(self)
        self.tabs.addTab(self.audio_crossfade_panel,"Audio Crossfade")
        self.audio_workflow_panel=AudioWorkflowPanel(self)
        self.tabs.addTab(self.audio_workflow_panel,"Audio Intelligence & SFX")\n        self.audio_studio_panel=AudioStudioPanel(self)\n        self.tabs.addTab(self.audio_studio_panel,"Audio Studio · Phase 02B")
        self.subtitle_title_panel=SubtitleTitlePanel(self)
        self.tabs.addTab(self.subtitle_title_panel,"Subtitles & Titles")
        self.thumbnail_panel=ThumbnailCreatorPanel(self)
        self.tabs.addTab(self.thumbnail_panel,"Thumbnail Creator")
        if hasattr(self.media_panel,"asset_selected"): self.media_panel.asset_selected.connect(self.preview.open_media)
        self.setCentralWidget(central); self.setStatusBar(QStatusBar()); self.statusBar().showMessage("Ready")
        self._apply_theme(); self._refresh_recent(); self.timer=QTimer(self); self.timer.timeout.connect(self._autosave); self.timer.start(self.settings.autosave_interval_seconds*1000); self._check_recovery()
    def _check_recovery(self):
        snapshots=self.projects.find_recovery()
        if not snapshots: return
        snapshot=snapshots[0]; choice=QMessageBox.question(self,"Recover autosave","A valid autosave snapshot was found. Restore it as a new project file?",QMessageBox.StandardButton.Yes|QMessageBox.StandardButton.No)
        if choice!=QMessageBox.StandardButton.Yes: return
        suggested=Path.home()/(snapshot.stem.replace(".autosave","")+"_recovered.msrproj")
        target,_=QFileDialog.getSaveFileName(self,"Save recovered project",str(suggested),"MSR Project (*.msrproj)")
        if target:
            try: self._show_project(self.projects.recover(snapshot,Path(target)).name)
            except Exception as exc: QMessageBox.critical(self,"Recovery failed",str(exc))
    def _apply_theme(self): self.setStyleSheet(DARK_STYLESHEET if self.settings.theme=="dark" else LIGHT_STYLESHEET)
    def _refresh_recent(self):
        self.recent_list.clear()
        for item in self.projects.recent(): self.recent_list.addItem(f'{item["name"]}  —  {item["file_path"]}')
    def _new_project(self):
        name,ok=QInputDialog.getText(self,"New project","Project name:")
        if not ok or not name.strip(): return
        path,_=QFileDialog.getSaveFileName(self,"Save project",str(Path.home()/f"{name.strip()}.msrproj"),"MSR Project (*.msrproj)")
        if path:
            try: self._show_project(self.projects.create(name,Path(path)).name)
            except Exception as exc: QMessageBox.critical(self,"Project creation failed",str(exc))
    def _open_project(self):
        path,_=QFileDialog.getOpenFileName(self,"Open project",str(Path.home()),"MSR Project (*.msrproj)")
        if path:
            try: self._show_project(self.projects.open(Path(path)).name)
            except Exception as exc: QMessageBox.critical(self,"Cannot open project",str(exc))
    def _open_recent(self,item):
        path=item.text().split("  —  ",1)[-1]
        try: self._show_project(self.projects.open(Path(path)).name)
        except Exception as exc: QMessageBox.warning(self,"Recent project unavailable",str(exc))
    def _save_timeline(self):
        if hasattr(self,"timeline_panel") and hasattr(self.timeline_panel,"save_to_project"): self.timeline_panel.save_to_project()
    def _save_creative_settings(self):
        if self.projects.current is None: return
        from project.creative_settings import capture_creative_settings
        self.projects.current.creative_settings=capture_creative_settings(self)
    def _save_project(self):
        try:
            self._save_timeline(); self._save_creative_settings(); self.projects.save(); self.statusBar().showMessage("Project saved",3000); self._refresh_recent()
        except Exception as exc: QMessageBox.warning(self,"Project not saved",str(exc))
    def _show_project(self,name):
        self.project_label.setText(f"Current project: {name}")
        if self.projects.current and hasattr(self.media_panel,"set_project"): self.media_panel.set_project(self.projects.current.id)
        if self.projects.current and hasattr(self.timeline_panel,"set_project"): self.timeline_panel.set_project(self.projects.current)
        if self.projects.current:
            from project.creative_settings import restore_creative_settings
            restore_creative_settings(self,self.projects.current.creative_settings)
        self.statusBar().showMessage(f"Opened project: {name}",4000); self._refresh_recent()
    def _autosave(self):
        try: self._save_timeline(); self._save_creative_settings(); self.projects.autosave()
        except Exception: logger.exception("Autosave failed")
    def _settings(self):
        dialog=SettingsDialog(self.settings,self)
        if dialog.exec():
            try: self.settings=self.settings_service.update(dialog.values()); self.timer.start(self.settings.autosave_interval_seconds*1000); self._apply_theme()
            except Exception as exc: QMessageBox.warning(self,"Settings not saved",str(exc))
    def _diagnostics(self): QMessageBox.information(self,"System diagnostics","\n".join(f"{k}: {v}" for k,v in self.diagnostics.inspect_environment().items()))
    def _about(self): AboutDialog(self).exec()
    def closeEvent(self,event):
        if self.projects.current is not None:
            choice=QMessageBox.question(self,"Close project","Save the current project before closing?",QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel)
            if choice==QMessageBox.StandardButton.Cancel: event.ignore(); return
            if choice==QMessageBox.StandardButton.Save:
                try: self._save_timeline(); self._save_creative_settings(); self.projects.save()
                except Exception as exc: QMessageBox.critical(self,"Save failed",str(exc)); event.ignore(); return
        self.projects.close(); self.ai_panel.shutdown(); event.accept()
