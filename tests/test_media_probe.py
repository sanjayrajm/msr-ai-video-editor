from pathlib import Path
import json
import pytest
from media.probe.service import MediaProbe, MediaProbeError

def test_probe_parses_stream_metadata(tmp_path, monkeypatch):
    source = tmp_path / "clip.mp4"
    source.write_bytes(b"x")
    class Result:
        returncode = 0
        stdout = json.dumps({"format":{"duration":"2.5","size":"1","format_name":"mov,mp4"},"streams":[{"codec_type":"video","codec_name":"h264","width":1280,"height":720,"avg_frame_rate":"30000/1001","pix_fmt":"yuv420p"},{"codec_type":"audio","codec_name":"aac","sample_rate":"48000","channels":2,"channel_layout":"stereo"}]})
        stderr = ""
    monkeypatch.setattr("media.probe.service.subprocess.run", lambda *a, **k: Result())
    meta = MediaProbe("ffprobe").inspect(source)
    assert meta.duration == 2.5 and meta.width == 1280 and meta.frame_rate_den == 1001 and meta.channels == 2

def test_probe_rejects_missing_file(tmp_path):
    with pytest.raises(FileNotFoundError):
        MediaProbe("ffprobe").inspect(tmp_path / "missing.mp4")

def test_probe_reports_missing_ffprobe(tmp_path, monkeypatch):
    source = tmp_path / "x.mp4"
    source.write_bytes(b"x")
    monkeypatch.setattr("media.probe.service.shutil.which", lambda _: None)
    with pytest.raises(MediaProbeError):
        MediaProbe(None).inspect(source)
