"""Capture and restore Creative Studio state inside a project manifest."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from PySide6.QtCore import Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QTableWidgetItem

from creative.lut.cube import load_cube
from creative.subtitles.formats import SubtitleCue
from creative.titles.models import TitleOverlay, TitleTemplate

CREATIVE_SETTINGS_VERSION = 1


def _number(widget: Any) -> float:
    return float(widget.value())


def capture_creative_settings(window: Any) -> dict[str, Any]:
    """Return JSON-safe settings for every creative workspace."""
    color = window.creative_panel
    effects = window.effects_transitions_panel
    crossfade = window.audio_crossfade_panel
    subtitles = window.subtitle_title_panel
    thumbnail = window.thumbnail_panel

    cue_rows = []
    for cue in subtitles._read_table():
        cue_rows.append({
            "start_ms": cue.start_ms, "end_ms": cue.end_ms,
            "text": cue.text, "identifier": cue.identifier,
        })

    titles = [item.to_dict() for item in subtitles.titles]
    selected_effects = [
        str(effects.effects.item(i).data(Qt.ItemDataRole.UserRole))
        for i in range(effects.effects.count())
        if effects.effects.item(i).checkState() == Qt.CheckState.Checked
    ]
    transition = effects.transition_type.currentData()

    return {
        "version": CREATIVE_SETTINGS_VERSION,
        "color_audio": {
            "exposure": _number(color.exposure), "contrast": _number(color.contrast),
            "saturation": _number(color.saturation), "temperature": _number(color.temperature),
            "tint": _number(color.tint), "gain": _number(color.gain),
            "fade_in": _number(color.fade_in), "fade_out": _number(color.fade_out),
            "fade_out_start": _number(color.fade_out_start),
            "highpass": _number(color.highpass), "lowpass": _number(color.lowpass),
            "compressor": _number(color.compressor),
            "lut_path": str(color.loaded_lut_path) if color.loaded_lut_path else None,
        },
        "effects_transitions": {
            "effects": selected_effects,
            "transition_type": getattr(transition, "value", transition),
            "transition_frames": int(effects.transition_frames.value()),
            "transition_fps": float(effects.transition_fps.currentData()),
            "first_duration": int(effects.first_duration.value()),
        },
        "audio_crossfade": {
            "first_source": crossfade.first_source,
            "second_source": crossfade.second_source,
            "duration_tenths": int(crossfade.duration_slider.value()),
        },
        "subtitles_titles": {"cues": cue_rows, "titles": titles},
        "thumbnail": {
            "text": thumbnail.text.text(), "font_size": int(thumbnail.font_size.value()),
            "x": int(thumbnail.x.value()), "y": int(thumbnail.y.value()),
            "text_color": thumbnail.text_color.name(QColor.NameFormat.HexArgb),
            "stroke_color": thumbnail.stroke_color.name(QColor.NameFormat.HexArgb),
            "background_path": getattr(thumbnail, "background_path", None),
        },
    }


def restore_creative_settings(window: Any, data: dict[str, Any] | None) -> None:
    """Restore saved creative settings. Missing keys preserve panel defaults."""
    if not data:
        return
    if not isinstance(data, dict) or data.get("version") != CREATIVE_SETTINGS_VERSION:
        raise ValueError("Unsupported or invalid Creative Studio settings version")

    color = window.creative_panel
    values = data.get("color_audio", {})
    for key in ("exposure", "contrast", "saturation", "temperature", "tint",
                "gain", "fade_in", "fade_out", "fade_out_start",
                "highpass", "lowpass", "compressor"):
        if key in values:
            getattr(color, key).setValue(float(values[key]))
    lut_path = values.get("lut_path")
    color.loaded_lut = None
    color.loaded_lut_path = None
    if lut_path and Path(lut_path).is_file():
        color.loaded_lut = load_cube(lut_path)
        color.loaded_lut_path = Path(lut_path)
        color.lut_status.setText(f"Restored LUT: {Path(lut_path).name}")
    elif lut_path:
        color.lut_status.setText(f"Saved LUT is unavailable: {lut_path}")
    else:
        color.lut_status.setText("No LUT loaded.")
    color.refresh_filters()

    effects = window.effects_transitions_panel
    effect_data = data.get("effects_transitions", {})
    selected = set(effect_data.get("effects", []))
    for index in range(effects.effects.count()):
        item = effects.effects.item(index)
        item.setCheckState(Qt.CheckState.Checked if item.data(Qt.ItemDataRole.UserRole) in selected
                           else Qt.CheckState.Unchecked)
    transition_value = effect_data.get("transition_type")
    if transition_value is not None:
        for index in range(effects.transition_type.count()):
            item = effects.transition_type.itemData(index)
            if getattr(item, "value", item) == transition_value:
                effects.transition_type.setCurrentIndex(index)
                break
    if "transition_frames" in effect_data:
        effects.transition_frames.setValue(int(effect_data["transition_frames"]))
    if "transition_fps" in effect_data:
        index = effects.transition_fps.findData(float(effect_data["transition_fps"]))
        if index >= 0:
            effects.transition_fps.setCurrentIndex(index)
    if "first_duration" in effect_data:
        effects.first_duration.setValue(int(effect_data["first_duration"]))

    crossfade = window.audio_crossfade_panel
    fade_data = data.get("audio_crossfade", {})
    crossfade.first_source = fade_data.get("first_source")
    crossfade.second_source = fade_data.get("second_source")
    crossfade.first_label.setText(Path(crossfade.first_source).name if crossfade.first_source else "No file selected")
    crossfade.second_label.setText(Path(crossfade.second_source).name if crossfade.second_source else "No file selected")
    if "duration_tenths" in fade_data:
        crossfade.duration_slider.setValue(int(fade_data["duration_tenths"]))
        crossfade.update_duration_label(crossfade.duration_slider.value())

    subtitle_data = data.get("subtitles_titles", {})
    subtitles = window.subtitle_title_panel
    subtitles.cues = [
        SubtitleCue(int(item["start_ms"]), int(item["end_ms"]), str(item["text"]), item.get("identifier"))
        for item in subtitle_data.get("cues", [])
    ]
    subtitles._show_cues()
    subtitles.titles = []
    subtitles.title_list.setRowCount(0)
    for item in subtitle_data.get("titles", []):
        template_data = item.get("template")
        template = TitleTemplate(**template_data) if template_data else None
        title = TitleOverlay(str(item["text"]), int(item["start_frame"]), int(item["end_frame"]),
                             float(item.get("x", 0.5)), float(item.get("y", 0.8)), template)
        subtitles.titles.append(title)
        row = subtitles.title_list.rowCount()
        subtitles.title_list.insertRow(row)
        for column, value in enumerate((title.text, str(title.start_frame), str(title.end_frame),
                                        f"{title.x:.2f}, {title.y:.2f}")):
            subtitles.title_list.setItem(row, column, QTableWidgetItem(value))

    thumbnail_data = data.get("thumbnail", {})
    thumbnail = window.thumbnail_panel
    if "text" in thumbnail_data:
        thumbnail.text.setText(str(thumbnail_data["text"]))
    for key in ("font_size", "x", "y"):
        if key in thumbnail_data:
            getattr(thumbnail, key).setValue(int(thumbnail_data[key]))
    if "text_color" in thumbnail_data:
        thumbnail.text_color = QColor(thumbnail_data["text_color"])
    if "stroke_color" in thumbnail_data:
        thumbnail.stroke_color = QColor(thumbnail_data["stroke_color"])
    background_path = thumbnail_data.get("background_path")
    thumbnail.background_path = background_path
    if background_path and Path(background_path).is_file():
        image = QImage(background_path)
        if not image.isNull():
            thumbnail.background = image
    thumbnail.refresh_preview()
