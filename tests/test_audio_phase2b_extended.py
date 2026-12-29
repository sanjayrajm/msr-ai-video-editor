from pathlib import Path
import json
import pytest
from creative.audio.project import AudioProject, AudioTrack, load_audio_project, save_audio_project
from creative.audio.mixer import MixSettings, build_mix_filter_graph
from creative.audio.timeline import encode_sfx_drag, decode_sfx_drag, placement_from_drop
from creative.audio.sfx import SFXPlacement

def test_audio_project_round_trip(tmp_path):
    project = AudioProject("p1", "Demo", 30, 1, [SFXPlacement("whoosh", 45, 30)],
                           [AudioTrack("voice", "Voice", "voice.wav", gain_db=-2)])
    loaded = load_audio_project(save_audio_project(project, tmp_path / "demo.msraudio"))
    assert loaded == project

def test_audio_project_rejects_unknown_version(tmp_path):
    path = tmp_path / "bad.json"
    path.write_text(json.dumps({"schema": "msr-audio-project", "version": 99, "project": {}}))
    with pytest.raises(ValueError, match="Unsupported"):
        load_audio_project(path)

def test_sfx_drag_payload_and_frame_mapping():
    assert decode_sfx_drag(encode_sfx_drag("impact-1")) == "impact-1"
    placement = placement_from_drop("impact-1", x_position=150, pixels_per_second=100,
                                    frame_rate_num=30, frame_rate_den=1)
    assert placement.start_frame == 45
    assert placement.duration_frames == 30

def test_mix_graph_uses_frame_rate_and_mute_solo(tmp_path):
    voice = tmp_path / "voice.wav"
    music = tmp_path / "music.wav"
    voice.write_bytes(b"v")
    music.write_bytes(b"m")
    tracks = [AudioTrack("v", "Voice", str(voice), start_frame=30),
              AudioTrack("m", "Music", str(music), muted=True)]
    args, graph = build_mix_filter_graph(tracks, MixSettings(), frame_rate_num=30)
    assert len(args) == 2
    assert "adelay=1000:all=1" in graph
    assert "amix=inputs=1" in graph

def test_mix_graph_rejects_all_muted(tmp_path):
    source = tmp_path / "a.wav"
    source.write_bytes(b"x")
    with pytest.raises(ValueError, match="No audible"):
        build_mix_filter_graph([AudioTrack("a", "A", str(source), muted=True)], MixSettings())
