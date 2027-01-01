"""FFmpeg rendering for allow-listed effects and two-clip video transitions."""
from __future__ import annotations

import math
from pathlib import Path
from typing import Callable

from creative.effects.models import EffectInstance
from creative.render.ffmpeg import (
    CreativeRenderError, _prepare_output, _run_atomic,
)
from creative.transitions.models import Transition, TransitionType


def build_effect_filter(effects: list[EffectInstance]) -> str:
    """Compile supported EffectInstances into a safe FFmpeg video-filter chain.

    Only named, validated parameters are accepted; callers cannot inject arbitrary
    FFmpeg filter expressions through serialized project data.
    """
    filters: list[str] = []
    schemas = {
        "grayscale": {},
        "blur": {"sigma": (0.1, 20.0)},
        "sharpen": {"amount": (0.0, 5.0)},
        "vignette": {"angle": (0.0, 3.14159265)},
        "brightness_contrast": {"brightness": (-1.0, 1.0), "contrast": (0.0, 3.0)},
        "saturation": {"value": (0.0, 3.0)},
    }
    for effect in effects:
        if not isinstance(effect, EffectInstance):
            raise CreativeRenderError("Effects must be EffectInstance values")
        if not effect.enabled:
            continue
        schema = schemas.get(effect.effect_type)
        if schema is None:
            raise CreativeRenderError(f"Unsupported effect type: {effect.effect_type}")
        values: dict[str, float] = {}
        unknown = set(effect.parameters) - set(schema)
        if unknown:
            raise CreativeRenderError(f"Unknown parameters for {effect.effect_type}: {', '.join(sorted(unknown))}")
        for name, parameter in effect.parameters.items():
            value = parameter.value
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise CreativeRenderError(f"Effect parameter {name} must be a finite number")
            low, high = schema[name]
            if not low <= value <= high:
                raise CreativeRenderError(f"Effect parameter {name} must be between {low} and {high}")
            values[name] = float(value)
        if effect.effect_type == "grayscale":
            filters.append("hue=s=0")
        elif effect.effect_type == "blur":
            filters.append(f"gblur=sigma={values.get('sigma', 2.0):.6g}")
        elif effect.effect_type == "sharpen":
            filters.append(f"unsharp=5:5:{values.get('amount', 1.0):.6g}:5:5:0")
        elif effect.effect_type == "vignette":
            filters.append(f"vignette=angle={values.get('angle', 0.5):.6g}")
        elif effect.effect_type == "brightness_contrast":
            filters.append(
                f"eq=brightness={values.get('brightness', 0.0):.6g}:"
                f"contrast={values.get('contrast', 1.0):.6g}"
            )
        elif effect.effect_type == "saturation":
            filters.append(f"eq=saturation={values.get('value', 1.0):.6g}")
    return ",".join(filters)


def render_with_effects(
    source: str | Path,
    destination: str | Path,
    effects: list[EffectInstance],
    cancel: Callable[[], bool] | None = None,
    ffmpeg: str | None = None,
    video_codec: str = "libx264",
    crf: int = 18,
    preset: str = "medium",
) -> Path:
    """Render an ordered, non-destructive effect stack to a separate video file."""
    if video_codec not in {"libx264", "libx265"}:
        raise CreativeRenderError("Unsupported video codec")
    if not 0 <= crf <= 51:
        raise CreativeRenderError("CRF must be between 0 and 51")
    if preset not in {"ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"}:
        raise CreativeRenderError("Unsupported encoding preset")
    filter_chain = build_effect_filter(effects)
    if not filter_chain:
        raise CreativeRenderError("At least one enabled effect is required")
    source_path, target, executable, temporary = _prepare_output(source, destination, ffmpeg)
    args = [
        executable, "-hide_banner", "-nostdin", "-y", "-i", str(source_path),
        "-map", "0:v:0", "-map", "0:a?", "-vf", filter_chain,
        "-c:v", video_codec, "-preset", preset, "-crf", str(crf),
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(temporary),
    ]
    return _run_atomic(args, temporary, target, cancel,
                       "FFmpeg effect render failed; verify the required video filters are available.")


def render_transition(
    first_source: str | Path,
    second_source: str | Path,
    destination: str | Path,
    transition: Transition,
    first_duration_seconds: float,
    fps: float = 30.0,
    cancel: Callable[[], bool] | None = None,
    ffmpeg: str | None = None,
    video_codec: str = "libx264",
    crf: int = 18,
    preset: str = "medium",
    audio_mode: str = "first",
) -> Path:
    """Render a two-clip cut, dissolve or directional wipe.

    audio_mode='first' preserves legacy behavior. 'concat' joins both audio
    streams, while 'crossfade' blends them over the video transition duration.
    The latter two modes require both inputs to contain an audio stream.
    """
    if not isinstance(transition, Transition):
        raise CreativeRenderError("Transition must be a Transition instance")
    if not math.isfinite(fps) or not 0 < fps <= 240:
        raise CreativeRenderError("FPS must be greater than 0 and at most 240")
    if not math.isfinite(first_duration_seconds) or first_duration_seconds <= 0:
        raise CreativeRenderError("First clip duration must be greater than 0")
    if video_codec not in {"libx264", "libx265"}:
        raise CreativeRenderError("Unsupported video codec")
    if not 0 <= crf <= 51:
        raise CreativeRenderError("CRF must be between 0 and 51")
    if preset not in {"ultrafast", "superfast", "veryfast", "faster", "fast", "medium", "slow", "slower", "veryslow"}:
        raise CreativeRenderError("Unsupported encoding preset")
    if audio_mode not in {"first", "concat", "crossfade"}:
        raise CreativeRenderError("Audio mode must be 'first', 'concat' or 'crossfade'")
    if audio_mode == "crossfade" and transition.transition_type is TransitionType.CUT:
        raise CreativeRenderError("Audio crossfade requires a non-cut transition")

    first = Path(first_source).expanduser().resolve()
    second = Path(second_source).expanduser().resolve()
    target = Path(destination).expanduser().resolve()
    if not first.is_file() or not second.is_file():
        raise CreativeRenderError("Both transition source clips must exist")
    if target in {first, second}:
        raise CreativeRenderError("Output must be different from both source clips")
    if first == second:
        raise CreativeRenderError("Transition sources must be different files")
    if transition.transition_type is TransitionType.CUT:
        graph = "[0:v:0][1:v:0]concat=n=2:v=1:a=0[v]"
    else:
        duration = transition.duration_frames / fps
        offset = first_duration_seconds - duration
        if offset < 0:
            raise CreativeRenderError("First clip must be at least as long as the transition")
        names = {
            TransitionType.DISSOLVE: "fade",
            TransitionType.WIPE_LEFT: "wipeleft",
            TransitionType.WIPE_RIGHT: "wiperight",
        }
        name = names.get(transition.transition_type)
        if name is None:
            raise CreativeRenderError("Unsupported transition type")
        graph = f"[0:v:0][1:v:0]xfade=transition={name}:duration={duration:.8f}:offset={offset:.8f}[v]"

    executable = ffmpeg
    if not executable:
        import shutil
        executable = shutil.which("ffmpeg")
    if not executable:
        raise CreativeRenderError("FFmpeg was not found on PATH")
    target.parent.mkdir(parents=True, exist_ok=True)
    import os
    import tempfile
    fd, temp_name = tempfile.mkstemp(prefix=f".{target.stem}-", suffix=target.suffix, dir=target.parent)
    os.close(fd)
    temporary = Path(temp_name)
    if audio_mode == "concat":
        graph += ";[0:a:0][1:a:0]concat=n=2:v=0:a=1[a]"
    elif audio_mode == "crossfade":
        audio_duration = transition.duration_frames / fps
        graph += f";[0:a:0][1:a:0]acrossfade=d={audio_duration:.8f}:c1=tri:c2=tri[a]"
    args = [
        str(executable), "-hide_banner", "-nostdin", "-y",
        "-i", str(first), "-i", str(second), "-filter_complex", graph,
        "-map", "[v]",
        *( ["-map", "[a]"] if audio_mode != "first" else ["-map", "0:a?"] ),
        "-c:v", video_codec, "-preset", preset, "-crf", str(crf),
        "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", str(temporary),
    ]
    return _run_atomic(args, temporary, target, cancel,
                       "FFmpeg transition render failed; verify both clips have compatible video formats.")
