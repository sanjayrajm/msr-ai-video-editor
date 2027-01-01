"""Subtitle and title overlay editor widgets for the Creative Studio."""
from __future__ import annotations

import json
from pathlib import Path

from PySide6.QtWidgets import (
    QComboBox, QDoubleSpinBox, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QInputDialog,
    QLabel, QLineEdit, QMessageBox, QPushButton, QTableWidget, QTableWidgetItem,
    QTextEdit, QVBoxLayout, QWidget,
)

from creative.subtitles.formats import SubtitleCue, SubtitleStyle, export_ass, export_srt, parse_ass, parse_srt
from creative.titles.models import TitleOverlay, TitleTemplate
from creative.render.ffmpeg import render_with_subtitles, render_with_titles


class SubtitleTitlePanel(QWidget):
    """Edit subtitle cues and create frame-based title/lower-third overlays."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.cues: list[SubtitleCue] = []
        self.titles: list[TitleOverlay] = []
        root = QVBoxLayout(self)
        root.addWidget(QLabel("<h2>Subtitles & Titles</h2><p>Edit subtitle timing and prepare title overlays.</p>"))

        subtitle_group = QGroupBox("Subtitle editor")
        subtitle_layout = QVBoxLayout(subtitle_group)
        actions = QHBoxLayout()
        for label, callback in (("Import SRT / ASS", self.import_subtitles),
                                ("Export SRT", lambda: self.export_subtitles("srt")),
                                ("Export ASS", lambda: self.export_subtitles("ass")),
                                ("Add cue", self.add_cue), ("Remove cue", self.remove_cue),
                                ("Burn subtitles into video", self.render_subtitled_video)):
            button = QPushButton(label)
            button.clicked.connect(callback)
            actions.addWidget(button)
        subtitle_layout.addLayout(actions)
        self.table = QTableWidget(0, 11)
        self.table.setHorizontalHeaderLabels([
            "Start (sec)", "End (sec)", "Subtitle text", "Font", "Size",
            "ASS color", "Bold", "Italic", "Align (1-9)", "Outline", "Shadow",
        ])
        self.table.horizontalHeader().setStretchLastSection(True)
        subtitle_layout.addWidget(self.table)
        root.addWidget(subtitle_group, 3)

        title_group = QGroupBox("Title / lower-third editor")
        title_layout = QVBoxLayout(title_group)
        form = QFormLayout()
        self.title_text = QTextEdit()
        self.title_text.setMaximumHeight(70)
        self.start_frame = self._spin(0, 10_000_000, 0, 1)
        self.end_frame = self._spin(1, 10_000_000, 150, 1)
        self.x_position = self._spin(0, 1, 0.5, 0.01)
        self.y_position = self._spin(0, 1, 0.8, 0.01)
        self.font_size = self._spin(8, 500, 64, 1)
        self.alignment = QComboBox()
        self.alignment.addItems(["left", "center", "right"])
        self.font_color = QLineEdit("#FFFFFF")
        for label, widget in (("Text", self.title_text), ("Start frame", self.start_frame),
                              ("End frame", self.end_frame), ("X (0–1)", self.x_position),
                              ("Y (0–1)", self.y_position), ("Font size", self.font_size),
                              ("Alignment", self.alignment), ("Text color", self.font_color)):
            form.addRow(label, widget)
        title_layout.addLayout(form)
        title_actions = QHBoxLayout()
        add_title = QPushButton("Add title overlay")
        add_title.clicked.connect(self.add_title)
        remove_title = QPushButton("Remove selected title")
        remove_title.clicked.connect(self.remove_title)
        save_titles = QPushButton("Export title JSON")
        save_titles.clicked.connect(self.export_titles)
        title_actions.addWidget(add_title)
        title_actions.addWidget(remove_title)
        title_actions.addWidget(save_titles)
        title_layout.addLayout(title_actions)
        self.title_list = QTableWidget(0, 4)
        self.title_list.setHorizontalHeaderLabels(["Text", "Start frame", "End frame", "Position"])
        self.title_list.horizontalHeader().setStretchLastSection(True)
        title_layout.addWidget(self.title_list)
        root.addWidget(title_group, 2)
        self.status = QLabel("No subtitle file loaded.")
        self.status.setWordWrap(True)
        root.addWidget(self.status)

    @staticmethod
    def _spin(minimum: float, maximum: float, value: float, step: float) -> QDoubleSpinBox:
        widget = QDoubleSpinBox()
        widget.setRange(minimum, maximum)
        widget.setValue(value)
        widget.setSingleStep(step)
        widget.setDecimals(3)
        return widget

    def _read_table(self) -> list[SubtitleCue]:
        cues = []
        for row in range(self.table.rowCount()):
            values = [self.table.item(row, col) for col in range(11)]
            if any(item is None for item in values):
                raise ValueError(f"Subtitle row {row + 1} is incomplete")
            try:
                style = SubtitleStyle(
                    font_name=values[3].text().strip(),
                    font_size=float(values[4].text()),
                    primary_color=values[5].text().strip(),
                    bold=values[6].text().strip().lower() in {"1", "true", "yes", "on"},
                    italic=values[7].text().strip().lower() in {"1", "true", "yes", "on"},
                    alignment=int(values[8].text()),
                    outline=float(values[9].text()),
                    shadow=float(values[10].text()),
                )
                cues.append(SubtitleCue(
                    round(float(values[0].text()) * 1000),
                    round(float(values[1].text()) * 1000),
                    values[2].text(), style=style,
                ))
            except (TypeError, ValueError) as exc:
                raise ValueError(f"Invalid subtitle row {row + 1}: {exc}") from exc
        return sorted(cues, key=lambda cue: (cue.start_ms, cue.end_ms))

    def _show_cues(self) -> None:
        self.table.setRowCount(len(self.cues))
        for row, cue in enumerate(self.cues):
            style = cue.style or SubtitleStyle()
            values = [
                f"{cue.start_ms / 1000:.3f}", f"{cue.end_ms / 1000:.3f}", cue.text,
                style.font_name, f"{style.font_size:g}", style.primary_color,
                str(int(style.bold)), str(int(style.italic)), str(style.alignment),
                f"{style.outline:g}", f"{style.shadow:g}",
            ]
            for column, value in enumerate(values):
                self.table.setItem(row, column, QTableWidgetItem(value))

    def import_subtitles(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "Import subtitles", "", "Subtitles (*.srt *.ass);;All files (*)")
        if not path:
            return
        try:
            content = Path(path).read_text(encoding="utf-8-sig")
            self.cues = parse_ass(content) if Path(path).suffix.lower() == ".ass" else parse_srt(content)
            self._show_cues()
            self.status.setText(f"Imported {len(self.cues)} subtitle cue(s) from {Path(path).name}.")
        except Exception as exc:
            QMessageBox.warning(self, "Subtitle import failed", str(exc))

    def export_subtitles(self, format_name: str) -> None:
        try:
            cues = self._read_table()
            suffix = ".ass" if format_name == "ass" else ".srt"
            path, _ = QFileDialog.getSaveFileName(self, "Export subtitles", "subtitles" + suffix,
                                                  "ASS subtitles (*.ass)" if suffix == ".ass" else "SRT subtitles (*.srt)")
            if not path:
                return
            payload = export_ass(cues) if format_name == "ass" else export_srt(cues)
            Path(path).write_text(payload, encoding="utf-8-sig")
            self.cues = cues
            self.status.setText(f"Exported {len(cues)} subtitle cue(s) to {path}.")
        except Exception as exc:
            QMessageBox.warning(self, "Subtitle export failed", str(exc))


    def render_subtitled_video(self) -> None:
        """Render the edited subtitle table into a separate video file."""
        try:
            cues = self._read_table()
            if not cues:
                raise ValueError("Add or import subtitle cues before rendering.")
            source, _ = QFileDialog.getOpenFileName(
                self, "Choose source video", "", "Video files (*.mp4 *.mov *.mkv *.avi *.webm);;All files (*)"
            )
            if not source:
                return
            suggested = str(Path(source).with_name(Path(source).stem + "-subtitled.mp4"))
            destination, _ = QFileDialog.getSaveFileName(
                self, "Save subtitled video", suggested, "MP4 video (*.mp4)"
            )
            if not destination:
                return
            if not destination.lower().endswith(".mp4"):
                destination += ".mp4"
            self.status.setText("Rendering subtitles into a new video…")
            result = render_with_subtitles(source, destination, cues)
            self.status.setText(f"Subtitle render complete: {result}")
            QMessageBox.information(self, "Render complete", f"Subtitled video saved to:\n{result}")
        except Exception as exc:
            self.status.setText("Subtitle render failed.")
            QMessageBox.warning(self, "Subtitle render failed", str(exc))

    def add_cue(self) -> None:
        row = self.table.rowCount()
        self.table.insertRow(row)
        defaults = ["0.000", "2.000", "New subtitle", "Arial", "48", "&H00FFFFFF", "0", "0", "2", "2", "1"]
        for column, value in enumerate(defaults):
            self.table.setItem(row, column, QTableWidgetItem(value))

    def remove_cue(self) -> None:
        row = self.table.currentRow()
        if row >= 0:
            self.table.removeRow(row)

    def add_title(self) -> None:
        try:
            template = TitleTemplate("custom-title", "Custom title", font_size=int(self.font_size.value()),
                                     color=self.font_color.text().strip(), alignment=self.alignment.currentText())
            title = TitleOverlay(self.title_text.toPlainText(), int(self.start_frame.value()),
                                 int(self.end_frame.value()), self.x_position.value(),
                                 self.y_position.value(), template)
            self.titles.append(title)
            row = self.title_list.rowCount()
            self.title_list.insertRow(row)
            self.title_list.setItem(row, 0, QTableWidgetItem(title.text))
            self.title_list.setItem(row, 1, QTableWidgetItem(str(title.start_frame)))
            self.title_list.setItem(row, 2, QTableWidgetItem(str(title.end_frame)))
            self.title_list.setItem(row, 3, QTableWidgetItem(f"{title.x:.2f}, {title.y:.2f}"))
            self.status.setText(f"Added title overlay: {title.text[:60]}")
        except Exception as exc:
            QMessageBox.warning(self, "Invalid title", str(exc))

    def remove_title(self) -> None:
        row = self.title_list.currentRow()
        if 0 <= row < len(self.titles):
            self.titles.pop(row)
            self.title_list.removeRow(row)

    def export_titles(self) -> None:
        path, _ = QFileDialog.getSaveFileName(self, "Export title overlays", "titles.json", "JSON (*.json)")
        if not path:
            return
        payload = [title.to_dict() for title in self.titles]
        Path(path).write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")
        self.status.setText(f"Exported {len(self.titles)} title overlay(s).")
