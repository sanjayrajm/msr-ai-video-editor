"""Safe FFprobe wrapper; all process arguments are passed as an array."""
from __future__ import annotations
import json, shutil, subprocess
from pathlib import Path
from fractions import Fraction
from media.models import MediaMetadata

class MediaProbeError(RuntimeError): pass

class MediaProbe:
    def __init__(self, executable: str | None = None, timeout: int = 45):
        self.executable=executable or shutil.which("ffprobe")
        self.timeout=timeout
    def inspect(self, path: str | Path) -> MediaMetadata:
        source=Path(path).expanduser()
        if not source.is_file(): raise FileNotFoundError(f"Media file not found: {source}")
        if not self.executable: raise MediaProbeError("FFprobe was not found. Install FFmpeg and add ffprobe to PATH.")
        try:
            result=subprocess.run([self.executable,"-v","error","-show_format","-show_streams","-of","json",str(source)],capture_output=True,text=True,timeout=self.timeout,check=False)
        except subprocess.TimeoutExpired as exc: raise MediaProbeError(f"FFprobe timed out for {source.name}") from exc
        if result.returncode: raise MediaProbeError(result.stderr.strip() or f"FFprobe failed for {source.name}")
        try: raw=json.loads(result.stdout)
        except json.JSONDecodeError as exc: raise MediaProbeError("FFprobe returned invalid JSON") from exc
        fmt=raw.get("format",{}); streams=raw.get("streams",[])
        video=next((s for s in streams if s.get("codec_type")=="video"),{})
        audio=next((s for s in streams if s.get("codec_type")=="audio"),{})
        rate=video.get("avg_frame_rate") or video.get("r_frame_rate")
        try: fps=Fraction(rate) if rate and rate!="0/0" else None
        except (ValueError,ZeroDivisionError): fps=None
        return MediaMetadata(format_name=str(fmt.get("format_name","")),duration=float(fmt.get("duration",0) or 0),size_bytes=int(fmt.get("size",source.stat().st_size) or source.stat().st_size),bit_rate=int(fmt["bit_rate"]) if fmt.get("bit_rate") else None,video_codec=video.get("codec_name"),audio_codec=audio.get("codec_name"),width=video.get("width"),height=video.get("height"),frame_rate_num=fps.numerator if fps else None,frame_rate_den=fps.denominator if fps else None,pixel_format=video.get("pix_fmt"),sample_rate=int(audio["sample_rate"]) if audio.get("sample_rate") else None,channels=audio.get("channels"),channel_layout=audio.get("channel_layout"),has_video=bool(video),has_audio=bool(audio))
