import pytest

from timeline.compiler.compiler import TimelineCompileError, TimelineCompiler
from timeline.model.entities import Clip, Sequence, Track
from timeline.model.nested import NestedSequenceRef


def _sequence_with_duration(name, duration):
    sequence = Sequence.create(name)
    track = Track.create("V1")
    track.clips.append(Clip.create(f"media-{name}", 0, 0, duration, name))
    sequence.tracks.append(track)
    return sequence


def test_recursive_compiler_resolves_nested_sequence_tree():
    parent = _sequence_with_duration("Parent", 150)
    child = _sequence_with_duration("Child", 120)
    grandchild = _sequence_with_duration("Grandchild", 80)
    child.nested_sequence_refs.append(
        NestedSequenceRef(grandchild.id, position=10, source_in=0, source_out=60)
    )
    parent.nested_sequence_refs.append(
        NestedSequenceRef(child.id, position=30, source_in=12, source_out=100)
    )

    ir = TimelineCompiler().compile_recursive(
        parent,
        {child.id: child, grandchild.id: grandchild},
    )

    child_ir = ir["resolved_nested_sequences"][0]["child"]
    assert child_ir["sequence"]["id"] == child.id
    assert child_ir["resolved_nested_sequences"][0]["child"]["sequence"]["id"] == grandchild.id


def test_recursive_compiler_reports_missing_child_sequence():
    parent = Sequence.create("Parent")
    parent.nested_sequence_refs.append(
        NestedSequenceRef("missing-child", position=0, source_in=0, source_out=10)
    )

    with pytest.raises(TimelineCompileError, match="was not found"):
        TimelineCompiler().compile_recursive(parent, {})


def test_recursive_compiler_rejects_circular_sequence_graph():
    parent = _sequence_with_duration("Parent", 20)
    child = _sequence_with_duration("Child", 20)
    parent.nested_sequence_refs.append(
        NestedSequenceRef(child.id, position=0, source_in=0, source_out=10)
    )
    child.nested_sequence_refs.append(
        NestedSequenceRef(parent.id, position=0, source_in=0, source_out=10)
    )

    with pytest.raises(TimelineCompileError, match="Circular nested sequence reference"):
        TimelineCompiler().compile_recursive(parent, {child.id: child})


def test_recursive_compiler_rejects_child_source_range_past_duration():
    parent = Sequence.create("Parent")
    child = _sequence_with_duration("Child", 40)
    parent.nested_sequence_refs.append(
        NestedSequenceRef(child.id, position=0, source_in=0, source_out=41)
    )

    with pytest.raises(TimelineCompileError, match="exceeds child sequence duration"):
        TimelineCompiler().compile_recursive(parent, {child.id: child})
