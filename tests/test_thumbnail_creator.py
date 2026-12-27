import pytest

from creative.thumbnails.layout import ThumbnailLayout, ThumbnailText


def test_thumbnail_text_layer_validates_and_preserves_position():
    item = ThumbnailText("MSR Tech", 0.08, 0.5, font_size=80, color="#FFFFFF")
    layout = ThumbnailLayout(text_layers=(item,))
    assert layout.width == 1280
    assert layout.height == 720
    assert layout.text_layers[0].text == "MSR Tech"


def test_thumbnail_rejects_invalid_text_position_and_canvas_size():
    with pytest.raises(ValueError):
        ThumbnailText("Invalid", 1.2, 0.5)
    with pytest.raises(ValueError):
        ThumbnailLayout(width=200, height=100)
