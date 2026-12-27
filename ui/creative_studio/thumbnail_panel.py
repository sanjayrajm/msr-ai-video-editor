"""Thumbnail composition workspace using Qt painting (no external image dependency)."""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QFont, QImage, QPainter, QPen
from PySide6.QtWidgets import (
    QColorDialog, QFileDialog, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QMessageBox, QPushButton, QSpinBox, QVBoxLayout, QWidget,
)

from creative.thumbnails.layout import ThumbnailLayout, ThumbnailText


class ThumbnailCreatorPanel(QWidget):
    """Compose and export a 1280×720 thumbnail with a background and text layer."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.background = QImage()
        self.text_color = QColor("#FFFFFF")
        self.stroke_color = QColor("#000000")
        self.root = QVBoxLayout(self)
        self.root.addWidget(QLabel("<h2>Thumbnail Creator</h2><p>Compose a YouTube thumbnail and export a full-resolution PNG.</p>"))
        self.preview = QLabel("Choose a background image or use a solid background.")
        self.preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.preview.setMinimumSize(640, 360)
        self.preview.setStyleSheet("background:#20242b;border:1px solid #4b5563;")
        self.root.addWidget(self.preview, 1)

        form = QFormLayout()
        self.text = QLineEdit("Your video title")
        self.font_size = QSpinBox()
        self.font_size.setRange(8, 500)
        self.font_size.setValue(76)
        self.x = QSpinBox()
        self.x.setRange(0, 100)
        self.x.setValue(8)
        self.y = QSpinBox()
        self.y.setRange(0, 100)
        self.y.setValue(50)
        form.addRow("Text", self.text)
        form.addRow("Font size", self.font_size)
        form.addRow("Horizontal position (%)", self.x)
        form.addRow("Vertical position (%)", self.y)
        self.root.addLayout(form)

        actions = QHBoxLayout()
        for label, callback in (("Choose background", self.choose_background),
                                ("Text color", self.choose_text_color),
                                ("Stroke color", self.choose_stroke_color),
                                ("Export PNG", self.export_png)):
            button = QPushButton(label)
            button.clicked.connect(callback)
            actions.addWidget(button)
        self.root.addLayout(actions)
        self.status = QLabel("Canvas: 1280 × 720")
        self.root.addWidget(self.status)
        self.text.textChanged.connect(self.refresh_preview)
        self.font_size.valueChanged.connect(self.refresh_preview)
        self.x.valueChanged.connect(self.refresh_preview)
        self.y.valueChanged.connect(self.refresh_preview)
        self.refresh_preview()

    def choose_background(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Choose thumbnail background", "",
                                              "Images (*.png *.jpg *.jpeg *.webp *.bmp)")
        if not path:
            return
        image = QImage(path)
        if image.isNull():
            QMessageBox.warning(self, "Image unavailable", "Could not read the selected image.")
            return
        self.background = image
        self.status.setText(f"Background: {Path(path).name} · source {image.width()}×{image.height()}")
        self.refresh_preview()

    def choose_text_color(self) -> None:
        color = QColorDialog.getColor(self.text_color, self, "Choose text color")
        if color.isValid():
            self.text_color = color
            self.refresh_preview()

    def choose_stroke_color(self) -> None:
        color = QColorDialog.getColor(self.stroke_color, self, "Choose outline color")
        if color.isValid():
            self.stroke_color = color
            self.refresh_preview()

    def _render(self) -> QImage:
        image = QImage(1280, 720, QImage.Format.Format_ARGB32)
        image.fill(QColor("#20242b"))
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if not self.background.isNull():
            scaled = self.background.scaled(1280, 720, Qt.AspectRatioMode.IgnoreAspectRatio,
                                            Qt.TransformationMode.SmoothTransformation)
            painter.drawImage(0, 0, scaled)
        font = QFont("Arial")
        font.setBold(True)
        font.setPixelSize(self.font_size.value())
        painter.setFont(font)
        x = round(1280 * self.x.value() / 100)
        y = round(720 * self.y.value() / 100)
        rect = painter.fontMetrics().boundingRect(0, 0, 1120, 600, int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap), self.text.text())
        rect.moveTopLeft(__import__("PySide6.QtCore", fromlist=["QPoint"]).QPoint(x, y))
        painter.setPen(QPen(self.stroke_color, 5))
        painter.drawText(rect, int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap), self.text.text())
        painter.setPen(self.text_color)
        painter.drawText(rect, int(Qt.AlignmentFlag.AlignLeft | Qt.TextFlag.TextWordWrap), self.text.text())
        painter.end()
        return image

    def refresh_preview(self) -> None:
        image = self._render()
        self.preview.setPixmap(__import__("PySide6.QtGui", fromlist=["QPixmap"]).QPixmap.fromImage(image).scaled(
            self.preview.size(), Qt.AspectRatioMode.KeepAspectRatio, Qt.TransformationMode.SmoothTransformation
        ))

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.refresh_preview()

    def export_png(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export thumbnail", "youtube-thumbnail.png", "PNG image (*.png)")
        if not path:
            return
        if not path.lower().endswith(".png"):
            path += ".png"
        layout = ThumbnailLayout(text_layers=(ThumbnailText(
            self.text.text() or " ", self.x.value() / 100, self.y.value() / 100,
            self.font_size.value(), self.text_color.name(), self.stroke_color.name(), 5
        ),))
        if not layout.text_layers[0].text.strip():
            QMessageBox.warning(self, "Text required", "Enter thumbnail text before exporting.")
            return
        if not self._render().save(path, "PNG"):
            QMessageBox.warning(self, "Export failed", "Could not write the PNG file.")
            return
        self.status.setText(f"Exported 1280×720 PNG: {path}")
