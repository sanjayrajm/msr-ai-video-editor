from __future__ import annotations
import pytest
from creative.assets import AssetCatalog
from creative.audio.sfx import SFXCatalog,SFXCategory,SFXPlacement
from creative.audio.voice import CapabilityState,VoiceEnhancementSettings,build_voice_enhancement_filter,unavailable_isolation_capability

def test_sfx_import_search_and_rights_filter(tmp_path):
    source=tmp_path/"whoosh.wav"; source.write_bytes(b"not-real-audio-fixture")
    catalog=SFXCatalog(AssetCatalog(tmp_path/"assets"))
    item=catalog.import_sfx(source,asset_id="whoosh-01",name="Soft Whoosh",category=SFXCategory.WHOOSH,source="Original studio recording",author="MSR Tech",license_id="creator-owned",allowed_uses=("personal","commercial"),rights_status="verified",tags=("transition","short"))
    assert item.distribution_ready
    assert catalog.search("soft")[0].asset.asset_id=="whoosh-01"
    assert catalog.search(category=SFXCategory.WHOOSH,include_unreviewed=False)

def test_sfx_defaults_to_review_required(tmp_path):
    source=tmp_path/"impact.wav"; source.write_bytes(b"fixture")
    catalog=SFXCatalog(AssetCatalog(tmp_path/"assets"))
    catalog.import_sfx(source,asset_id="impact-01",name="Impact",category=SFXCategory.IMPACT,source="External pack",author="Artist",license_id="CC-BY-4.0")
    assert not catalog.search()[0].distribution_ready
    assert catalog.search(include_unreviewed=False)==[]

@pytest.mark.parametrize("kwargs",[{"start_frame":-1,"duration_frames":10},{"start_frame":0,"duration_frames":0},{"start_frame":0,"duration_frames":10,"fade_in_frames":8,"fade_out_frames":8},{"start_frame":0,"duration_frames":10,"gain_db":25}])
def test_sfx_placement_rejects_invalid_values(kwargs):
    defaults={"asset_id":"whoosh-01","start_frame":0,"duration_frames":10}; defaults.update(kwargs)
    with pytest.raises(ValueError): SFXPlacement(**defaults)

def test_voice_enhancement_filter_is_bounded_and_deterministic():
    settings=VoiceEnhancementSettings(); result=build_voice_enhancement_filter(settings)
    assert "afftdn=" in result and "loudnorm=I=-16.0" in result
    assert result==build_voice_enhancement_filter(settings)

def test_voice_settings_reject_invalid_frequency_range():
    with pytest.raises(ValueError): VoiceEnhancementSettings(highpass_hz=5000,lowpass_hz=1000)

def test_voice_isolation_reports_missing_model_instead_of_fake_success():
    assert unavailable_isolation_capability().state==CapabilityState.MODEL_NOT_INSTALLED
