from pathlib import Path
import pytest
from creative.audio.runtime import AudioRuntimeError, render_voice_enhanced
from creative.audio.voice import VoiceEnhancementSettings

def test_voice_render_rejects_same_source_and_destination(tmp_path):
    source = tmp_path / "voice.wav"
    source.write_bytes(b"fixture")
    with pytest.raises(AudioRuntimeError, match="different"):
        render_voice_enhanced(source, source, VoiceEnhancementSettings(), executable="ffmpeg")

def test_voice_render_requires_ffmpeg(tmp_path):
    source = tmp_path / "voice.wav"
    source.write_bytes(b"fixture")
    with pytest.raises(AudioRuntimeError, match="not found"):
        render_voice_enhanced(source, tmp_path / "out.wav", VoiceEnhancementSettings(),
                              executable=str(tmp_path / "missing-ffmpeg"))

def test_voice_render_uses_argument_array_and_preserves_source(tmp_path, monkeypatch):
    import creative.audio.runtime as runtime
    source = tmp_path / "voice.wav"
    source.write_bytes(b"original")
    calls = []
    class Result:
        returncode = 0
        stderr = ""
        stdout = ""
    def fake_run(command, **kwargs):
        calls.append(command)
        Path(command[-1]).write_bytes(b"processed")
        return Result()
    monkeypatch.setattr(runtime.subprocess, "run", fake_run)
    output = render_voice_enhanced(source, tmp_path / "enhanced.wav",
                                   VoiceEnhancementSettings(), executable="ffmpeg")
    assert output.read_bytes() == b"processed"
    assert source.read_bytes() == b"original"
    assert isinstance(calls[0], list)
    assert "-af" in calls[0]
