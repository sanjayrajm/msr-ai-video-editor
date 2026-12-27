"""Main desktop shell and project actions."""
from pathlib import Path
import logging
from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QFileDialog,QInputDialog,QLabel,QListWidget,QMainWindow,QMessageBox,QPushButton,QStatusBar,QVBoxLayout,QWidget
from ui.shell.dialogs import AboutDialog,SettingsDialog
from ui.shell.theme import DARK_STYLESHEET,LIGHT_STYLESHEET
logger=logging.getLogger(__name__)

class MainWindow(QMainWindow):
    def __init__(self,settings_service,projects,diagnostics):
        super().__init__(); self.settings_service=settings_service; self.settings=settings_service.load()
        self.projects=projects; self.diagnostics=diagnostics
        self.setWindowTitle("MSR AI Video Editor"); self.resize(1180,760); self.setMinimumSize(900,600)
        central=QWidget(); layout=QVBoxLayout(central)
        layout.addWidget(QLabel("<h1>MSR AI Video Editor</h1><p>Project workspace · Phase 01 foundation</p>"))
        for label,callback in [("New Project",self._new_project),("Open Project",self._open_project),
                               ("Save Project",self._save_project),("Settings",self._settings),
                               ("System Diagnostics",self._diagnostics),("About",self._about)]:
            button=QPushButton(label); button.clicked.connect(callback); layout.addWidget(button)
        layout.addWidget(QLabel("Recent projects")); self.recent_list=QListWidget()
        self.recent_list.itemDoubleClicked.connect(self._open_recent); layout.addWidget(self.recent_list,1)
        self.project_label=QLabel("No project open"); layout.addWidget(self.project_label)
        self.setCentralWidget(central); self.setStatusBar(QStatusBar()); self.statusBar().showMessage("Ready")
        self._apply_theme(); self._refresh_recent()
        self.timer=QTimer(self); self.timer.timeout.connect(self._autosave); self.timer.start(self.settings.autosave_interval_seconds*1000)
        self._check_recovery()


    def _check_recovery(self):
        snapshots = self.projects.find_recovery()
        if not snapshots:
            return
        snapshot = snapshots[0]
        choice = QMessageBox.question(
            self, "Recover autosave",
            "A valid autosave snapshot was found from a previous session. Restore it as a new project file?",
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No
        )
        if choice != QMessageBox.StandardButton.Yes:
            return
        suggested = Path.home() / (snapshot.stem.replace(".autosave", "") + "_recovered.msrproj")
        target, _ = QFileDialog.getSaveFileName(
            self, "Save recovered project", str(suggested), "MSR Project (*.msrproj)"
        )
        if not target:
            return
        try:
            project = self.projects.recover(snapshot, Path(target))
            self._show_project(project.name)
        except Exception as exc:
            QMessageBox.critical(self, "Recovery failed", str(exc))

    def _apply_theme(self): self.setStyleSheet(DARK_STYLESHEET if self.settings.theme=="dark" else LIGHT_STYLESHEET)
    def _refresh_recent(self):
        self.recent_list.clear()
        for item in self.projects.recent(): self.recent_list.addItem(f'{item["name"]}  —  {item["file_path"]}')
    def _new_project(self):
        name,ok=QInputDialog.getText(self,"New project","Project name:")
        if not ok or not name.strip(): return
        path,_=QFileDialog.getSaveFileName(self,"Save project",str(Path.home()/f"{name.strip()}.msrproj"),"MSR Project (*.msrproj)")
        if not path: return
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
    def _save_project(self):
        try: self.projects.save(); self.statusBar().showMessage("Project saved",3000); self._refresh_recent()
        except Exception as exc: QMessageBox.warning(self,"Save unavailable",str(exc))
    def _show_project(self,name):
        self.project_label.setText(f"Current project: {name}"); self.statusBar().showMessage(f"Opened project: {name}",4000); self._refresh_recent()
    def _autosave(self):
        try: self.projects.autosave()
        except Exception: logger.exception("Autosave failed")
    def _settings(self):
        dialog=SettingsDialog(self.settings,self)
        if dialog.exec():
            try:
                self.settings=self.settings_service.update(dialog.values())
                self.timer.start(self.settings.autosave_interval_seconds*1000); self._apply_theme()
            except Exception as exc: QMessageBox.warning(self,"Settings not saved",str(exc))
    def _diagnostics(self):
        report=self.diagnostics.inspect_environment()
        QMessageBox.information(self,"System diagnostics","\n".join(f"{k}: {v}" for k,v in report.items()))
    def _about(self): AboutDialog(self).exec()
    def closeEvent(self,event):
        if self.projects.current is not None:
            choice=QMessageBox.question(self,"Close project","Save the current project before closing?",
                QMessageBox.StandardButton.Save|QMessageBox.StandardButton.Discard|QMessageBox.StandardButton.Cancel)
            if choice==QMessageBox.StandardButton.Cancel: event.ignore(); return
            if choice==QMessageBox.StandardButton.Save:
                try: self.projects.save()
                except Exception as exc: QMessageBox.critical(self,"Save failed",str(exc)); event.ignore(); return
        self.projects.close(); event.accept()
