"""SFX catalog browser, local preview and voice enhancement UI."""
from __future__ import annotations
from pathlib import Path
from PySide6.QtCore import QUrl
from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
from PySide6.QtWidgets import (QComboBox, QFileDialog, QFormLayout, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QMessageBox, QPushButton,
    QDoubleSpinBox, QVBoxLayout, QWidget)
from creative.assets import AssetCatalog
from creative.audio.runtime import AudioRuntimeError, render_voice_enhanced
from creative.audio.sfx import SFXCatalog, SFXCategory
from creative.audio.voice import VoiceEnhancementSettings

class AudioWorkflowPanel(QWidget):
    """Local rights-aware SFX browser and non-destructive voice-enhancement workspace."""
    def __init__(self, parent=None, catalog_directory: str | Path | None = None):
        super().__init__(parent)
        self.catalog = SFXCatalog(AssetCatalog(catalog_directory or Path.home()/".msr-video-editor"/"assets"))
        self.player = QMediaPlayer(self)
        self.audio_output = QAudioOutput(self)
        self.player.setAudioOutput(self.audio_output)
        self.audio_output.setVolume(0.8)
        root = QVBoxLayout(self)
        root.addWidget(QLabel("<h2>Audio Intelligence & SFX</h2><p>Local, rights-aware audio tools</p>"))
        actions = QHBoxLayout()
        self.import_button = QPushButton("Import SFX…")
        self.import_button.clicked.connect(self.import_sfx)
        self.refresh_button = QPushButton("Refresh")
        self.refresh_button.clicked.connect(self.refresh)
        self.preview_button = QPushButton("Preview selected")
        self.preview_button.clicked.connect(self.preview_selected)
        self.stop_button = QPushButton("Stop")
        self.stop_button.clicked.connect(self.player.stop)
        for button in (self.import_button, self.refresh_button, self.preview_button, self.stop_button):
            actions.addWidget(button)
        root.addLayout(actions)
        filters = QHBoxLayout()
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search SFX name, author or source…")
        self.search.textChanged.connect(self.refresh)
        self.category = QComboBox()
        self.category.addItem("All categories", None)
        for item in SFXCategory:
            self.category.addItem(item.value.title(), item)
        self.category.currentIndexChanged.connect(self.refresh)
        filters.addWidget(self.search, 3)
        filters.addWidget(self.category, 1)
        root.addLayout(filters)
        self.items = QListWidget()
        self.items.itemDoubleClicked.connect(lambda _item: self.preview_selected())
        root.addWidget(self.items, 1)
        self.rights = QLabel("External assets remain review_required until their license is checked.")
        self.rights.setWordWrap(True)
        root.addWidget(self.rights)
        root.addWidget(QLabel("<h3>Voice enhancement</h3>"))
        form = QFormLayout()
        self.denoise = self._spin(0, 1, 0.5, 0.05)
        self.highpass = self._spin(20, 1000, 80, 10)
        self.lowpass = self._spin(1000, 20000, 16000, 100)
        self.threshold = self._spin(-60, 0, -18, 1)
        self.ratio = self._spin(1, 20, 3, 0.5)
        for label, widget in (("Denoise strength", self.denoise), ("High-pass (Hz)", self.highpass),
                              ("Low-pass (Hz)", self.lowpass), ("Compressor threshold (dB)", self.threshold),
                              ("Compressor ratio", self.ratio)):
            form.addRow(label, widget)
        root.addLayout(form)
        self.enhance_button = QPushButton("Enhance voice and export a copy…")
        self.enhance_button.clicked.connect(self.enhance_voice)
        root.addWidget(self.enhance_button)
        self.status = QLabel("Ready. Import original or licensed SFX to populate the browser.")
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        self.refresh()

    @staticmethod
    def _spin(minimum, maximum, value, step):
        control = QDoubleSpinBox()
        control.setRange(minimum, maximum)
        control.setValue(value)
        control.setSingleStep(step)
        control.setDecimals(2)
        return control

    def refresh(self, *_args):
        self.items.clear()
        try:
            records = self.catalog.search(self.search.text(), category=self.category.currentData())
            for item in records:
                rights = "CLEARED" if item.distribution_ready else "REVIEW REQUIRED"
                self.items.addItem(f"{item.asset.name} · {item.category.value} · {rights}")
                self.items.item(self.items.count()-1).setData(256, item.asset.asset_id)
            self.status.setText(f"{len(records)} SFX asset(s) in local catalog.")
        except Exception as exc:
            self.status.setText(f"Catalog error: {exc}")

    def import_sfx(self):
        paths, _ = QFileDialog.getOpenFileNames(self, "Import sound effects", "",
            "Audio files (*.wav *.mp3 *.m4a *.aac *.flac *.ogg *.opus);;All files (*)")
        for source in paths:
            name, ok = QInputDialog.getText(self, "SFX metadata", "Asset name:", text=Path(source).stem)
            if not ok or not name.strip():
                continue
            category, ok = QInputDialog.getItem(self, "SFX category", "Category:",
                [item.value for item in SFXCategory], 0, False)
            if not ok:
                continue
            author, ok = QInputDialog.getText(self, "SFX provenance", "Author / creator:")
            if not ok:
                continue
            license_id, ok = QInputDialog.getText(self, "SFX license", "License identifier:")
            if not ok or not license_id.strip():
                continue
            asset_id = "".join(ch.lower() if ch.isalnum() else "-" for ch in Path(source).stem).strip("-")
            asset_id = (asset_id[:70] or "sfx") + "-" + str(abs(hash(str(Path(source).resolve()))) % 100000)
            try:
                self.catalog.import_sfx(source, asset_id=asset_id, name=name.strip(),
                    category=SFXCategory(category), source="User import: " + Path(source).name,
                    author=author.strip() or "Unknown", license_id=license_id.strip(),
                    allowed_uses=("personal",), rights_status="review_required")
            except Exception as exc:
                QMessageBox.warning(self, "SFX import failed", f"{Path(source).name}: {exc}")
        self.refresh()

    def preview_selected(self):
        item = self.items.currentItem()
        if item is None:
            return
        try:
            record = self.catalog.assets.get(item.data(256))
            path = self.catalog.assets.directory / record.relative_path
            self.player.setSource(QUrl.fromLocalFile(str(path.resolve(strict=True))))
            self.player.play()
            self.status.setText(f"Previewing {record.name}")
        except Exception as exc:
            QMessageBox.warning(self, "Preview unavailable", str(exc))

    def enhance_voice(self):
        source, _ = QFileDialog.getOpenFileName(self, "Choose source audio or video", "",
            "Media (*.wav *.mp3 *.m4a *.aac *.flac *.ogg *.mp4 *.mov *.mkv);;All files (*)")
        if not source:
            return
        suggested = str(Path(source).with_name(Path(source).stem + "_enhanced" + Path(source).suffix))
        destination, _ = QFileDialog.getSaveFileName(self, "Save enhanced copy", suggested, "Media files (*)")
        if not destination:
            return
        try:
            settings = VoiceEnhancementSettings(self.denoise.value(), int(self.highpass.value()),
                int(self.lowpass.value()), self.threshold.value(), self.ratio.value())
            result = render_voice_enhanced(source, destination, settings)
            self.status.setText(f"Voice-enhanced copy saved: {result}")
            QMessageBox.information(self, "Enhancement complete", f"Saved a new file:\n{result}")
        except (ValueError, AudioRuntimeError) as exc:
            QMessageBox.warning(self, "Audio processing failed", str(exc))
        except Exception as exc:
            QMessageBox.critical(self, "Unexpected audio error", str(exc))
