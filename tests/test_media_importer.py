from pathlib import Path
import pytest
from media.importer.service import MediaImporter
from media.models import MediaMetadata

class Repo:
    def __init__(self): self.items=[]
    def add(self,item): self.items.append(item)
class Probe:
    executable="ffprobe"
    def inspect(self,path): return MediaMetadata(format_name="mov",duration=3,has_video=True,video_codec="h264",width=640,height=360)

def test_import_video_uses_probe_and_fingerprint(tmp_path):
    path=tmp_path/"sample.mp4"; path.write_bytes(b"video bytes")
    repo=Repo(); assets=MediaImporter(repo,Probe()).import_files([path],"project-1")
    assert len(assets)==1 and assets[0].media_type=="video" and assets[0].metadata.width==640
    assert assets[0].fingerprint and repo.items[0].id==assets[0].id

def test_import_rejects_unsupported_and_empty_files(tmp_path):
    repo=Repo(); importer=MediaImporter(repo,Probe())
    unsupported=tmp_path/"notes.txt"; unsupported.write_text("x")
    with pytest.raises(ValueError): importer.import_files([unsupported],"p")
    empty=tmp_path/"empty.mp4"; empty.touch()
    with pytest.raises(ValueError): importer.import_files([empty],"p")
