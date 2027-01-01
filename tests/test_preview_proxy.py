from pathlib import Path

import pytest

from creative.render.ffmpeg import CreativeRenderError
from creative.render.preview import build_preview_proxy_args


def test_preview_proxy_uses_shared_filter_and_reduced_resolution(tmp_path: Path) -> None:
    source = tmp_path / "source.mp4"
    source.write_bytes(b"source")
    destination = tmp_path / "preview.mp4"

    args = build_preview_proxy_args(source, destination, "hue=s=0,eq=contrast=1.2", "ffmpeg")

    assert args[0] == "ffmpeg"
    assert args[args.index("-i") + 1] == str(source.resolve())
    filters = args[args.index("-vf") + 1]
    assert filters.startswith("scale=")
    assert filters.endswith(",hue=s=0,eq=contrast=1.2")
    assert args[args.index("-map", args.index("-map") + 1) + 1] == "0:a?"
    assert "-an" not in args
    assert str(destination.resolve()) == args[-1]
    assert source.read_bytes() == b"source"


def test_preview_proxy_rejects_empty_filter(tmp_path: Path) -> None:
    source = tmp_path / "source.mp4"
    source.write_bytes(b"source")
    with pytest.raises(CreativeRenderError, match="non-empty"):
        build_preview_proxy_args(source, tmp_path / "preview.mp4", "  ", "ffmpeg")


def test_preview_proxy_rejects_source_overwrite(tmp_path: Path) -> None:
    source = tmp_path / "source.mp4"
    source.write_bytes(b"source")
    with pytest.raises(CreativeRenderError, match="different from source"):
        build_preview_proxy_args(source, source, "hue=s=0", "ffmpeg")


def test_preview_proxy_rejects_missing_source(tmp_path: Path) -> None:
    with pytest.raises(CreativeRenderError, match="Source media does not exist"):
        build_preview_proxy_args(tmp_path / "missing.mp4", tmp_path / "preview.mp4", "hue=s=0", "ffmpeg")
