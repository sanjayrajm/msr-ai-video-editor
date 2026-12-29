from __future__ import annotations

import pytest

from creative.assets import AssetCatalog
from creative.templates import TemplateManifest, TemplateStore


def test_asset_import_records_provenance_and_checksum(tmp_path):
    source = tmp_path / "sound.wav"
    source.write_bytes(b"fake-audio-data")
    catalog = AssetCatalog(tmp_path / "catalog")
    record = catalog.import_file(
        source, asset_id="whoosh-01", name="Whoosh", kind="sfx",
        source="Created in-house", author="MSR Tech", license_id="creator-owned",
        allowed_uses=("personal", "commercial"), rights_status="verified",
    )
    loaded = catalog.get("whoosh-01")
    assert loaded == record
    assert loaded.distribution_ready
    assert (catalog.directory / loaded.relative_path).read_bytes() == source.read_bytes()


def test_asset_import_requires_license_and_safe_id(tmp_path):
    source = tmp_path / "clip.mp4"
    source.write_bytes(b"clip")
    catalog = AssetCatalog(tmp_path / "catalog")
    with pytest.raises(ValueError, match="License"):
        catalog.import_file(source, asset_id="clip", name="Clip", kind="video", source="User upload",
                            author="", license_id="")
    with pytest.raises(ValueError, match="Invalid asset id"):
        catalog.import_file(source, asset_id="../clip", name="Clip", kind="video", source="User upload",
                            author="", license_id="creator-owned")


def test_asset_catalog_detects_tampering(tmp_path):
    source = tmp_path / "music.wav"
    source.write_bytes(b"original")
    catalog = AssetCatalog(tmp_path / "catalog")
    record = catalog.import_file(source, asset_id="music-1", name="Music", kind="audio",
                                 source="User upload", author="User", license_id="user-owned")
    stored = catalog.directory / record.relative_path
    stored.write_bytes(b"changed")
    with pytest.raises(ValueError, match="checksum"):
        catalog.get("music-1")


def test_asset_defaults_to_review_required(tmp_path):
    source = tmp_path / "image.png"
    source.write_bytes(b"image")
    catalog = AssetCatalog(tmp_path / "catalog")
    record = catalog.import_file(source, asset_id="image-1", name="Image", kind="image",
                                 source="External pack", author="Artist", license_id="CC-BY-4.0")
    assert not record.distribution_ready
    assert record.rights_status == "review_required"


def test_template_manifest_round_trip_and_asset_reference_validation(tmp_path):
    source = tmp_path / "title.png"
    source.write_bytes(b"asset")
    catalog = AssetCatalog(tmp_path / "assets")
    asset = catalog.import_file(source, asset_id="title-card", name="Title Card", kind="image",
                                source="User upload", author="User", license_id="user-owned",
                                rights_status="verified")
    manifest = TemplateManifest(
        template_id="fitness-short", name="Fitness Short", category="short-form",
        description="Vertical fitness promo", width=1080, height=1920,
        fps_num=30, fps_den=1, asset_ids=(asset.asset_id,), tags=("fitness", "reels"),
    )
    store = TemplateStore(tmp_path / "templates", catalog)
    store.save(manifest)
    assert store.load("fitness-short") == manifest
    assert store.list_ids() == ["fitness-short"]


def test_template_rejects_missing_asset_reference(tmp_path):
    catalog = AssetCatalog(tmp_path / "assets")
    manifest = TemplateManifest(
        template_id="missing-asset", name="Missing Asset", category="test",
        description="", width=1920, height=1080, fps_num=30000, fps_den=1001,
        asset_ids=("not-installed",),
    )
    store = TemplateStore(tmp_path / "templates", catalog)
    with pytest.raises(FileNotFoundError):
        store.save(manifest)


def test_template_rejects_invalid_profile_and_duplicate_assets():
    with pytest.raises(ValueError, match="dimensions"):
        TemplateManifest("bad-size", "Bad", "test", "", 1, 1080, 30, 1)
    with pytest.raises(ValueError, match="unique"):
        TemplateManifest("duplicate", "Duplicate", "test", "", 1080, 1920, 30, 1,
                         asset_ids=("a1", "a1"))


def test_template_store_rejects_path_traversal(tmp_path):
    store = TemplateStore(tmp_path)
    with pytest.raises(ValueError, match="Invalid template id"):
        store.load("../outside")
