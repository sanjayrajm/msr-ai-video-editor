"""Recursive nested-sequence rendering orchestration tests."""
from pathlib import Path
from unittest.mock import patch

import pytest

from creative.render.ffmpeg import CreativeRenderError
from creative.render.timeline import render_timeline_recursive
from timeline.model.entities import Clip, Sequence, Track
from timeline.model.nested import NestedSequenceRef


def _sequence(name: str, media_id: str, duration: int = 60) -> Sequence:
    sequence = Sequence.create(name, fps_num=30, fps_den=1, width=640, height=360)
    track = Track.create("V1", "video")
    track.clips.append(Clip.create(media_id, 0, 0, duration, name))
    sequence.tracks.append(track)
    return sequence


def test_recursive_render_materializes_child_video_and_audio_layers(tmp_path):
    parent = _sequence("Parent", "parent-media", 120)
    child = _sequence("Child", "child-media", 60)
    ref = NestedSequenceRef(
        child.id, position=45, source_in=10, source_out=40, name="Inserted child"
    )
    parent.nested_sequence_refs.append(ref)
    parent_media = tmp_path / "parent.mp4"
    child_media = tmp_path / "child.mp4"
    parent_media.write_bytes(b"parent")
    child_media.write_bytes(b"child")
    calls = []

    def fake_render(sequence, media_paths, destination, **kwargs):
        destination = Path(destination)
        destination.write_bytes(b"rendered")
        calls.append((sequence, dict(media_paths), destination, {key: Path(value).is_file() for key, value in media_paths.items()}))
        return destination

    with patch("creative.render.timeline.render_timeline", side_effect=fake_render):
        output = render_timeline_recursive(
            parent, {child.id: child},
            {"parent-media": parent_media, "child-media": child_media},
            tmp_path / "final.mp4", ffmpeg="ffmpeg",
        )

    assert output == (tmp_path / "final.mp4").resolve()
    assert len(calls) == 2
    rendered_child, rendered_parent = calls
    assert rendered_child[0].id == child.id
    assert rendered_child[0].nested_sequence_refs == []
    parent_render_sequence, parent_paths, _, available_paths = rendered_parent
    assert parent_render_sequence.nested_sequence_refs == []
    nested_video = next(t for t in parent_render_sequence.tracks if t.name == "Nested video: Inserted child")
    nested_audio = next(t for t in parent_render_sequence.tracks if t.name == "Nested audio: Inserted child")
    video_clip = nested_video.clips[0]
    audio_clip = nested_audio.clips[0]
    assert (video_clip.position, video_clip.source_in, video_clip.source_out) == (45, 10, 40)
    assert (audio_clip.position, audio_clip.source_in, audio_clip.source_out) == (45, 10, 40)
    assert available_paths[video_clip.media_id] is True
    assert parent_paths[video_clip.media_id] == parent_paths[audio_clip.media_id]
    assert parent.nested_sequence_refs == [ref]  # Original project model is unchanged.


def test_recursive_render_rejects_missing_child_and_cycles(tmp_path):
    parent = Sequence.create("Parent")
    parent.nested_sequence_refs.append(
        NestedSequenceRef("missing", position=0, source_in=0, source_out=10)
    )
    with pytest.raises(CreativeRenderError, match="was not found"):
        render_timeline_recursive(parent, {}, {}, tmp_path / "missing.mp4", ffmpeg="ffmpeg")

    parent = _sequence("Parent", "parent-media", 20)
    child = _sequence("Child", "child-media", 20)
    parent.nested_sequence_refs.append(
        NestedSequenceRef(child.id, position=0, source_in=0, source_out=10)
    )
    child.nested_sequence_refs.append(
        NestedSequenceRef(parent.id, position=0, source_in=0, source_out=10)
    )
    media = tmp_path / "source.mp4"
    media.write_bytes(b"source")
    with patch("creative.render.timeline.render_timeline") as render:
        with pytest.raises(CreativeRenderError, match="Circular nested sequence reference"):
            render_timeline_recursive(
                parent, {child.id: child},
                {"parent-media": media, "child-media": media},
                tmp_path / "cycle.mp4", ffmpeg="ffmpeg",
            )
    render.assert_not_called()


def test_recursive_render_conforms_mismatched_frame_rates(tmp_path):
    parent = _sequence("Parent", "parent-media")
    child = _sequence("Child", "child-media")
    child.fps_num = 24
    parent.nested_sequence_refs.append(
        NestedSequenceRef(child.id, position=0, source_in=0, source_out=20)
    )
    media = tmp_path / "source.mp4"
    media.write_bytes(b"source")
    calls = []

    def fake_render(sequence, media_paths, destination, **kwargs):
        destination = Path(destination)
        destination.write_bytes(b"rendered")
        return destination

    def fake_atomic(args, temporary, target, cancel, failure_message):
        calls.append(args)
        temporary.write_bytes(b"conformed")
        import os
        os.replace(temporary, target)
        return target

    with patch("creative.render.timeline.render_timeline", side_effect=fake_render):
        with patch("creative.render.timeline._run_atomic", side_effect=fake_atomic):
            render_timeline_recursive(
                parent, {child.id: child},
                {"parent-media": media, "child-media": media},
                tmp_path / "fps.mp4", ffmpeg="ffmpeg",
            )

    assert len(calls) == 1
    assert "fps=30/1" in calls[0]
    assert "-fps_mode" in calls[0]
    assert "-vsync" not in calls[0]
