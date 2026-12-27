"""Thumbnail, contact-sheet, waveform and proxy generation via FFmpeg."""
from __future__ import annotations
import shutil, subprocess
from pathlib import Path
from media.cache.service import MediaCache

class MediaJobError(RuntimeError): pass

class DerivedMediaService:
    def __init__(self, cache: MediaCache): self.cache=cache
    @staticmethod
    def _run(args: list[str], cancel=None) -> None:
        process=subprocess.Popen(args,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,text=True)
        while process.poll() is None:
            if cancel and cancel():
                process.terminate()
                try: process.wait(timeout=5)
                except subprocess.TimeoutExpired: process.kill(); process.wait()
                if args and Path(args[-1]).exists(): Path(args[-1]).unlink(missing_ok=True)
                raise MediaJobError("Media job cancelled")
            import time; time.sleep(.1)
        if process.returncode:
            if args and Path(args[-1]).exists(): Path(args[-1]).unlink(missing_ok=True)
            raise MediaJobError("FFmpeg failed; check the source media and FFmpeg installation.")
    def thumbnail(self, project_id: str, asset_id: str, source: Path, at_seconds: float=1.0, cancel=None) -> Path:
        ffmpeg=shutil.which("ffmpeg")
        if not ffmpeg: raise MediaJobError("FFmpeg was not found on PATH")
        target=self.cache.asset_dir(project_id,asset_id)/"thumbnail.jpg"; temp=target.with_suffix(".tmp.jpg")
        self._run([ffmpeg,"-y","-ss",str(max(0,at_seconds)),"-i",str(source),"-frames:v","1","-vf","scale=640:-2","-q:v","3",str(temp)],cancel)
        temp.replace(target); return target
    def contact_sheet(self, project_id: str, asset_id: str, source: Path, count: int=8, cancel=None) -> Path:
        ffmpeg=shutil.which("ffmpeg")
        if not ffmpeg: raise MediaJobError("FFmpeg was not found on PATH")
        count=max(2,min(30,count)); target=self.cache.asset_dir(project_id,asset_id)/"contact-sheet.jpg"; temp=target.with_suffix(".tmp.jpg")
        self._run([ffmpeg,"-y","-i",str(source),"-vf",f"fps=1/10,scale=240:-1,tile={count}x1","-frames:v","1",str(temp)],cancel); temp.replace(target); return target
    def waveform(self, project_id: str, asset_id: str, source: Path, cancel=None) -> Path:
        ffmpeg=shutil.which("ffmpeg")
        if not ffmpeg: raise MediaJobError("FFmpeg was not found on PATH")
        target=self.cache.asset_dir(project_id,asset_id)/"waveform.png"; temp=target.with_suffix(".tmp.png")
        self._run([ffmpeg,"-y","-i",str(source),"-filter_complex","showwavespic=s=1200x240:colors=white","-frames:v","1",str(temp)],cancel); temp.replace(target); return target
    def proxy(self, project_id: str, asset_id: str, source: Path, cancel=None) -> Path:
        ffmpeg=shutil.which("ffmpeg")
        if not ffmpeg: raise MediaJobError("FFmpeg was not found on PATH")
        target=self.cache.asset_dir(project_id,asset_id)/"proxy.mp4"; temp=target.with_suffix(".tmp.mp4")
        self._run([ffmpeg,"-y","-i",str(source),"-map","0:v:0?","-map","0:a:0?","-vf","scale='min(1280,iw)':-2","-c:v","libx264","-preset","ultrafast","-crf","28","-c:a","aac","-b:a","128k","-movflags","+faststart",str(temp)],cancel); temp.replace(target); return target
