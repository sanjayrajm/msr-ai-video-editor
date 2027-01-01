"""Offscreen Qt integration tests for nested timeline panel interactions."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication, QInputDialog

from project.model import Project
from timeline.commands.base import SnapshotCommand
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
        SnapshotCommand(
            panel.sequence,
            lambda: panel.sequence.nested_sequence_refs.append(reference),
        )
    )
    panel.show()
    panel.canvas.view.resize(900, 300)
    app.processEvents()
    yield panel, project, child, reference.id
    panel.close()


def _reference(panel, reference_id):
    return next(item for item in panel.sequence.nested_sequence_refs if item.id == reference_id)


def test_qt_canvas_nested_signals_drive_panel_selection_and_move(nested_panel):
    panel, _, child, reference_id = nested_panel
    panel.canvas.nestedActivated.emit(reference_id, child.id)
    assert panel.selected_nested_id == reference_id
    assert panel.position.value() == 20
    panel.canvas.nestedMoved.emit(reference_id, 63)
    assert _reference(panel, reference_id).position == 63
    assert panel.sequence.duration_frames == 103


def test_qt_nested_toolbar_handlers_support_undo_redo(nested_panel, monkeypatch):
    panel, _, _, reference_id = nested_panel
    panel.selected_nested_id = reference_id
    panel.position.setValue(70)
    panel._move_nested()
    assert _reference(panel, reference_id).position == 70
    panel._undo()
    assert _reference(panel, reference_id).position == 20
    panel._redo()
    assert _reference(panel, reference_id).position == 70

    answers = iter([(10, True), (35, True)])
    monkeypatch.setattr(QInputDialog, "getInt", lambda *args, **kwargs: next(answers))
    panel._trim_nested()
    assert (_reference(panel, reference_id).source_in, _reference(panel, reference_id).source_out) == (10, 35)
    panel._undo()
    assert (_reference(panel, reference_id).source_in, _reference(panel, reference_id).source_out) == (5, 45)
    panel._redo()
    assert (_reference(panel, reference_id).source_in, _reference(panel, reference_id).source_out) == (10, 35)

    panel._delete_nested()
    assert panel.sequence.nested_sequence_refs == []
    panel._undo()
    assert panel.sequence.nested_sequence_refs[0].id == reference_id
    panel._redo()
    assert panel.sequence.nested_sequence_refs == []


def test_qt_mouse_drag_moves_nested_block(nested_panel, app):
    panel, _, _, reference_id = nested_panel
    view = panel.canvas.view
    view.show()
    app.processEvents()
    item = next(
        candidate for candidate in view.scene.items()
        if candidate.data(2) == "nested" and candidate.data(0) == reference_id
    )
    start = view.mapFromScene(item.sceneBoundingRect().center())
    destination = QPoint(start.x() + 90, start.y())
    QTest.mousePress(view.viewport(), Qt.MouseButton.LeftButton, pos=start)
    QTest.mouseRelease(view.viewport(), Qt.MouseButton.LeftButton, pos=destination)
    app.processEvents()

    moved_position = _reference(panel, reference_id).position
    assert moved_position > 20, f"mouse drag did not move nested block: {moved_position}"
    assert moved_position < 100, f"mouse drag moved nested block outside expected range: {moved_position}"


def test_qt_sequence_selector_switches_active_child_sequence(nested_panel):
    panel, _, child, _ = nested_panel
    child_index = panel.sequence_choice.findData(child.id)
    assert child_index >= 0
    panel.sequence_choice.setCurrentIndex(child_index)
    assert panel.sequence.id == child.id
    assert panel.active_sequence_id == child.id

def test_qt_track_state_toolbar_actions_support_undo_redo(nested_panel):
    panel, _, _, _ = nested_panel
    track = panel.sequence.tracks[0]
    panel.track_choice.setCurrentIndex(panel.track_choice.findData(track.id))

    panel._lock_track()
    assert track.locked is True
    panel._undo()
    assert track.locked is False
    panel._redo()
    assert track.locked is True

    panel._mute_track()
    assert track.muted is True
    panel._undo()
    assert track.muted is False
    panel._redo()
    assert track.muted is True

    panel._visibility()
    assert track.visible is False
    panel._undo()
    assert track.visible is True
    panel._redo()
    assert track.visible is False

    panel._solo_track()
    assert track.solo is True
    panel._undo()
    assert track.solo is False
    panel._redo()
    assert track.solo is True


def test_qt_track_reorder_toolbar_action_supports_undo_redo(nested_panel):
    panel, _, _, _ = nested_panel
    first, second = panel.sequence.tracks
    panel.track_choice.setCurrentIndex(panel.track_choice.findData(first.id))

    panel._move_track(1)
    assert panel.sequence.tracks == [second, first]
    panel._undo()
    assert panel.sequence.tracks == [first, second]
    panel._redo()
    assert panel.sequence.tracks == [second, first]

@pytest.fixture
def clip_panel(app):
    project = Project.create("Qt clip editing")
    repository = TimelineRepository()
    sequence = Sequence.create("Clip editing")
    video = Track.create("V1", "video")
    first = Clip.create("media-1", 0, 0, 30, "First clip")
    second = Clip.create("media-2", 30, 0, 30, "Second clip")
    video.clips.extend([first, second])
    sequence.tracks = [video, Track.create("A1", "audio")]
    repository.save(project, sequence)

    panel = TimelinePanel(None)
    panel.set_project(project)
    # TimelinePanel loads a deserialized sequence from the repository. Use the
    # live model objects owned by the panel, not the pre-save fixture objects.
    video = next(track for track in panel.sequence.tracks if track.id == video.id)
    first = next(clip for clip in video.clips if clip.id == first.id)
    second = next(clip for clip in video.clips if clip.id == second.id)
    panel.track_choice.setCurrentIndex(panel.track_choice.findData(video.id))
    panel.show()
    app.processEvents()
    # Showing the widget can trigger Qt selection signals; establish the exact
    # clip and playhead after the UI has finished initializing.
    panel.selected_clip_id = first.id
    panel.position.setValue(15)
    assert panel._selected_clip().id == first.id
    yield panel, video, first, second
    panel.close()


def test_qt_clip_split_duplicate_and_delete_handlers_support_undo_redo(clip_panel):
    panel, video, first, second = clip_panel

    # The split handler uses the timeline playhead, not the clip midpoint.
    panel.position.setValue(15)
    panel._split()
    assert len(video.clips) == 3
    split_right = next(clip for clip in video.clips if clip.name == "First clip (split)")
    assert (first.source_in, first.source_out, split_right.position, split_right.source_in) == (0, 15, 15, 15)
    panel._undo()
    assert len(video.clips) == 2
    assert first.source_out == 30
    panel._redo()
    assert len(video.clips) == 3
    assert first.source_out == 15

    # Duplicate the second clip at the next free position. Duplicating the
    # first clip here would target frame 15, which is occupied by split_right.
    panel.selected_clip_id = second.id
    panel._duplicate()
    assert len(video.clips) == 4
    duplicate = next(clip for clip in video.clips if clip.name == "Second clip copy")
    assert duplicate.position == 60
    panel._undo()
    assert len(video.clips) == 3
    panel._redo()
    assert len(video.clips) == 4

    panel.selected_clip_id = second.id
    panel._delete()
    assert second not in video.clips
    panel._undo()
    assert any(clip.id == second.id for clip in video.clips)
    panel._redo()
    assert all(clip.id != second.id for clip in video.clips)

