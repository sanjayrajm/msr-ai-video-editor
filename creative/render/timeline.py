"""Timeline-to-FFmpeg export pipeline.

Version 1 intentionally renders one visible video track plus any number of
audio tracks. Unsupported overlapping video layers fail loudly rather than
silently producing an incomplete export.
"""
from __future__ import annotations

import math
import os
from fractions import Fraction
import tempfile
from pathlib import Path
from typing import Callable, Mapping

from creative.color import ColorCorrection
from creative.color import build_color_filter
from creative.lut.cube import load_cube
from creative.render.effects_transitions import build_effect_filter
from creative.render.ffmpeg import CreativeRenderError, _run_atomic, _escape_filter_path
from creative.titles.models import TitleOverlay
from timeline.model.entities import Clip, Sequence, Track
from timeline.validation.validator import TimelineValidator


_TRANSITIONS = {
    "dissolve": "fade",
    "wipe_left": "wipeleft",
    "wipe_right": "wiperight",
    "crossfade": "fade",
}


def _finite_positive(value: float, label: str) -> None:
    if not math.isfinite(value) or value <= 0:
        raise CreativeRenderError(f"{label} must be a finite positive number")


def render_timeline(
    sequence: Sequence,
    media_paths: Mapping[str, str | Path],
    destination: str | Path,
    *,
    effects_by_clip: Mapping[str, list] | None = None,
    titles: list[TitleOverlay] | None = None,
    color_correction: ColorCorrection | None = None,
    lut_path: str | Path | None = None,
    cancel: Callable[[], bool] | None = None,
    ffmpeg: str | None = None,
    video_codec: str = "libx264",
    crf: int = 18,
    preset: str = "medium",
) -> Path:
    """Render a sequence non-destructively into one MP4 file.

    Clips are trimmed in source-frame space, normalized to the sequence
    dimensions and frame rate, and assembled in timeline order. Explicit
    sequence transitions are applied between their referenced adjacent clips.
    Audio-track clips are trimmed, delayed to timeline position, then mixed.
    """
    if video_codec not in {"libx264", "libx265"}:
        raise CreativeRenderError("Unsupported video codec")
    if isinstance(crf, bool) or not isinstance(crf, int) or not 0 <= crf <= 51:
        raise CreativeRenderError("CRF must be an integer between 0 and 51")
    if preset not in {"ultrafast", "superfast", "veryfast", "faster", "fast",
                      "medium", "slow", "slower", "veryslow"}:
        raise CreativeRenderError("Unsupported encoding preset")
    if not isinstance(sequence, Sequence):
        raise CreativeRenderError("A valid Sequence is required")

    issues = TimelineValidator().validate(sequence, set(media_paths))
    if issues:
        raise CreativeRenderError("Timeline validation failed: " + "; ".join(x.message for x in issues))

    video_tracks = [t for t in sequence.tracks if t.kind == "video" and t.visible]
    solo_video = [t for t in video_tracks if t.solo]
    if solo_video:
        video_tracks = solo_video
    active_video_tracks = [
        track for track in video_tracks
        if any(clip.enabled for clip in track.clips)
    ]
    if len(active_video_tracks) > 1:
        from creative.render.multilayer import render_multilayer_timeline
        return render_multilayer_timeline(
            sequence, media_paths, destination,
            effects_by_clip=effects_by_clip, titles=titles,
            color_correction=color_correction, lut_path=lut_path,
            cancel=cancel, ffmpeg=ffmpeg, video_codec=video_codec,
            crf=crf, preset=preset,
        )
    if len(active_video_tracks) != 1:
        raise CreativeRenderError(
            "Timeline export requires at least one enabled clip on a visible video track."
        )
    all_clip_ids = [clip.id for track in sequence.tracks for clip in track.clips]
    if len(all_clip_ids) != len(set(all_clip_ids)):
        raise CreativeRenderError("Clip IDs must be unique across all timeline tracks")
    video_track = active_video_tracks[0]
    clips = sorted((c for c in video_track.clips if c.enabled), key=lambda c: (c.position, c.id))
    if not clips:
        raise CreativeRenderError("The selected video track has no enabled clips")
    if not sequence.tracks:
        raise CreativeRenderError("The timeline has no tracks")

    fps = sequence.fps_num / sequence.fps_den
    _finite_positive(fps, "Sequence frame rate")
    width, height = sequence.width, sequence.height
    if width <= 0 or height <= 0:
        raise CreativeRenderError("Sequence dimensions must be positive")

    target = Path(destination).expanduser().resolve()
    sources: dict[str, Path] = {}
    for clip in clips:
        if clip.media_id not in media_paths:
            raise CreativeRenderError(f"No media path supplied for clip {clip.name}")
        path = Path(media_paths[clip.media_id]).expanduser().resolve()
        if not path.is_file():
            raise CreativeRenderError(f"Media file does not exist for clip {clip.name}: {path}")
        sources[clip.id] = path
    for track in sequence.tracks:
        if track.kind == "audio" and not track.muted and (not any(t.solo for t in sequence.tracks) or track.solo):
            for clip in track.clips:
                if not clip.enabled:
                    continue
                if clip.media_id not in media_paths:
                    raise CreativeRenderError(f"No media path supplied for audio clip {clip.name}")
                path = Path(media_paths[clip.media_id]).expanduser().resolve()
                if not path.is_file():
                    raise CreativeRenderError(f"Audio file does not exist for clip {clip.name}: {path}")
                sources[clip.id] = path
    if target in set(sources.values()):
        raise CreativeRenderError("Output must be different from every source media file")

    transitions = {
        (item.left_clip_id, item.right_clip_id): item
        for item in sequence.transitions
    }
    adjacent_pairs = {(left.id, right.id) for left, right in zip(clips, clips[1:])}
    for pair, item in transitions.items():
        if item.kind not in {"cut", *_TRANSITIONS.keys()}:
            raise CreativeRenderError(f"Unsupported timeline transition type: {item.kind}")
        if pair not in adjacent_pairs:
            raise CreativeRenderError("Timeline transitions must connect adjacent clips on the selected video track")
        left_clip = next(clip for clip in clips if clip.id == pair[0])
        right_clip = next(clip for clip in clips if clip.id == pair[1])
        if left_clip.end != right_clip.position:
            raise CreativeRenderError("A transition requires clips to be contiguous on the timeline")

    selected_effects = effects_by_clip or {}
    for clip_id, stack in selected_effects.items():
        if clip_id not in {c.id for c in clips}:
            raise CreativeRenderError(f"Effect stack references unknown video clip: {clip_id}")
        build_effect_filter(stack)

    if color_correction is not None and not isinstance(color_correction, ColorCorrection):
        raise CreativeRenderError("color_correction must be a ColorCorrection instance")
    lut_file = None
    if lut_path is not None:
        lut_file = Path(lut_path).expanduser().resolve()
        if not lut_file.is_file():
            raise CreativeRenderError(f"LUT file does not exist: {lut_file}")
        try:
            load_cube(lut_file)
        except (OSError, ValueError) as exc:
            raise CreativeRenderError(f"Invalid 3D LUT: {exc}") from exc

    title_items = titles or []
    if any(not isinstance(item, TitleOverlay) for item in title_items):
        raise CreativeRenderError("All title entries must be TitleOverlay instances")
    for item in title_items:
        if item.end_frame > sequence.duration_frames:
            raise CreativeRenderError("Title overlay extends beyond the sequence duration")

    executable = ffmpeg
    if not executable:
        import shutil
        executable = shutil.which("ffmpeg")
    if not executable:
        raise CreativeRenderError("FFmpeg was not found on PATH")

    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{target.stem}-", suffix=target.suffix, dir=target.parent)
    os.close(fd)
    temporary = Path(temp_name)
    try:
        with tempfile.TemporaryDirectory(prefix="msr-timeline-render-") as folder:
            graph: list[str] = []
            args: list[str] = [str(executable), "-hide_banner", "-nostdin", "-y"]
            input_index: dict[str, int] = {}
            for clip in clips:
                path = sources[clip.id]
                input_index[clip.id] = len(input_index)
                if path.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".tif", ".tiff"}:
                    args.extend(["-loop", "1", "-framerate", f"{fps:.8f}", "-i", str(path)])
                else:
                    args.extend(["-i", str(path)])
            audio_clips = []
            for track in sequence.tracks:
                if track.kind != "audio" or track.muted:
                    continue
                if any(t.solo for t in sequence.tracks) and not track.solo:
                    continue
                for clip in sorted(track.clips, key=lambda c: c.position):
                    if clip.enabled:
                        audio_clips.append((track, clip))
            for _, clip in audio_clips:
                input_index[clip.id] = len(input_index)
                args.extend(["-i", str(sources[clip.id])])

            segment_labels: list[str] = []
            segment_durations: list[float] = []
            segment_clip_ids: list[str | None] = []
            previous_end = 0
            for index, clip in enumerate(clips):
                if clip.position < previous_end:
                    raise CreativeRenderError("Overlapping clips on the selected video track cannot be exported")
                if clip.position > previous_end:
                    gap = (clip.position - previous_end) / fps
                    label = f"gap{index}"
                    graph.append(
                        f"color=c=black:s={width}x{height}:r={fps:.8f}:d={gap:.8f},"
                        f"format=yuv420p[{label}]"
                    )
                    segment_labels.append(label)
                    segment_durations.append(gap)
                    segment_clip_ids.append(None)

                source_in = clip.source_in / fps
                duration = clip.duration / fps
                input_id = input_index[clip.id]
                chain = (
                    f"[{input_id}:v:0]trim=start={source_in:.8f}:duration={duration:.8f},"
                    f"setpts=PTS-STARTPTS,fps={fps:.8f},settb=AVTB,"
                    f"scale={width}:{height}:force_original_aspect_ratio=decrease,"
                    f"pad={width}:{height}:(ow-iw)/2:(oh-ih)/2,setsar=1,format=yuv420p"
                )
                effect_chain = build_effect_filter(selected_effects.get(clip.id, []))
                if effect_chain:
                    chain += "," + effect_chain
                if color_correction is not None:
                    chain += "," + build_color_filter(color_correction)
                if lut_file is not None:
                    chain += ",lut3d=file=" + _escape_filter_path(lut_file)
                label = f"clip{index}"
                graph.append(chain + f"[{label}]")
                segment_labels.append(label)
                segment_durations.append(duration)
                segment_clip_ids.append(clip.id)
                previous_end = clip.end

            current = segment_labels[0]
            current_duration = segment_durations[0]
            for index in range(1, len(segment_labels)):
                next_label = segment_labels[index]
                next_duration = segment_durations[index]
                left_id = segment_clip_ids[index - 1]
                right_id = segment_clip_ids[index]
                transition = transitions.get((left_id, right_id)) if left_id and right_id else None
                output = f"joined{index}"
                if transition and transition.kind != "cut":
                    duration = transition.duration / fps
                    adjacent_left = next((clip for clip in clips if clip.id == left_id), None)
                    adjacent_right = next((clip for clip in clips if clip.id == right_id), None)
                    if adjacent_left is None or adjacent_right is None or duration > min(adjacent_left.duration, adjacent_right.duration) / fps:
                        raise CreativeRenderError("Transition duration exceeds an adjacent clip duration")
                    name = _TRANSITIONS[transition.kind]
                    offset = current_duration - duration
                    graph.append(
                        f"[{current}][{next_label}]xfade=transition={name}:"
                        f"duration={duration:.8f}:offset={offset:.8f}[{output}]"
                    )
                    current_duration += next_duration - duration
                else:
                    graph.append(
                        f"[{current}][{next_label}]concat=n=2:v=1:a=0[{output}]"
                    )
                    current_duration += next_duration
                current = output

            final_video = current
            if title_items:
                title_filters = []
                for index, title in enumerate(title_items):
                    text_path = Path(folder) / f"title-{index}.txt"
                    text_path.write_text(title.text, encoding="utf-8")
                    template = title.template
                    font_size = template.font_size if template else 64
                    color = template.color[:7] if template else "#FFFFFF"
                    alignment = template.alignment if template else "center"
                    x = {
                        "left": f"w*{title.x:.8f}",
                        "center": f"w*{title.x:.8f}-text_w/2",
                        "right": f"w*{title.x:.8f}-text_w",
                    }[alignment]
                    y = f"h*{title.y:.8f}-text_h/2"
                    start = title.start_frame / fps
                    end = title.end_frame / fps
                    enable = f"between(t\\,{start:.8f}\\,{end:.8f})"
                    title_filters.append(
                        "drawtext=textfile=" + _escape_filter_path(text_path)
                        + f":fontcolor={color}:fontsize={font_size}:x={x}:y={y}:"
                        + f"enable='{enable}'"
                    )
                graph.append(f"[{final_video}]" + ",".join(title_filters) + "[titled]")
                final_video = "titled"

            audio_labels = []
            for audio_index, (track, clip) in enumerate(audio_clips):
                input_id = input_index[clip.id]
                start = clip.source_in / fps
                duration = clip.duration / fps
                delay_ms = round(clip.position / fps * 1000)
                label = f"audio{audio_index}"
                settings = clip.creative_settings or {}
                gain_db = float(settings.get("gain_db", 0.0))
                fade_in_frames = int(settings.get("fade_in_frames", 0))
                fade_out_frames = int(settings.get("fade_out_frames", 0))
                if not math.isfinite(gain_db) or not -60.0 <= gain_db <= 24.0:
                    raise CreativeRenderError(f"Invalid audio gain for clip {clip.name}")
                if min(fade_in_frames, fade_out_frames) < 0 or fade_in_frames + fade_out_frames > clip.duration:
                    raise CreativeRenderError(f"Invalid audio fade range for clip {clip.name}")
                audio_filters = [f"atrim=start={start:.8f}:duration={duration:.8f}", "asetpts=PTS-STARTPTS"]
                if fade_in_frames:
                    audio_filters.append(f"afade=t=in:st=0:d={fade_in_frames / fps:.8f}")
                if fade_out_frames:
                    fade_duration = fade_out_frames / fps
                    audio_filters.append(f"afade=t=out:st={max(0.0, duration - fade_duration):.8f}:d={fade_duration:.8f}")
                audio_filters.extend([f"volume={gain_db:.3f}dB", f"adelay=delays={delay_ms}:all=1"])
                graph.append(f"[{input_id}:a:0]" + ",".join(audio_filters) + f"[{label}]")
                audio_labels.append(f"[{label}]")
            if audio_labels:
                graph.append(
                    "".join(audio_labels) + f"amix=inputs={len(audio_labels)}:duration=longest:normalize=1[aout]"
                )

            args.extend(["-filter_complex", ";".join(graph), "-map", f"[{final_video}]"])
            if audio_labels:
                args.extend(["-map", "[aout]"])
            else:
                args.extend(["-an"])
            args.extend([
                "-c:v", video_codec, "-preset", preset, "-crf", str(crf),
                "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(temporary)
            ])
            return _run_atomic(
                args, temporary, target, cancel,
                "FFmpeg timeline render failed. Check source codecs, audio streams, filters and transition compatibility."
            )
    except Exception:
        temporary.unlink(missing_ok=True)
        raise



def render_timeline_recursive(
    sequence: Sequence,
    sequence_lookup: Mapping[str, Sequence],
    media_paths: Mapping[str, str | Path],
    destination: str | Path,
    *,
    effects_by_clip: Mapping[str, list] | None = None,
    titles: list[TitleOverlay] | None = None,
    color_correction: ColorCorrection | None = None,
    lut_path: str | Path | None = None,
    cancel: Callable[[], bool] | None = None,
    ffmpeg: str | None = None,
    video_codec: str = "libx264",
    crf: int = 18,
    preset: str = "medium",
) -> Path:
    """Render nested sequence references recursively as real FFmpeg media layers.

    Child sequences are rendered to temporary MP4 files first. Each enabled
    reference is then represented as a video layer and an audio clip in the
    parent render, preserving its parent-timeline placement and source range.
    Child output is temporary; source project data and media are never changed.
    """
    import copy
    import shutil

    if not isinstance(sequence, Sequence):
        raise CreativeRenderError("A valid Sequence is required")
    executable = ffmpeg or shutil.which("ffmpeg")
    if not executable:
        raise CreativeRenderError("FFmpeg was not found on PATH")

    def render_node(current: Sequence, target: Path, ancestry: tuple[str, ...], temp_root: Path) -> Path:
        if current.id in ancestry:
            chain = " -> ".join((*ancestry, current.id))
            raise CreativeRenderError(f"Circular nested sequence reference: {chain}")
        issues = TimelineValidator().validate(current, set(media_paths))
        if issues:
            raise CreativeRenderError(
                "Timeline validation failed: " + "; ".join(item.message for item in issues)
            )
        next_ancestry = (*ancestry, current.id)
        working = copy.deepcopy(current)
        working.nested_sequence_refs = []
        working_paths = dict(media_paths)
        for index, ref in enumerate(current.nested_sequence_refs):
            if not ref.enabled:
                continue
            if ref.sequence_id in next_ancestry:
                chain = " -> ".join((*next_ancestry, ref.sequence_id))
                raise CreativeRenderError(f"Circular nested sequence reference: {chain}")
            child = sequence_lookup.get(ref.sequence_id)
            if child is None:
                raise CreativeRenderError(
                    f"Nested sequence {ref.sequence_id} referenced by {current.name} was not found"
                )
            if child.id != ref.sequence_id:
                raise CreativeRenderError(
                    f"Nested sequence lookup key {ref.sequence_id} does not match child ID {child.id}"
                )
            if ref.source_out > child.duration_frames:
                raise CreativeRenderError(
                    f"Nested sequence range for {ref.name} exceeds child sequence duration"
                )
            child_path = temp_root / f"nested-{current.id}-{ref.id}.mp4"
            parent_rate = current.frame_rate
            child_rate = child.frame_rate
            parent_fps = float(parent_rate)
            child_fps = float(child_rate)
            if not math.isfinite(parent_fps) or parent_fps <= 0 or not math.isfinite(child_fps) or child_fps <= 0:
                raise CreativeRenderError("Nested sequence frame rates must be positive")
            render_node(child, child_path, next_ancestry, temp_root)

            # render_timeline and render_multilayer_timeline interpret clip source
            # frames in the parent sequence's frame domain. When the child has a
            # different rate, first conform its rendered media to the parent rate,
            # then map both source-range boundaries using exact rational arithmetic.
            if parent_rate != child_rate:
                conformed_path = temp_root / f"nested-conformed-{current.id}-{ref.id}.mp4"
                fd, temp_name = tempfile.mkstemp(
                    prefix=f".{conformed_path.stem}-", suffix=conformed_path.suffix,
                    dir=conformed_path.parent,
                )
                os.close(fd)
                temporary = Path(temp_name)
                try:
                    rate_filter = f"fps={parent_rate.numerator}/{parent_rate.denominator}"
                    conform_args = [
                        str(executable), "-hide_banner", "-nostdin", "-y",
                        "-i", str(child_path), "-map", "0:v:0", "-map", "0:a?",
                        "-vf", rate_filter, "-fps_mode", "cfr",
                        "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18",
                        "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k",
                        "-ar", "48000", "-movflags", "+faststart", str(temporary),
                    ]
                    _run_atomic(
                        conform_args, temporary, conformed_path, cancel,
                        f"Could not conform nested sequence {ref.name} from {child_rate} to {parent_rate} fps",
                    )
                except Exception:
                    temporary.unlink(missing_ok=True)
                    raise

                ratio = parent_rate / child_rate
                source_start = (ref.source_in * ratio.numerator) // ratio.denominator
                source_end = (
                    ref.source_out * ratio.numerator + ratio.denominator - 1
                ) // ratio.denominator
                if source_end <= source_start:
                    raise CreativeRenderError(
                        f"Nested sequence range for {ref.name} is shorter than one parent frame"
                    )
                child_path = conformed_path
            else:
                source_start = ref.source_in
                source_end = ref.source_out

            media_id = f"__nested_{ref.id}"
            working_paths[media_id] = child_path

            video_track = Track.create(f"Nested video: {ref.name}", "video")
            video_track.clips.append(
                Clip.create(media_id, ref.position, source_start, source_end, ref.name)
            )
            working.tracks.append(video_track)

            audio_track = Track.create(f"Nested audio: {ref.name}", "audio")
            audio_track.clips.append(
                Clip.create(media_id, ref.position, source_start, source_end, ref.name)
            )
            working.tracks.append(audio_track)

        return render_timeline(
            working, working_paths, target,
            effects_by_clip=effects_by_clip if current.id == sequence.id else None,
            titles=titles if current.id == sequence.id else None,
            color_correction=color_correction if current.id == sequence.id else None,
            lut_path=lut_path if current.id == sequence.id else None,
            cancel=cancel, ffmpeg=executable, video_codec=video_codec,
            crf=crf, preset=preset,
        )

    final_target = Path(destination).expanduser().resolve()
    final_target.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="msr-nested-render-") as folder:
        return render_node(sequence, final_target, (), Path(folder))
