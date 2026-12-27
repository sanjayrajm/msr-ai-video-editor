import pytest
from core.config.settings import SettingsService

def test_default_settings_load(tmp_path):
    settings=SettingsService(tmp_path/"config.toml").load()
    assert settings.theme=="dark" and settings.default_fps_num==30
    assert settings.data_dir.exists()

def test_settings_update_persists(tmp_path):
    service=SettingsService(tmp_path/"config.toml")
    settings=service.update({"theme":"light","backup_count":3})
    assert settings.theme=="light" and settings.backup_count==3

def test_invalid_setting_rejected(tmp_path):
    with pytest.raises(ValueError): SettingsService(tmp_path/"config.toml").update({"theme":"neon"})
