"""Desktop controls for rendering effect stacks and clip transitions."""
from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QComboBox, QFileDialog, QFormLayout, QGroupBox, QLabel, QListWidget,
    QListWidgetItem, QMessageBox, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from creative.effects.models import EffectInstance, EffectParameter
from creative.render import CreativeRenderError, render_transition, render_with_effects
from creative.transitions.models import Transition, TransitionType


class EffectsTransitionsPanel(QWidget):
    """Render a selected effect stack or a two-clip transition non-destructively."""

    def __init__(self, parent=None):
        super().__init__(parent)
        root = QVBoxLayout(self)
        root.addWidget(QLabel(
            "<h2>Effects & Transitions</h2>"
            "<p>Apply an ordered effect stack or join two clips with a video transition.</p>"
        ))

        effects_box = QGroupBox("Video effect stack")
        effects_layout = QVBoxLayout(effects_box)
        self.effects = QListWidget()
        self.effects.setSelectionMode(QListWidget.SelectionMode.NoSelection)
        for label, kind in (
            ("Grayscale", "grayscale"), ("Gaussian blur", "blur"),
            ("Sharpen", "sharpen"), ("Vignette", "vignette"),
            ("Brightness + contrast", "brightness_contrast"),
            ("Saturation", "saturation"),
        ):
            item = QListWidgetItem(label)
            item.setData(Qt.ItemDataRole.UserRole, kind)
            item.setFlags(item.flags() | Qt.ItemFlag.ItemIsUserCheckable)
            item.setCheckState(Qt.CheckState.Unchecked)
            self.effects.addItem(item)
        effects_layout.addWidget(self.effects)
        self.effect_render_button = QPushButton("Render selected effects…")
        self.effect_render_button.clicked.connect(self.render_effect_stack)
        effects_layout.addWidget(self.effect_render_button)
        root.addWidget(effects_box)

        transition_box = QGroupBox("Two-clip transition")
        transition_form = QFormLayout(transition_box)
        self.transition_type = QComboBox()
        self.transition_type.addItem("Cut", TransitionType.CUT)
        self.transition_type.addItem("Dissolve", TransitionType.DISSOLVE)
        self.transition_type.addItem("Wipe left", TransitionType.WIPE_LEFT)
        self.transition_type.addItem("Wipe right", TransitionType.WIPE_RIGHT)
        self.transition_frames = QSpinBox()
        self.transition_frames.setRange(1, 600)
        self.transition_frames.setValue(30)
        self.transition_fps = QComboBox()
        for fps in (23.976, 24.0, 25.0, 30.0, 50.0, 60.0):
            self.transition_fps.addItem(str(fps), fps)
        self.first_duration = QSpinBox()
        self.first_duration.setRange(1, 86400)
        self.first_duration.setValue(5)
        transition_form.addRow("Transition", self.transition_type)
        transition_form.addRow("Duration (frames)", self.transition_frames)
        transition_form.addRow("Sequence FPS", self.transition_fps)
        transition_form.addRow("First clip duration (seconds)", self.first_duration)
        self.transition_render_button = QPushButton("Render transition…")
        self.transition_render_button.clicked.connect(self.render_clip_transition)
        transition_form.addRow(self.transition_render_button)
        root.addWidget(transition_box)
        self.status = QLabel("Original source clips are never overwritten.")
        self.status.setWordWrap(True)
        root.addWidget(self.status)
        root.addStretch(1)

    @staticmethod
    def _source_video(title: str) -> str:
        path, _ = QFileDialog.getOpenFileName(
            None, title, "", "Video files (*.mp4 *.mov *.mkv *.avi *.webm);;All files (*)"
        )
        return path

    @staticmethod
    def _destination(source: str, suffix: str) -> str:
        suggested = str(Path(source).with_name(Path(source).stem + suffix + ".mp4"))
        path, _ = QFileDialog.getSaveFileName(None, "Save rendered video", suggested, "MP4 video (*.mp4)")
        return path

    def render_effect_stack(self) -> None:
        selected = [
            self.effects.item(i).data(Qt.ItemDataRole.UserRole)
            for i in range(self.effects.count())
            if self.effects.item(i).checkState() == Qt.CheckState.Checked
        ]
        if not selected:
            QMessageBox.information(self, "Choose effects", "Select at least one effect.")
            return
        source = self._source_video("Choose source video")
        if not source:
            return
        destination = self._destination(source, "_effects")
        if not destination:
            return
        defaults = {
            "grayscale": {}, "blur": {"sigma": 2.0}, "sharpen": {"amount": 1.0},
            "vignette": {"angle": 0.5},
            "brightness_contrast": {"brightness": 0.0, "contrast": 1.15},
            "saturation": {"value": 1.2},
        }
        effects = [
            EffectInstance(
                f"ui-{index}", kind,
                {key: EffectParameter(key, value) for key, value in defaults[kind].items()},
            )
            for index, kind in enumerate(selected)
        ]
        try:
            result = render_with_effects(source, destination, effects)
            self.status.setText(f"Effect render complete: {result}")
            QMessageBox.information(self, "Render complete", f"Rendered video saved to:\\n{result}")
        except (CreativeRenderError, ValueError) as exc:
            QMessageBox.warning(self, "Effect render failed", str(exc))

    def render_clip_transition(self) -> None:
        first = self._source_video("Choose first clip")
        if not first:
            return
        second = self._source_video("Choose second clip")
        if not second:
            return
        destination = self._destination(first, "_transition")
        if not destination:
            return
        kind = self.transition_type.currentData()
        frames = 0 if kind is TransitionType.CUT else self.transition_frames.value()
        transition = Transition(kind, frames)
        try:
            result = render_transition(
                first, second, destination, transition,
                first_duration_seconds=float(self.first_duration.value()),
                fps=float(self.transition_fps.currentData()),
            )
            self.status.setText(f"Transition render complete: {result}")
            QMessageBox.information(self, "Render complete", f"Transition video saved to:\\n{result}")
        except (CreativeRenderError, ValueError) as exc:
            QMessageBox.warning(self, "Transition render failed", str(exc))
