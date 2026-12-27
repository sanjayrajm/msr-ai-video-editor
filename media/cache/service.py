"""Project-scoped derived-file cache with safe eviction."""
from __future__ import annotations
from pathlib import Path
import shutil

class MediaCache:
    def __init__(self, root: Path, max_bytes: int=5*1024**3): self.root=root/"media_cache"; self.max_bytes=max_bytes; self.root.mkdir(parents=True,exist_ok=True)
    def asset_dir(self, project_id: str, asset_id: str) -> Path:
        path=self.root/project_id/asset_id; path.mkdir(parents=True,exist_ok=True); return path
    def evict(self) -> int:
        files=sorted((p for p in self.root.rglob("*") if p.is_file()),key=lambda p:p.stat().st_atime)
        total=sum(p.stat().st_size for p in files); removed=0
        for path in files:
            if total<=self.max_bytes: break
            size=path.stat().st_size
            try: path.unlink(); total-=size; removed+=size
            except OSError: continue
        return removed
    def clear_asset(self, project_id: str, asset_id: str) -> None:
        path=self.root/project_id/asset_id
        if path.exists(): shutil.rmtree(path)
