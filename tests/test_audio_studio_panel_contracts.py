from creative.audio.project import AudioProject,AudioTrack,load_audio_project,save_audio_project
from creative.audio.mixer import MixSettings,build_mix_filter_graph
from creative.audio.timeline import append_sfx_placements_to_sequence
from timeline.model.entities import Sequence,Track
from creative.audio.sfx import SFXPlacement
from creative.audio.timeline import decode_sfx_drag,encode_sfx_drag,placement_from_drop
from creative.audio.isolation import LocalDemucsIsolation
from creative.audio.voice import CapabilityState
import pytest

def test_drag_payload_round_trip_and_validation():
    assert decode_sfx_drag(encode_sfx_drag("asset-42"))=="asset-42"
    with pytest.raises(ValueError): decode_sfx_drag(b'{"version":99,"asset_id":"asset-42"}')

def test_drop_coordinates_map_to_sequence_frames():
    item=placement_from_drop("impact",x_position=96,pixels_per_second=48,frame_rate_num=30000,frame_rate_den=1001)
    assert item.start_frame==60

def test_save_restore_keeps_placements_tracks_and_master_gain(tmp_path):
    project=AudioProject("p-1","Test",25,1,[SFXPlacement("whoosh",80,25,gain_db=-3)],
        [AudioTrack("voice","Voice",str(tmp_path/"voice.wav"),12,-2,False,True)],-1.5)
    assert load_audio_project(save_audio_project(project,tmp_path/"project.msraudio"))==project

def test_demucs_requires_preinstalled_local_model(tmp_path,monkeypatch):
    monkeypatch.setattr("creative.audio.isolation.shutil.which",lambda _name:"/usr/bin/demucs")
    assert LocalDemucsIsolation(tmp_path/"missing").capability.state is CapabilityState.MODEL_NOT_INSTALLED

def test_audio_project_rejects_wrong_extension(tmp_path):
    with pytest.raises(ValueError,match="extension"):
        save_audio_project(AudioProject("p","Test",30),tmp_path/"project.txt")


def test_audio_track_duration_is_validated():
    with pytest.raises(ValueError, match="duration"):
        AudioTrack("sfx", "SFX", "sound.wav", duration_frames=0)


def test_mixer_trims_sfx_to_placement_duration_and_delays_by_frames(tmp_path):
    source = tmp_path / "impact.wav"
    source.write_bytes(b"placeholder")
    track = AudioTrack("sfx-1", "Impact", str(source), start_frame=50,
                       gain_db=-3.0, duration_frames=25)
    args, graph = build_mix_filter_graph(
        [track], MixSettings(), frame_rate_num=25, frame_rate_den=1
    )
    assert args == ["-i", str(source.resolve())]
    assert "atrim=duration=1.000000000" in graph
    assert "adelay=2000:all=1" in graph
    assert "volume=-3.000dB" in graph


def test_project_persists_mastering_settings(tmp_path):
    project = AudioProject("p-2", "Mastered", 30, 1, master_gain_db=-2.0,
                           target_loudness_lufs=-14.0, true_peak_db=-1.0)
    restored = load_audio_project(save_audio_project(project, tmp_path / "mix.msraudio"))
    assert restored.target_loudness_lufs == -14.0
    assert restored.true_peak_db == -1.0
    assert restored.master_gain_db == -2.0


def test_mixer_applies_sfx_fades_in_frame_time(tmp_path):
    source = tmp_path / "whoosh.wav"
    source.write_bytes(b"placeholder")
    track = AudioTrack("sfx-fade", "Whoosh", str(source), start_frame=0,
                       duration_frames=100, fade_in_frames=10, fade_out_frames=20)
    _, graph = build_mix_filter_graph(
        [track], MixSettings(), frame_rate_num=25, frame_rate_den=1
    )
    assert "afade=t=in:st=0:d=0.400000000" in graph
    assert "afade=t=out:st=3.200000000:d=0.800000000" in graph


def test_audio_studio_placements_become_idempotent_native_timeline_clips():
    sequence = Sequence.create("SFX integration", 25, 1)
    sequence.tracks.append(Track.create("A1", "audio"))
    placement = SFXPlacement("whoosh", 50, 100, gain_db=-4.0,
                             fade_in_frames=10, fade_out_frames=20)
    paths = {"whoosh": "/tmp/whoosh.wav"}
    first = append_sfx_placements_to_sequence(sequence, [placement], paths)
    second = append_sfx_placements_to_sequence(sequence, [placement], paths)
    assert len(first) == 1
    assert second == []
    clip = next(c for t in sequence.tracks for c in t.clips)
    assert (clip.position, clip.duration) == (50, 100)
    assert clip.creative_settings["gain_db"] == -4.0
    assert clip.creative_settings["fade_in_frames"] == 10
