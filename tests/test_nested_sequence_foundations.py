from timeline.model.entities import Sequence
from timeline.model.nested import NestedSequenceRef
from timeline.compiler.compiler import TimelineCompiler
from timeline.validation.validator import TimelineValidator


def test_nested_sequence_reference_round_trips_and_compiles_to_ir():
    parent = Sequence.create("Parent")
    child = Sequence.create("Child")
    ref = NestedSequenceRef(
        sequence_id=child.id,
        position=48,
        source_in=12,
        source_out=72,
        name="Child segment",
    )
    parent.nested_sequence_refs.append(ref)

    restored = Sequence.from_dict(parent.to_dict())
    assert restored.nested_sequence_refs[0].to_dict() == ref.to_dict()
    assert restored.nested_sequence_refs[0].duration == 60
    assert restored.duration_frames == 108

    ir = TimelineCompiler().compile(restored)
    assert ir["nested_sequence_refs"] == [ref.to_dict()]


def test_nested_sequence_reference_validation_rejects_bad_ranges_and_self_reference():
    sequence = Sequence.create("Parent")
    sequence.nested_sequence_refs.append(
        NestedSequenceRef(
            sequence_id=sequence.id,
            position=-1,
            source_in=20,
            source_out=10,
        )
    )

    codes = {issue.code for issue in TimelineValidator().validate(sequence)}
    assert "self_nested_sequence" in codes
    assert "invalid_nested_sequence_range" in codes
