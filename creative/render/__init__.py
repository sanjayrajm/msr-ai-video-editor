"""FFmpeg-backed creative rendering helpers."""
from .audio_crossfade import render_audio_crossfade
from .ffmpeg import (
    CreativeRenderError,
    render_audio,
    render_with_color_grade,
    render_with_subtitles,
    render_with_titles,
)
from .effects_transitions import build_effect_filter, render_transition, render_with_effects
from .timeline import render_timeline, render_timeline_recursive
from .multilayer import render_multilayer_timeline

__all__ = [
    "CreativeRenderError",
    "build_effect_filter",
    "render_audio",
    "render_audio_crossfade",
    "render_transition",
    "render_with_color_grade",
    "render_with_effects",
    "render_with_subtitles",
    "render_with_titles",
    "render_timeline",
    "render_timeline_recursive",
    "render_multilayer_timeline",
]
