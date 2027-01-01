"""Offscreen Qt tests for processed preview failure handling."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from creative.color import ColorCorrection
from ui.preview import player as preview_module
from ui.preview.player import PreviewPlayer


@pytest.fixture(scope="module")
def app():
    instance = QApplication.instance() or QApplication([])
    yield instance


def test_preview_player_connects_process_error_handler(app):
    widget = PreviewPlayer()
    assert callable(widget._preview_error)
    widget.close()


def test_preview_proxy_build_failure_cleans_pending_state(app, tmp_path, monkeypatch):
    source = tmp_path / "source.mp4"
    source.write_bytes(b"source")
    widget = PreviewPlayer()
    widget._source_path = source

    def fail_build(*_args, **_kwargs):
        raise RuntimeError("FFmpeg command could not be built")

    monkeypatch.setattr(preview_module, "build_preview_proxy_args", fail_build)
    with pytest.raises(RuntimeError, match="could not be built"):
        widget.set_video_look(color_correction=ColorCorrection(exposure=0.5))

    assert widget._preview_pending is False
    assert widget._preview_dir is None
    widget.close()
