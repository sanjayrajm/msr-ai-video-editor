"""Environment diagnostics with optional hardware probes."""
import os, platform, shutil, subprocess, sys
from core.config.settings import AppSettings

class DiagnosticsService:
    def __init__(self,settings:AppSettings): self.settings=settings
    @staticmethod
    def _version(executable):
        if not executable: return "Not found"
        try:
            p=subprocess.run([executable,"-version"],capture_output=True,text=True,timeout=5,check=False)
            lines=(p.stdout or p.stderr).splitlines()
            return lines[0] if lines else "Available (version unavailable)"
        except (OSError,subprocess.TimeoutExpired): return "Unavailable"
    def inspect_environment(self):
        ffmpeg=self.settings.ffmpeg_path or shutil.which("ffmpeg")
        ffprobe=self.settings.ffprobe_path or shutil.which("ffprobe")
        try:
            import psutil
            memory=f"{psutil.virtual_memory().total//(1024**3)} GB"
        except ImportError: memory="Unavailable (optional psutil package not installed)"
        try:
            import torch
            if torch.cuda.is_available(): gpu=torch.cuda.get_device_name(0)
            elif hasattr(torch.backends,"mps") and torch.backends.mps.is_available(): gpu="Apple Metal"
            else: gpu="No supported PyTorch accelerator detected"
        except ImportError: gpu="Not checked (PyTorch is optional)"
        return {"Operating system":f"{platform.system()} {platform.release()}","Python":sys.version.split()[0],
                "CPU":platform.processor() or platform.machine(),"Logical CPU cores":str(os.cpu_count() or "Unknown"),
                "Memory":memory,"GPU":gpu,"FFmpeg":self._version(ffmpeg),"FFprobe":self._version(ffprobe)}
