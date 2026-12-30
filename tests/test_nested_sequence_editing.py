"""Undo/redo regression coverage for nested-sequence timeline edits."""
from timeline.commands.base import SnapshotCommand
from timeline.model.entities import Sequence
from timeline.model.nested import NestedSequenceRef
from timeline.service import TimelineService


def _reference(sequence, reference_id):
    return next(item for item in sequence.nested_sequence_refs if item.id == reference_id)


def test_nested_sequence_move_trim_delete_support_undo_and_redo():
    parent = Sequence.create("Parent")
    reference = NestedSequenceRef(
        "child-sequence", position=20, source_in=5, source_out=45,
        name="Child section",
    )
    parent.nested_sequence_refs.append(reference)
    service = TimelineService(parent)

    service.execute(SnapshotCommand(
        parent, lambda: setattr(_reference(parent, reference.id), "position", 70)
    ))
    assert _reference(parent, reference.id).position == 70
    assert service.undo()
    assert _reference(parent, reference.id).position == 20
    assert service.redo()
    assert _reference(parent, reference.id).position == 70

    def trim():
        item = _reference(parent, reference.id)
        item.source_in = 10
        item.source_out = 35

    service.execute(SnapshotCommand(parent, trim))
    assert (_reference(parent, reference.id).source_in, _reference(parent, reference.id).source_out) == (10, 35)
    assert parent.duration_frames == 95
    assert service.undo()
    assert (_reference(parent, reference.id).source_in, _reference(parent, reference.id).source_out) == (5, 45)
    assert service.redo()
    assert (_reference(parent, reference.id).source_in, _reference(parent, reference.id).source_out) == (10, 35)

    service.execute(SnapshotCommand(
        parent, lambda: parent.nested_sequence_refs.remove(_reference(parent, reference.id))
    ))
    assert parent.nested_sequence_refs == []
    assert service.undo()
    assert _reference(parent, reference.id).name == "Child section"
    assert service.redo()
    assert parent.nested_sequence_refs == []
