"""Simple desktop UI for rendering a linear crossfade between two audio files."""
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QFileDialog,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from creative.audio.crossfade import AudioCrossfadeSettings
from creative.render import CreativeRenderError, render_audio_crossfade


class AudioCrossfadePanel(QWidget):
    """Choose two audio files, adjust overlap duration, and render an M4A."""

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.addWidget(QLabel(
            "<h2>Audio Crossfade</h2>"
            "<p>Blend the end of one audio file into the beginning of another.</p>"
        ))

        group = QGroupBox("Linear audio crossfade")
        form = QFormLayout(group)
        self.first_button = QPushButton("Choose first audio…")
        self.first_button.clicked.connect(self.choose_first)
        self.first_label = QLabel("No file selected")
        first_row = QHBoxLayout()
        first_row.addWidget(self.first_button)
        first_row.addWidget(self.first_label, 1)
        form.addRow("First audio", first_row)

        self.second_button = QPushButton("Choose second audio…")
        self.second_button.clicked.connect(self.choose_second)
        self.second_label = QLabel("No file selected")
        second_row = QHBoxLayout()
        second_row.addWidget(self.second_button)
        second_row.addWidget(self.second_label, 1)
        form.addRow("Second audio", second_row)

        self.duration_slider = QSlider(Qt.Orientation.Horizontal)
        self.duration_slider.setRange(1, 100)
        self.duration_slider.setValue(10)
        self.duration_slider.setTickInterval(10)
        self.duration_slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.duration_label = QLabel("1.0 seconds")
        self.duration_slider.valueChanged.connect(self.update_duration_label)
        duration_row = QHBoxLayout()
        duration_row.addWidget(self.duration_slider, 1)
        duration_row.addWidget(self.duration_label)
        form.addRow("Crossfade duration", duration_row)

        self.render_button = QPushButton("Render audio crossfade…")
        self.render_button.clicked.connect(self.render_crossfade)
        form.addRow(self.render_button)
        root.addWidget(group)
        self.status = QLabel("Default: 1.0 second · Linear fade · Original files are preserved.")
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        root.addStretch(1)

        self.first_source: str | None = None
        self.second_source: str | None = None

    @staticmethod
    def _audio_filter() -> str:
        return (
            "Audio files (*.wav *.mp3 *.m4a *.aac *.flac *.ogg *.opus *.wma);;"
            "All files (*)"
        )

    def choose_first(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose first audio file", "", self._audio_filter()
        )
        if path:
            self.first_source = path
            self.first_label.setText(Path(path).name)

    def choose_second(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, "Choose second audio file", "", self._audio_filter()
        )
        if path:
            self.second_source = path
            self.second_label.setText(Path(path).name)

    def update_duration_label(self, value: int) -> None:
        self.duration_label.setText(f"{value / 10:.1f} seconds")

    def render_crossfade(self) -> None:
        if not self.first_source or not self.second_source:
            QMessageBox.information(
                self, "Choose audio files", "Select both audio source files first."
            )
            return
        suggested = str(
            Path(self.first_source).with_name(
                Path(self.first_source).stem + "_crossfade.m4a"
            )
        )
        destination, _ = QFileDialog.getSaveFileName(
            self, "Save crossfaded audio", suggested, "M4A audio (*.m4a)"
        )
        if not destination:
            return
        if Path(destination).suffix.lower() != ".m4a":
            destination += ".m4a"
        settings = AudioCrossfadeSettings(self.duration_slider.value() / 10)
        try:
            result = render_audio_crossfade(
                self.first_source, self.second_source, destination, settings
            )
            self.status.setText(
                f"Crossfade complete · {settings.duration_seconds:.1f} seconds · {result}"
            )
            QMessageBox.information(
                self, "Crossfade complete", f"Crossfaded audio saved to:\n{result}"
            )
        except (CreativeRenderError, ValueError) as exc:
            QMessageBox.warning(self, "Crossfade failed", str(exc))
