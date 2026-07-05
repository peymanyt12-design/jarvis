"""Tests for the project data model, interpolation and compile pipeline."""
import io

from PIL import Image

from svga_studio.core.interpolation import apply_easing, cubic_bezier
from svga_studio.core.model import (
    PROP_OPACITY,
    PROP_X,
    Layer,
    Project,
    Track,
)


def _png(size=(50, 50)):
    buf = io.BytesIO()
    Image.new("RGBA", size, (10, 200, 120, 255)).save(buf, "PNG")
    return buf.getvalue()


def test_track_interpolation_linear():
    t = Track(name="x", default=0.0)
    t.set_key(0, 0.0)
    t.set_key(10, 100.0, "linear")
    assert t.value_at(0) == 0.0
    assert t.value_at(5) == 50.0
    assert t.value_at(10) == 100.0
    # Clamps beyond the range.
    assert t.value_at(-5) == 0.0
    assert t.value_at(99) == 100.0


def test_track_no_keys_returns_default():
    t = Track(name="opacity", default=0.7)
    assert t.value_at(3) == 0.7


def test_easing_bounds():
    for name in ("linear", "ease_in", "ease_out", "ease_in_out", "bounce", "elastic"):
        assert abs(apply_easing(name, 0.0)) < 1e-6
        assert abs(apply_easing(name, 1.0) - 1.0) < 1e-6


def test_cubic_bezier_monotone_ease():
    y0 = cubic_bezier(0.0, 0.42, 0.0, 0.58, 1.0)
    y1 = cubic_bezier(1.0, 0.42, 0.0, 0.58, 1.0)
    assert abs(y0) < 1e-3
    assert abs(y1 - 1.0) < 1e-3


def test_compile_still_layer():
    proj = Project(width=200, height=200, fps=24, frame_count=10)
    layer = Layer(name="l", image_bytes=_png(), source_size=(50, 50))
    layer.tracks[PROP_X].set_key(0, 0.0)
    layer.tracks[PROP_X].set_key(9, 90.0)
    layer.tracks[PROP_OPACITY].set_key(0, 1.0)
    layer.tracks[PROP_OPACITY].set_key(9, 0.0)
    proj.add_layer(layer)
    movie = proj.compile_to_movie()
    assert movie.frames == 10
    assert len(movie.sprites) == 1
    sprite = movie.sprites[0]
    assert len(sprite.frames) == 10
    # tx increases with x.
    assert sprite.frames[9].transform[4] > sprite.frames[0].transform[4]
    assert sprite.frames[9].alpha == 0.0


def test_compile_flipbook_layer():
    proj = Project(width=100, height=100, fps=12, frame_count=3)
    frames = [_png() for _ in range(3)]
    layer = Layer(name="seq", image_bytes=frames[0], source_size=(50, 50),
                  frame_images=frames)
    proj.add_layer(layer)
    movie = proj.compile_to_movie()
    # One sprite per source image.
    assert len(movie.sprites) == 3
    # Each source image is visible on exactly one frame.
    for i, sprite in enumerate(movie.sprites):
        visible = [f for f, fr in enumerate(sprite.frames) if fr.alpha > 0]
        assert visible == [i]


def test_layer_move_and_remove():
    proj = Project()
    a = proj.add_layer(Layer("a", _png(), (50, 50)))
    b = proj.add_layer(Layer("b", _png(), (50, 50)))
    proj.move_layer(a.layer_id, 1)
    assert proj.layers[0].layer_id == b.layer_id
    proj.remove_layer(b.layer_id)
    assert len(proj.layers) == 1
