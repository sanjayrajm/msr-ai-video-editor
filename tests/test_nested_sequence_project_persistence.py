"""Project persistence coverage for primary and nested child sequences."""
from project.model import Project
from timeline.model.entities import Clip, Sequence, Track
from timeline.model.nested import NestedSequenceRef
from timeline.serialization.repository import TimelineRepository
from timeline.compiler.compiler import TimelineCompiler


def _sequence(name: str, duration: int) -> Sequence:
    sequence = Sequence.create(name)
    track = Track.create("V1")
    track.clips.append(Clip.create(f"media-{name}", 0, 0, duration, name))
    sequence.tracks.append(track)
    return sequence


def test_project_round_trips_primary_and_child_sequences(tmp_path):
    project = Project.create("Nested project")
    primary = _sequence("Primary", 100)
    child = _sequence("Child", 60)
    grandchild = _sequence("Grandchild", 30)
    primary.nested_sequence_refs.append(
        NestedSequenceRef(child.id, position=10, source_in=0, source_out=50)
    )
    child.nested_sequence_refs.append(
        NestedSequenceRef(grandchild.id, position=5, source_in=0, source_out=20)
    )

    repository = TimelineRepository()
    repository.save(project, primary)
    repository.save_sequence(project, child)
    repository.save_sequence(project, grandchild)

    path = tmp_path / "nested-project.msrproj"
    project.save(path)
    reopened = Project.load(path)

    assert repository.load(reopened).to_dict() == primary.to_dict()
    assert repository.load_sequence(reopened, child.id).to_dict() == child.to_dict()
    assert repository.load_sequence(reopened, grandchild.id).to_dict() == grandchild.to_dict()

    lookup = repository.load_sequence_lookup(reopened)
    ir = TimelineCompiler().compile_recursive(primary, lookup)
    child_ir = ir["resolved_nested_sequences"][0]["child"]
    assert child_ir["sequence"]["id"] == child.id
    assert child_ir["resolved_nested_sequences"][0]["child"]["sequence"]["id"] == grandchild.id


def test_legacy_project_without_sequence_registry_loads(tmp_path):
    project = Project.create("Legacy compatible")
    primary = _sequence("Primary", 40)
    TimelineRepository().save(project, primary)
    path = tmp_path / "legacy-compatible.msrproj"
    project.save(path)

    raw = path.read_text(encoding="utf-8")
    import json
    data = json.loads(raw)
    data.pop("sequences")
    path.write_text(json.dumps(data), encoding="utf-8")

    reopened = Project.load(path)
    assert reopened.sequences == {}
    assert TimelineRepository().load_sequence_lookup(reopened)[primary.id].to_dict() == primary.to_dict()
