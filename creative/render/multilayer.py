"""Multi-track video compositing for timeline exports."""
from __future__ import annotations

import math
import os
import shutil
import tempfile
from pathlib import Path
from typing import Callable, Mapping

from creative.color import ColorCorrection, build_color_filter
from creative.lut.cube import load_cube
from creative.render.effects_transitions import build_effect_filter
from creative.render.ffmpeg import CreativeRenderError, _run_atomic, _escape_filter_path
from creative.titles.models import TitleOverlay
from timeline.model.entities import Sequence
from timeline.validation.validator import TimelineValidator


def render_multilayer_timeline(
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
    """Composite all enabled clips on visible video tracks in track order.

    Clip creative_settings supports opacity (0..1), x/y pixel offsets and
    scale_x/scale_y multipliers. Track order is bottom-to-top. Audio tracks
    are mixed independently and retain their timeline offsets.
    """
    if video_codec not in {"libx264", "libx265"}:
        raise CreativeRenderError("Unsupported video codec")
    if isinstance(crf, bool) or not isinstance(crf, int) or not 0 <= crf <= 51:
        raise CreativeRenderError("CRF must be an integer between 0 and 51")
    if preset not in {"ultrafast", "superfast", "veryfast", "faster", "fast",
                      "medium", "slow", "slower", "veryslow"}:
        raise CreativeRenderError("Unsupported encoding preset")
    issues = TimelineValidator().validate(sequence, set(media_paths))
    if issues:
        raise CreativeRenderError("Timeline validation failed: " + "; ".join(x.message for x in issues))

    video_tracks = [track for track in sequence.tracks if track.kind == "video" and track.visible]
    solo_video = [track for track in video_tracks if track.solo]
    if solo_video:
        video_tracks = solo_video
    video_clips = [
        (track, clip)
        for track in video_tracks
        for clip in sorted(track.clips, key=lambda item: (item.position, item.id))
        if clip.enabled
    ]
    if not video_clips:
        raise CreativeRenderError("The timeline has no enabled clips on a visible video track")
    selected_effects = effects_by_clip or {}
    visible_clip_ids = {clip.id for _, clip in video_clips}
    for clip_id, stack in selected_effects.items():
        if clip_id not in visible_clip_ids:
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
    clip_ids = [clip.id for track in sequence.tracks for clip in track.clips]
    if len(clip_ids) != len(set(clip_ids)):
        raise CreativeRenderError("Clip IDs must be unique across all timeline tracks")

    fps = sequence.fps_num / sequence.fps_den
    if not math.isfinite(fps) or fps <= 0 or sequence.width <= 0 or sequence.height <= 0:
        raise CreativeRenderError("Sequence frame rate and dimensions must be positive")
    duration_frames = sequence.duration_frames
    if duration_frames <= 0:
        raise CreativeRenderError("Sequence duration must be positive")
    duration = duration_frames / fps

    target = Path(destination).expanduser().resolve()
    sources: dict[str, Path] = {}
    for track, clip in video_clips:
        path = Path(media_paths[clip.media_id]).expanduser().resolve()
        if not path.is_file():
            raise CreativeRenderError(f"Media file does not exist for clip {clip.name}: {path}")
        sources[clip.id] = path

    audio_clips = []
    for track in sequence.tracks:
        if track.kind != "audio" or track.muted:
            continue
        if any(item.solo for item in sequence.tracks) and not track.solo:
            continue
        for clip in sorted(track.clips, key=lambda item: (item.position, item.id)):
            if clip.enabled:
                path = Path(media_paths[clip.media_id]).expanduser().resolve()
                if not path.is_file():
                    raise CreativeRenderError(f"Audio file does not exist for clip {clip.name}: {path}")
                sources[clip.id] = path
                audio_clips.append((track, clip))
    if target in set(sources.values()):
        raise CreativeRenderError("Output must be different from every source media file")

    executable = ffmpeg or shutil.which("ffmpeg")
    if not executable:
        raise CreativeRenderError("FFmpeg was not found on PATH")
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, temp_name = tempfile.mkstemp(prefix=f".{target.stem}-", suffix=target.suffix, dir=target.parent)
    os.close(fd)
    temporary = Path(temp_name)

    try:
        with tempfile.TemporaryDirectory(prefix="msr-multilayer-render-") as folder:
            args = [str(executable), "-hide_banner", "-nostdin", "-y"]
            input_index: dict[str, int] = {}
            for track, clip in video_clips:
                input_index[clip.id] = len(input_index)
                args.extend(["-i", str(sources[clip.id])])
            for track, clip in audio_clips:
                input_index[clip.id] = len(input_index)
                args.extend(["-i", str(sources[clip.id])])

            graph = [
                f"color=c=black@0.0:s={sequence.width}x{sequence.height}:r={fps:.8f}:d={duration:.8f},format=rgba[canvas0]"
            ]
            transitions = {
                (item.left_clip_id, item.right_clip_id): item
                for item in sequence.transitions
            }
            incoming: dict[str, float] = {}
            outgoing: dict[str, float] = {}
            for item in sequence.transitions:
                if item.kind not in {"dissolve", "crossfade"}:
                    raise CreativeRenderError(f"Unsupported multilayer transition type: {item.kind}")
                left = next((clip for track, clip in video_clips if clip.id == item.left_clip_id), None)
                right = next((clip for track, clip in video_clips if clip.id == item.right_clip_id), None)
                if left is None or right is None or item.duration <= 0:
                    raise CreativeRenderError("Multilayer transitions must reference enabled visible video clips")
                if item.duration > min(left.duration, right.duration):
                    raise CreativeRenderError("Transition duration exceeds an adjacent clip duration")
                outgoing[left.id] = item.duration / fps
                incoming[right.id] = item.duration / fps

            current = "canvas0"
            for index, (track, clip) in enumerate(video_clips):
                settings = clip.creative_settings or {}
                try:
                    opacity = float(settings.get("opacity", 1.0))
                    scale_x = float(settings.get("scale_x", 1.0))
                    scale_y = float(settings.get("scale_y", 1.0))
                    x = int(settings.get("x", 0))
                    y = int(settings.get("y", 0))
                except (TypeError, ValueError) as exc:
                    raise CreativeRenderError(f"Invalid creative settings for clip {clip.name}") from exc
                if not math.isfinite(opacity) or not 0 <= opacity <= 1:
                    raise CreativeRenderError(f"Clip {clip.name} opacity must be between 0 and 1")
                if not all(math.isfinite(value) and 0.05 <= value <= 8 for value in (scale_x, scale_y)):
                    raise CreativeRenderError(f"Clip {clip.name} scale must be between 0.05 and 8")
                if abs(x) > sequence.width * 8 or abs(y) > sequence.height * 8:
                    raise CreativeRenderError(f"Clip {clip.name} position is outside supported bounds")

                source_start = clip.source_in / fps
                clip_duration = clip.duration / fps
                start = clip.position / fps
                width = max(1, round(sequence.width * scale_x))
                height = max(1, round(sequence.height * scale_y))
                label = f"layer{index}"
                chain = (
                    f"[{input_index[clip.id]}:v:0]trim=start={source_start:.8f}:duration={clip_duration:.8f},"
                    f"setpts=PTS-STARTPTS,fps={fps:.8f},scale={width}:{height}:flags=lanczos,format=rgba"
                )
                effect_chain = build_effect_filter((effects_by_clip or {}).get(clip.id, []))
                if effect_chain:
                    chain += "," + effect_chain
                if color_correction is not None:
                    chain += "," + build_color_filter(color_correction)
                if lut_file is not None:
                    chain += ",lut3d=file=" + _escape_filter_path(lut_file)
                if opacity < 1:
                    chain += f",colorchannelmixer=aa={opacity:.6f}"
                if clip.id in incoming:
                    fade = incoming[clip.id]
                    chain += f",fade=t=in:st=0:d={fade:.8f}:alpha=1"
                if clip.id in outgoing:
                    fade = outgoing[clip.id]
                    chain += f",fade=t=out:st={max(0.0, clip_duration-fade):.8f}:d={fade:.8f}:alpha=1"
                chain += f",setpts=PTS+{start:.8f}/TB"
                graph.append(chain + f"[{label}]")
                output = f"composite{index + 1}"
                graph.append(
                    f"[{current}][{label}]overlay=x={x}:y={y}:eof_action=pass:shortest=0:format=auto[{output}]"
                )
                current = output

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
                graph.append(f"[{current}]" + ",".join(title_filters) + "[titled]")
                current = "titled"

            audio_labels = []
            for index, (track, clip) in enumerate(audio_clips):
                label = f"audio{index}"
                graph.append(
                    f"[{input_index[clip.id]}:a:0]atrim=start={clip.source_in/fps:.8f}:duration={clip.duration/fps:.8f},"
                    f"asetpts=PTS-STARTPTS,adelay=delays={round(clip.position/fps*1000)}:all=1[{label}]"
                )
                audio_labels.append(f"[{label}]")
            if audio_labels:
                graph.append("".join(audio_labels) + f"amix=inputs={len(audio_labels)}:duration=longest:normalize=1[aout]")

            args.extend(["-filter_complex", ";".join(graph), "-map", f"[{current}]"])
            if audio_labels:
                args.extend(["-map", "[aout]"])
            else:
                args.append("-an")
            args.extend([
                "-t", f"{duration:.8f}", "-c:v", video_codec, "-preset", preset,
                "-crf", str(crf), "-pix_fmt", "yuv420p", "-movflags", "+faststart", str(temporary)
            ])
            return _run_atomic(
                args, temporary, target, cancel,
                "FFmpeg multilayer render failed. Check source codecs, audio streams and clip settings."
            )
    except Exception:
        temporary.unlink(missing_ok=True)
        raise
