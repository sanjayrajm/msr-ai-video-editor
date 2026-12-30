"""Offscreen Qt integration tests for nested timeline panel interactions."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QInputDialog

from project.model import Project
from timeline.model.entities import Clip, Sequence, Track
from timeline.model.nested import NestedSequenceRef
from timeline.serialization.repository import TimelineRepository
from ui.timeline.panel import TimelinePanel


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    yield instance


@pytest.fixture
def nested_panel(app):
    project = Project.create("Qt nested timeline")
    repository = TimelineRepository()
    parent = Sequence.create("Parent")
    parent.tracks = [Track.create("V1", "video"), Track.create("A1", "audio")]
    child = Sequence.create("Child")
    child_track = Track.create("V1", "video")
    child_track.clips.append(Clip.create("media-1", 0, 0, 100, "Child clip"))
    child.tracks = [child_track]
    repository.save(project, parent)
    repository.save_sequence(project, child)

    panel = TimelinePanel(None)
    panel.set_project(project)
    reference = NestedSequenceRef(
        child.id, position=20, source_in=5, source_out=45, name="Child section"
    )
    panel.service.execute(
        __import__("timeline.commands.base", fromlist=["SnapshotCommand"]).SnapshotCommand(
            panel.sequence,
            lambda: panel.sequence.nested_sequence_refs.append(reference),
        )
    )
    yield panel, project, child, reference
    panel.close()


def test_qt_canvas_nested_signals_drive_panel_selection_and_move(nested_panel):
    panel, _, child, reference = nested_panel

    panel.canvas.nestedActivated.emit(reference.id, child.id)
    assert panel.selected_nested_id == reference.id
    assert panel.position.value() == 20

    panel.canvas.nestedMoved.emit(reference.id, 63)
    assert reference.position == 63
    assert panel.sequence.duration_frames == 88


def test_qt_nested_toolbar_handlers_support_undo_redo(nested_panel, monkeypatch):
    panel, _, _, reference = nested_panel
    panel.selected_nested_id = reference.id

    panel.position.setValue(70)
    panel._move_nested()
    assert reference.position == 70
    panel._undo()
    assert reference.position == 20
    panel._redo()
    assert reference.position == 70

    answers = iter([(10, True), (35, True)])
    monkeypatch.setattr(QInputDialog, "getInt", lambda *args, **kwargs: next(answers))
    panel._trim_nested()
    assert (reference.source_in, reference.source_out) == (10, 35)
    panel._undo()
    assert (reference.source_in, reference.source_out) == (5, 45)
    panel._redo()
    assert (reference.source_in, reference.source_out) == (10, 35)

    panel._delete_nested()
    assert panel.sequence.nested_sequence_refs == []
    panel._undo()
    assert panel._selected_nested() is not None
    panel._redo()
    assert panel.sequence.nested_sequence_refs == []


def test_qt_sequence_selector_switches_active_child_sequence(nested_panel):
    panel, _, child, _ = nested_panel
    child_index = panel.sequence_choice.findData(child.id)

    assert child_index >= 0
    panel.sequence_choice.setCurrentIndex(child_index)

    assert panel.sequence.id == child.id
    assert panel.active_sequence_id == child.id
