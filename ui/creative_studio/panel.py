"""Creator-facing controls for color grading, LUT inspection and audio rendering."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtWidgets import (
    QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QMessageBox, QPushButton, QVBoxLayout, QWidget,
)

from creative.audio.filters import AudioSettings, build_audio_filter
from creative.color import ColorCorrection, build_color_filter
from creative.render import CreativeRenderError, render_audio
from creative.render.ffmpeg import render_with_color_grade
from creative.lut.cube import load_cube
from creative.effects.models import EffectInstance, EffectParameter
from creative.presets import EffectPreset, PresetStore


class CreativeStudioPanel(QWidget):
    """A first usable UI for creative engine features; rendering stays non-destructive."""

    def __init__(self, parent=None, preset_directory: str | Path | None = None):
        super().__init__(parent)
        self.loaded_lut = None
        self.loaded_lut_path: Path | None = None
        self.preset_store = PresetStore(preset_directory or Path.home() / ".msr-video-editor" / "presets")
        root = QVBoxLayout(self)
        root.addWidget(QLabel("<h2>Creative Studio</h2><p>Color grading · LUT inspection · audio processing</p>"))

        color_group = QGroupBox("Color correction")
        color_form = QFormLayout(color_group)
        self.exposure = self._spin(-4, 4, 0, 0.1)
        self.contrast = self._spin(0, 3, 1, 0.05)
        self.saturation = self._spin(0, 3, 1, 0.05)
        self.temperature = self._spin(-1, 1, 0, 0.05)
        self.tint = self._spin(-1, 1, 0, 0.05)
        for label, control in (("Exposure (EV)", self.exposure), ("Contrast", self.contrast),
                               ("Saturation", self.saturation), ("Temperature", self.temperature),
                               ("Tint", self.tint)):
            color_form.addRow(label, control)
        color_actions = QHBoxLayout()
        self.lut_button = QPushButton("Import .cube LUT")
        self.lut_button.clicked.connect(self.import_lut)
        self.color_render_button = QPushButton("Render color-graded video…")
        self.color_render_button.clicked.connect(self.render_color_video)
        self.preset_save_button = QPushButton("Save color preset")
        self.preset_save_button.clicked.connect(self.save_color_preset)
        color_actions.addWidget(self.lut_button)
        color_actions.addWidget(self.preset_save_button)
        color_actions.addWidget(self.color_render_button)
        color_form.addRow(color_actions)
        self.lut_status = QLabel("No LUT loaded. LUT parsing is available; preview/render application is not wired yet.")
        self.lut_status.setWordWrap(True)
        color_form.addRow(self.lut_status)
        self.color_filter = QLabel()
        self.color_filter.setWordWrap(True)
        color_form.addRow("Generated filter", self.color_filter)
        root.addWidget(color_group)

        audio_group = QGroupBox("Audio processing")
        audio_form = QFormLayout(audio_group)
        self.gain = self._spin(-60, 24, 0, 0.5)
        self.fade_in = self._spin(0, 600, 0, 0.1)
        self.fade_out = self._spin(0, 600, 0, 0.1)
        self.fade_out_start = self._spin(0, 86400, 0, 0.1)
        self.highpass = self._spin(0, 20000, 0, 10)
        self.lowpass = self._spin(0, 20000, 0, 10)
        self.compressor = self._spin(-60, 0, -60, 1)
        for label, control in (("Gain (dB)", self.gain), ("Fade in (sec)", self.fade_in),
                               ("Fade out (sec)", self.fade_out), ("Fade out starts (sec)", self.fade_out_start),
                               ("High-pass (Hz, 0=off)", self.highpass), ("Low-pass (Hz, 0=off)", self.lowpass),
                               ("Compressor threshold (dB, -60=off)", self.compressor)):
            audio_form.addRow(label, control)
        self.audio_filter = QLabel()
        self.audio_filter.setWordWrap(True)
        audio_form.addRow("Generated filter", self.audio_filter)
        self.render_button = QPushButton("Render processed audio/video copy…")
        self.render_button.clicked.connect(self.render_audio_copy)
        audio_form.addRow(self.render_button)
        root.addWidget(audio_group)

        self.status = QLabel("Choose settings, then render a separate output file.")
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        root.addStretch(1)
        for control in (self.exposure, self.contrast, self.saturation, self.temperature, self.tint,
                        self.gain, self.fade_in, self.fade_out, self.fade_out_start,
                        self.highpass, self.lowpass, self.compressor):
            control.valueChanged.connect(self.refresh_filters)
        self.refresh_filters()

    @staticmethod
    def _spin(minimum: float, maximum: float, value: float, step: float) -> QDoubleSpinBox:
        control = QDoubleSpinBox()
        control.setRange(minimum, maximum)
        control.setValue(value)
        control.setSingleStep(step)
        control.setDecimals(2)
        return control

    def color_settings(self) -> ColorCorrection:
        return ColorCorrection(self.exposure.value(), self.contrast.value(), self.saturation.value(),
                               self.temperature.value(), self.tint.value())

    def audio_settings(self) -> AudioSettings:
        high = self.highpass.value() or None
        low = self.lowpass.value() or None
        threshold = None if self.compressor.value() == -60 else self.compressor.value()
        return AudioSettings(self.gain.value(), self.fade_in.value(), self.fade_out.value(),
                             self.fade_out_start.value() if self.fade_out.value() else None,
                             high, low, threshold)

    def refresh_filters(self) -> None:
        try:
            self.color_filter.setText(build_color_filter(self.color_settings()))
            self.audio_filter.setText(build_audio_filter(self.audio_settings()))
            self.status.setText("Settings valid. Audio render writes to a new output file.")
        except ValueError as exc:
            self.audio_filter.setText(f"Invalid settings: {exc}")
            self.status.setText(str(exc))

    def import_lut(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import 3D LUT", "", "3D LUT (*.cube)")
        if not path:
            return
        try:
            self.loaded_lut = load_cube(path)
            self.lut_status.setText(
                f"Loaded: {Path(path).name} · {self.loaded_lut.size}³ · "
                f"{self.loaded_lut.title or 'Untitled'}. LUT is parsed and ready for renderer integration."
            )
            self.loaded_lut_path = Path(path)
            self.lut_status.setText(f"Loaded: {Path(path).name} · {self.loaded_lut.size}³ · LUT ready for rendering.")
        except Exception as exc:
            self.loaded_lut_path = None
            QMessageBox.warning(self, "Invalid LUT", str(exc))

    def save_color_preset(self) -> None:
        name, ok = __import__("PySide6.QtWidgets", fromlist=["QInputDialog"]).QInputDialog.getText(
            self, "Save color preset", "Preset name:"
        )
        if not ok or not name.strip():
            return
        settings = self.color_settings()
        values = {"exposure": settings.exposure, "contrast": settings.contrast,
                  "saturation": settings.saturation, "temperature": settings.temperature, "tint": settings.tint}
        effect = EffectInstance("color-grade", "color-correction",
                                {key: EffectParameter(key, value) for key, value in values.items()})
        preset_id = "".join(ch.lower() if ch.isascii() and ch.isalnum() else "-" for ch in name).strip("-")
        preset_id = "-".join(part for part in preset_id.split("-") if part)
        if not preset_id:
            QMessageBox.warning(self, "Invalid preset name", "Enter a name containing letters or numbers.")
            return
        try:
            self.preset_store.save(EffectPreset(preset_id, name.strip(), (effect,)))
            self.status.setText(f"Saved color preset: {name.strip()}")
        except Exception as exc:
            QMessageBox.warning(self, "Preset save failed", str(exc))

    def render_color_video(self) -> None:
        source, _ = QFileDialog.getOpenFileName(
            self, "Choose source video", "", "Video files (*.mp4 *.mov *.mkv *.avi *.webm);;All files (*)"
        )
        if not source:
            return
        suggested = str(Path(source).with_name(Path(source).stem + "_graded" + Path(source).suffix))
        destination, _ = QFileDialog.getSaveFileName(self, "Save color-graded video", suggested, "Video files (*)")
        if not destination:
            return
        try:
            result = render_with_color_grade(source, destination, self.color_settings(), lut_path=self.loaded_lut_path)
            self.status.setText(f"Color-graded video rendered: {result}")
            QMessageBox.information(self, "Render complete", f"Color-graded copy saved to:\n{result}")
        except (CreativeRenderError, ValueError) as exc:
            QMessageBox.warning(self, "Color render failed", str(exc))
        except Exception as exc:
            QMessageBox.critical(self, "Unexpected render error", str(exc))

    def render_audio_copy(self) -> None:
        source, _ = QFileDialog.getOpenFileName(
            self, "Choose source media", "", "Media files (*.mp4 *.mov *.mkv *.avi *.wav *.mp3 *.m4a *.flac);;All files (*)"
        )
        if not source:
            return
        suggested = str(Path(source).with_name(Path(source).stem + "_processed" + Path(source).suffix))
        destination, _ = QFileDialog.getSaveFileName(self, "Save processed copy", suggested, "Media files (*)")
        if not destination:
            return
        try:
            result = render_audio(source, destination, self.audio_settings())
            self.status.setText(f"Rendered successfully: {result}")
            QMessageBox.information(self, "Render complete", f"Processed copy saved to:\n{result}")
        except (CreativeRenderError, ValueError) as exc:
            QMessageBox.warning(self, "Audio render failed", str(exc))
        except Exception as exc:
            QMessageBox.critical(self, "Unexpected render error", str(exc))
