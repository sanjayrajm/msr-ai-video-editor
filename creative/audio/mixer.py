"""Non-destructive multi-track audio mixing and mastering through FFmpeg."""
from __future__ import annotations

from dataclasses import dataclass
import math
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

from creative.audio.project import AudioTrack


class AudioMixError(RuntimeError):
    pass


@dataclass(frozen=True)
class MixSettings:
    sample_rate: int = 48000
    channels: int = 2
    target_loudness_lufs: float = -16.0
    true_peak_db: float = -1.5
    loudness_range: float = 11.0

    def __post_init__(self) -> None:
        if self.sample_rate not in {44100, 48000, 96000}:
            raise ValueError("Sample rate must be 44100, 48000 or 96000.")
        if self.channels not in {1, 2}:
            raise ValueError("Channel count must be mono or stereo.")
        values = (self.target_loudness_lufs, self.true_peak_db, self.loudness_range)
        if not all(math.isfinite(value) for value in values):
            raise ValueError("Mastering values must be finite.")
        if not -30 <= self.target_loudness_lufs <= -5:
            raise ValueError("Target loudness must be between -30 and -5 LUFS.")
        if not -9 <= self.true_peak_db <= 0 or not 1 <= self.loudness_range <= 20:
            raise ValueError("True peak or loudness range is outside supported bounds.")


def build_mix_filter_graph(tracks: list[AudioTrack], settings: MixSettings,
                           master_gain_db: float = 0.0) -> tuple[list[str], str]:
    """Build an FFmpeg filter graph and ordered input arguments."""
    if not tracks:
        raise ValueError("At least one audio track is required.")
    if not -60 <= master_gain_db <= 24:
        raise ValueError("Master gain must be between -60 and 24 dB.")
    active = [track for track in tracks if not track.muted]
    if any(track.solo for track in tracks):
        active = [track for track in active if track.solo]
    if not active:
        raise ValueError("No audible tracks remain after mute/solo filtering.")
    args: list[str] = []
    filters: list[str] = []
    labels: list[str] = []
    for index, track in enumerate(active):
        path = Path(track.source_path).expanduser().resolve(strict=True)
        if not path.is_file():
            raise AudioMixError(f"Audio track is not a regular file: {path}")
        args.extend(["-i", str(path)])
        label = f"a{index}"
        delay_ms = round(track.start_frame * 1000)
        filters.append(
            f"[{index}:a]aresample={settings.sample_rate},"
            f"aformat=sample_fmts=fltp:channel_layouts={'stereo' if settings.channels == 2 else 'mono'},"
            f"adelay={delay_ms}:all=1,volume={track.gain_db:.3f}dB[{label}]"
        )
        labels.append(f"[{label}]")
    mix_inputs = "".join(labels)
    filters.append(
        f"{mix_inputs}amix=inputs={len(labels)}:duration=longest:dropout_transition=2,"
        f"volume={master_gain_db:.3f}dB,"
        f"loudnorm=I={settings.target_loudness_lufs:.2f}:TP={settings.true_peak_db:.2f}:"
        f"LRA={settings.loudness_range:.2f}[out]"
    )
    return args, ";".join(filters)


def render_audio_mix(tracks: list[AudioTrack], destination: str | Path, *,
                     settings: MixSettings | None = None, master_gain_db: float = 0.0,
                     executable: str | None = None, timeout: float | None = None) -> Path:
    """Render a mastered mix to a new file and atomically finalize it."""
    dst = Path(destination).expanduser().resolve()
    if not dst.suffix:
        raise AudioMixError("Output filename must include an audio extension.")
    codecs = {".wav": "pcm_s24le", ".flac": "flac", ".mp3": "libmp3lame",
              ".m4a": "aac", ".aac": "aac", ".ogg": "libvorbis", ".opus": "libopus"}
    codec = codecs.get(dst.suffix.lower())
    if codec is None:
        raise AudioMixError(f"Unsupported mix output extension: {dst.suffix}")
    binary = executable or shutil.which("ffmpeg")
    if not binary:
        raise AudioMixError("FFmpeg was not found on PATH.")
    selected = settings or MixSettings()
    try:
        input_args, graph = build_mix_filter_graph(tracks, selected, master_gain_db)
    except (OSError, ValueError) as exc:
        raise AudioMixError(str(exc)) from exc
    dst.parent.mkdir(parents=True, exist_ok=True)
    fd, name = tempfile.mkstemp(prefix=f".{dst.stem}-", suffix=dst.suffix, dir=dst.parent)
    os.close(fd)
    temporary = Path(name)
    command = [str(binary), "-hide_banner", "-nostdin", "-y", *input_args,
               "-filter_complex", graph, "-map", "[out]", "-c:a", codec,
               "-ar", str(selected.sample_rate), "-ac", str(selected.channels), str(temporary)]
    try:
        result = subprocess.run(command, capture_output=True, text=True, timeout=timeout, check=False)
        if result.returncode != 0:
            detail = (result.stderr or result.stdout or "Unknown FFmpeg error")[-4000:]
            raise AudioMixError(f"Audio mix failed: {detail}")
        if not temporary.is_file() or temporary.stat().st_size == 0:
            raise AudioMixError("FFmpeg produced no usable mix output.")
        temporary.replace(dst)
        return dst
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise AudioMixError(str(exc)) from exc
    finally:
        temporary.unlink(missing_ok=True)
