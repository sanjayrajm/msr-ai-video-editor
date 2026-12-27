"""Settings and About dialogs."""
from PySide6.QtWidgets import QComboBox,QDialog,QDialogButtonBox,QFormLayout,QLabel,QSpinBox,QVBoxLayout

class SettingsDialog(QDialog):
    def __init__(self,settings,parent=None):
        super().__init__(parent); self.setWindowTitle("Settings")
        self.theme=QComboBox(); self.theme.addItems(["dark","light"]); self.theme.setCurrentText(settings.theme)
        self.autosave=QSpinBox(); self.autosave.setRange(10,3600); self.autosave.setValue(settings.autosave_interval_seconds)
        self.backups=QSpinBox(); self.backups.setRange(1,50); self.backups.setValue(settings.backup_count)
        form=QFormLayout(); form.addRow("Theme",self.theme); form.addRow("Autosave interval (seconds)",self.autosave); form.addRow("Backup copies",self.backups)
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Save|QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(self.accept); buttons.rejected.connect(self.reject)
        layout=QVBoxLayout(self); layout.addLayout(form); layout.addWidget(buttons)
    def values(self): return {"theme":self.theme.currentText(),"autosave_interval_seconds":self.autosave.value(),"backup_count":self.backups.value()}

class AboutDialog(QDialog):
    def __init__(self,parent=None):
        super().__init__(parent); self.setWindowTitle("About MSR AI Video Editor")
        layout=QVBoxLayout(self); layout.addWidget(QLabel("<h2>MSR AI Video Editor</h2><p>Local-first, non-destructive video editing workspace.</p><p>MSR Tech · Phase 01 · Version 0.1.0</p>"))
        buttons=QDialogButtonBox(QDialogButtonBox.StandardButton.Close); buttons.rejected.connect(self.reject); layout.addWidget(buttons)
