from creative.audio.project import AudioProject,AudioTrack,load_audio_project,save_audio_project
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
