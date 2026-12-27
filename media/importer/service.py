"""Validate, fingerprint and import supported media without copying originals."""
from __future__ import annotations
import hashlib, os, uuid
from datetime import datetime, timezone
from pathlib import Path
from media.models import MediaAsset
from media.probe.service import MediaProbe
from media.repository import MediaRepository

VIDEO={".mp4",".mov",".mkv",".avi",".webm",".m4v",".mpg",".mpeg"}
AUDIO={".mp3",".wav",".aac",".m4a",".flac",".ogg",".opus"}
IMAGE={".png",".jpg",".jpeg",".webp",".bmp",".tif",".tiff"}
SUBTITLE={".srt",".vtt",".ass",".ssa"}

def fingerprint(path: Path) -> str:
    stat=path.stat(); h=hashlib.sha256(); h.update(f"{stat.st_size}:{stat.st_mtime_ns}".encode())
    with path.open("rb") as stream:
        h.update(stream.read(1024*1024))
        if stat.st_size>1024*1024: stream.seek(max(0,stat.st_size-1024*1024)); h.update(stream.read(1024*1024))
    return h.hexdigest()

class MediaImporter:
    def __init__(self, repository: MediaRepository, probe: MediaProbe): self.repository,self.probe=repository,probe
    def import_files(self, paths: list[str | Path], project_id: str) -> list[MediaAsset]:
        imported=[]
        for value in paths:
            path=Path(value).expanduser().resolve()
            if not path.is_file(): raise FileNotFoundError(f"Not a readable file: {path}")
            if not os.access(path,os.R_OK): raise PermissionError(f"File is not readable: {path}")
            if path.stat().st_size<=0: raise ValueError(f"Empty media file: {path}")
            ext=path.suffix.lower()
            if ext in VIDEO|AUDIO:
                metadata=self.probe.inspect(path)
                kind="video" if metadata.has_video else "audio" if metadata.has_audio else None
                if not kind: raise ValueError(f"No audio/video stream found: {path.name}")
            elif ext in IMAGE: kind="image"; metadata=self.probe.inspect(path) if self.probe.executable else self._image_metadata(path)
            elif ext in SUBTITLE: kind="subtitle"; metadata=self._subtitle_metadata(path)
            else: raise ValueError(f"Unsupported media type: {path.suffix or '(no extension)'}")
            asset=MediaAsset(str(uuid.uuid4()),project_id,str(path),fingerprint(path),kind,metadata,last_verified_at=datetime.now(timezone.utc).isoformat())
            self.repository.add(asset); imported.append(asset)
        return imported
    @staticmethod
    def _image_metadata(path):
        from media.models import MediaMetadata
        return MediaMetadata(format_name=path.suffix.lstrip('.'),size_bytes=path.stat().st_size)
    @staticmethod
    def _subtitle_metadata(path):
        from media.models import MediaMetadata
        return MediaMetadata(format_name=path.suffix.lstrip('.'),size_bytes=path.stat().st_size)
    def relink(self, asset: MediaAsset, new_path: str | Path) -> MediaAsset:
        path=Path(new_path).expanduser().resolve()
        if not path.is_file(): raise FileNotFoundError(path)
        if asset.media_type in {"video","audio"}: metadata=self.probe.inspect(path)
        elif asset.media_type=="image": metadata=self._image_metadata(path)
        else: metadata=self._subtitle_metadata(path)
        if asset.media_type=="video" and not metadata.has_video: raise ValueError("Relinked file has no video stream")
        asset.original_path=str(path); asset.fingerprint=fingerprint(path); asset.metadata=metadata; asset.import_status="ready"
        self.repository.add(asset); return asset
