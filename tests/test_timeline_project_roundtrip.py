"""Project-file round-trip coverage for timeline edits and history behavior."""
from project.model import Project
from timeline.commands.base import SnapshotCommand
from timeline.model.entities import Clip, Sequence, Track
from timeline.serialization.repository import TimelineRepository
from timeline.service import TimelineService


def _edited_project():
    project = Project.create("Timeline round trip", 30000, 1001, 1280, 720)
    sequence = Sequence.create("Main sequence", 30000, 1001, 1280, 720)
    video = Track.create("V1", "video")
    audio = Track.create("A1", "audio")
    video.clips.append(Clip.create("video-media", 12, 30, 150, "Opening"))
    audio.clips.append(Clip.create("audio-media", 0, 0, 180, "Music"))
    sequence.tracks.extend([video, audio])
    TimelineRepository().save(project, sequence)
    return project, sequence


def test_timeline_edits_survive_project_save_and_reopen(tmp_path):
    project, sequence = _edited_project()
    path = tmp_path / "timeline.msrproj"

    project.save(path)
    reopened_project = Project.load(path)
    reopened = TimelineRepository().load(reopened_project)

    assert reopened is not None
    assert reopened.to_dict() == sequence.to_dict()
    assert reopened.frame_rate == sequence.frame_rate
    assert reopened.duration_frames == 180
    assert [track.kind for track in reopened.tracks] == ["video", "audio"]
    assert reopened.tracks[0].clips[0].source_in == 30


def test_undo_redo_state_can_be_saved_and_reopened_deterministically(tmp_path):
    project, sequence = _edited_project()
    service = TimelineService(sequence)
    track = sequence.tracks[0]

    service.execute(SnapshotCommand(sequence, lambda: setattr(track, "muted", True)))
    assert service.undo() is True
    project.timeline = sequence.to_dict()
    undone_path = tmp_path / "undone.msrproj"
    project.save(undone_path)

    reopened_undone = TimelineRepository().load(Project.load(undone_path))
    assert reopened_undone is not None
    assert reopened_undone.tracks[0].muted is False

    assert service.redo() is True
    project.timeline = sequence.to_dict()
    redone_path = tmp_path / "redone.msrproj"
    project.save(redone_path)

    reopened_redone = TimelineRepository().load(Project.load(redone_path))
    assert reopened_redone is not None
    assert reopened_redone.tracks[0].muted is True
    assert reopened_redone.to_dict() == sequence.to_dict()
