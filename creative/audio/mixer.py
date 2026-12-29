"""Non-destructive multi-track audio mixing and mastering through FFmpeg."""
from __future__ import annotations
from dataclasses import dataclass
import math, os
from pathlib import Path
import shutil, subprocess, tempfile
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
    def __post_init__(self):
        if self.sample_rate not in {44100, 48000, 96000}: raise ValueError("Unsupported sample rate.")
        if self.channels not in {1, 2}: raise ValueError("Channel count must be mono or stereo.")
        values=(self.target_loudness_lufs,self.true_peak_db,self.loudness_range)
        if not all(math.isfinite(v) for v in values): raise ValueError("Mastering values must be finite.")
        if not -30<=self.target_loudness_lufs<=-5: raise ValueError("Target loudness must be between -30 and -5 LUFS.")
        if not -9<=self.true_peak_db<=0 or not 1<=self.loudness_range<=20: raise ValueError("Mastering values are outside supported bounds.")

def build_mix_filter_graph(tracks: list[AudioTrack], settings: MixSettings,
                           master_gain_db: float=0.0, *, frame_rate_num: int=30,
                           frame_rate_den: int=1) -> tuple[list[str],str]:
    """Build an FFmpeg filter graph; track offsets are converted from sequence frames."""
    if not tracks: raise ValueError("At least one audio track is required.")
    if frame_rate_num<=0 or frame_rate_den<=0: raise ValueError("Frame rate must be positive.")
    if not -60<=master_gain_db<=24: raise ValueError("Master gain must be between -60 and 24 dB.")
    active=[t for t in tracks if not t.muted]
    if any(t.solo for t in tracks): active=[t for t in active if t.solo]
    if not active: raise ValueError("No audible tracks remain after mute/solo filtering.")
    args=[]; filters=[]; labels=[]
    for index,track in enumerate(active):
        path=Path(track.source_path).expanduser().resolve(strict=True)
        if not path.is_file(): raise AudioMixError(f"Audio track is not a regular file: {path}")
        args.extend(["-i",str(path)])
        label=f"a{index}"
        delay_ms=round(track.start_frame*1000*frame_rate_den/frame_rate_num)
        duration_seconds = (track.duration_frames * frame_rate_den / frame_rate_num
                             if track.duration_frames is not None else None)
        clip_filters = []
        if duration_seconds is not None:
            clip_filters.extend([f"atrim=duration={duration_seconds:.9f}", "asetpts=PTS-STARTPTS"])
        if track.fade_in_frames:
            fade_in = track.fade_in_frames * frame_rate_den / frame_rate_num
            clip_filters.append(f"afade=t=in:st=0:d={fade_in:.9f}")
        if track.fade_out_frames:
            fade_out = track.fade_out_frames * frame_rate_den / frame_rate_num
            fade_start = max(0.0, (duration_seconds or 0.0) - fade_out)
            clip_filters.append(f"afade=t=out:st={fade_start:.9f}:d={fade_out:.9f}")
        clip_filter = (",".join(clip_filters) + ",") if clip_filters else ""
        filters.append(
            f"[{index}:a]aresample={settings.sample_rate},"
            f"aformat=sample_fmts=fltp:channel_layouts={'stereo' if settings.channels==2 else 'mono'},"
            f"{clip_filter}adelay={delay_ms}:all=1,volume={track.gain_db:.3f}dB[{label}]"
        )
        labels.append(f"[{label}]")
    filters.append(
        f"{''.join(labels)}amix=inputs={len(labels)}:duration=longest:dropout_transition=2,"
        f"volume={master_gain_db:.3f}dB,"
        f"loudnorm=I={settings.target_loudness_lufs:.2f}:TP={settings.true_peak_db:.2f}:"
        f"LRA={settings.loudness_range:.2f}[out]"
    )
    return args,";".join(filters)

def render_audio_mix(tracks: list[AudioTrack], destination: str|Path, *,
                     settings: MixSettings|None=None, master_gain_db: float=0.0,
                     frame_rate_num: int=30, frame_rate_den: int=1,
                     executable: str|None=None, timeout: float|None=None) -> Path:
    """Render a mastered mix to a new file and atomically finalize it."""
    dst=Path(destination).expanduser().resolve()
    if not dst.suffix: raise AudioMixError("Output filename must include an audio extension.")
    codecs={".wav":"pcm_s24le",".flac":"flac",".mp3":"libmp3lame",".m4a":"aac",
            ".aac":"aac",".ogg":"libvorbis",".opus":"libopus"}
    codec=codecs.get(dst.suffix.lower())
    if codec is None: raise AudioMixError(f"Unsupported mix output extension: {dst.suffix}")
    binary=executable or shutil.which("ffmpeg")
    if not binary: raise AudioMixError("FFmpeg was not found on PATH.")
    selected=settings or MixSettings()
    try:
        input_args,graph=build_mix_filter_graph(tracks,selected,master_gain_db,
            frame_rate_num=frame_rate_num,frame_rate_den=frame_rate_den)
    except (OSError,ValueError) as exc: raise AudioMixError(str(exc)) from exc
    dst.parent.mkdir(parents=True,exist_ok=True)
    fd,name=tempfile.mkstemp(prefix=f".{dst.stem}-",suffix=dst.suffix,dir=dst.parent); os.close(fd)
    temporary=Path(name)
    command=[str(binary),"-hide_banner","-nostdin","-y",*input_args,"-filter_complex",graph,
             "-map","[out]","-c:a",codec,"-ar",str(selected.sample_rate),"-ac",str(selected.channels),str(temporary)]
    try:
        result=subprocess.run(command,capture_output=True,text=True,timeout=timeout,check=False)
        if result.returncode!=0:
            detail=(result.stderr or result.stdout or "Unknown FFmpeg error")[-4000:]
            raise AudioMixError(f"Audio mix failed: {detail}")
        if not temporary.is_file() or temporary.stat().st_size==0: raise AudioMixError("FFmpeg produced no usable mix output.")
        temporary.replace(dst); return dst
    except (OSError,subprocess.TimeoutExpired) as exc: raise AudioMixError(str(exc)) from exc
    finally: temporary.unlink(missing_ok=True)
