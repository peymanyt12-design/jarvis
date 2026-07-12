"""Tests for the AI frame-editor upgrade: background removal, inner-hole/logo
detection, avatar-frame geometry, prompt-based recolouring and non-destructive
project serialisation."""
import io

import numpy as np
from PIL import Image

from svga_studio.ai import background_removal as bg
from svga_studio.ai import layer_separation as ls
from svga_studio.ai import prompt_edit as pe
from svga_studio.core.avatar_frame import (
    fit_project_to_frame,
    fit_to_frame,
    hole_rect,
    new_avatar_frame_project,
)
from svga_studio.core.model import (
    AVATAR_FRAME_SIZE,
    AVATAR_HOLE_SIZE,
    Layer,
    Project,
)
from svga_studio.io.project_io import project_from_dict, project_to_dict


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.convert("RGBA").save(buf, "PNG")
    return buf.getvalue()


def _solid_bg_with_disc(size=200):
    arr = np.zeros((size, size, 4), np.uint8)
    arr[..., :3] = (30, 60, 200)   # solid blue background
    arr[..., 3] = 255
    yy, xx = np.mgrid[0:size, 0:size]
    disc = (xx - size // 2) ** 2 + (yy - size // 2) ** 2 < 40 ** 2
    arr[disc] = (255, 215, 0, 255)  # gold subject
    return Image.fromarray(arr, "RGBA")


def _ring_with_hole(size=200):
    arr = np.zeros((size, size, 4), np.uint8)
    yy, xx = np.mgrid[0:size, 0:size]
    r2 = (xx - size // 2) ** 2 + (yy - size // 2) ** 2
    ring = (r2 < 90 ** 2) & (r2 > 50 ** 2)
    arr[ring] = (200, 150, 50, 255)
    return Image.fromarray(arr, "RGBA")


# ------------------------------------------------------------ background removal
def test_remove_background_makes_bg_transparent_keeps_subject():
    img = _solid_bg_with_disc()
    assert not bg.has_transparency(img)
    cut = bg.remove_background(img)
    alpha = np.asarray(cut)[..., 3]
    assert (alpha < 16).mean() > 0.5           # most of the solid bg is gone
    assert int(alpha[100, 100]) > 200          # subject centre preserved


def test_remove_background_noop_on_transparent_image():
    img = _ring_with_hole()  # already has transparency
    assert bg.has_transparency(img)
    out = bg.remove_background(img)
    assert np.array_equal(np.asarray(out), np.asarray(img))


# --------------------------------------------------------------- hole detection
def test_detect_inner_hole():
    hole = ls.detect_inner_hole(_ring_with_hole())
    assert hole is not None
    assert 40 < hole["radius"] < 60


def test_no_inner_hole_when_centre_opaque():
    assert ls.detect_inner_hole(_solid_bg_with_disc()) is None


def test_analyze_frame_report():
    report = ls.analyze_frame(_ring_with_hole())
    assert report["inner_hole"] is not None
    assert "frame" in report["detected_layers"] or report["detected_layers"]


# ------------------------------------------------------------- avatar geometry
def test_avatar_frame_project_dims():
    p = new_avatar_frame_project()
    assert (p.width, p.height) == (AVATAR_FRAME_SIZE, AVATAR_FRAME_SIZE)
    assert p.background == (0, 0, 0, 0)


def test_hole_rect_centered():
    x, y, w, h = hole_rect()
    assert (w, h) == (AVATAR_HOLE_SIZE, AVATAR_HOLE_SIZE)
    assert x == y == (AVATAR_FRAME_SIZE - AVATAR_HOLE_SIZE) // 2


def test_fit_to_frame_size_and_aspect():
    fitted = fit_to_frame(Image.new("RGBA", (400, 200), (255, 0, 0, 255)))
    assert fitted.size == (AVATAR_FRAME_SIZE, AVATAR_FRAME_SIZE)
    # a 2:1 image fit into a square leaves transparent top/bottom bands
    alpha = np.asarray(fitted)[..., 3]
    assert alpha[0, AVATAR_FRAME_SIZE // 2] == 0


def test_fit_project_to_frame_fits_all_layers():
    # Two full-canvas 1024x1024 layers (as produced by separation) must BOTH be
    # resized to 300x300 so the multi-layer frame stays aligned.
    proj = Project(width=1024, height=1024)
    for name in ("frame", "logo"):
        proj.add_layer(Layer(name, _png(Image.new("RGBA", (1024, 1024))), (1024, 1024)))
    count = fit_project_to_frame(proj)
    assert count == 2
    assert (proj.width, proj.height) == (AVATAR_FRAME_SIZE, AVATAR_FRAME_SIZE)
    for layer in proj.layers:
        assert layer.source_size == (AVATAR_FRAME_SIZE, AVATAR_FRAME_SIZE)
        assert layer.original_image_bytes is not None  # revertible
        assert layer.tracks["x"].default == AVATAR_FRAME_SIZE / 2.0
        assert layer.tracks["anchor_x"].default == AVATAR_FRAME_SIZE / 2.0


# ------------------------------------------------------------- prompt editing
def test_deterministic_tint_recolor():
    img = _solid_bg_with_disc()
    result = pe.deterministic_edit(img, "make it gold")
    assert result is not None
    _, log = result
    assert "tint" in log


def test_deterministic_replace_hue():
    img = _solid_bg_with_disc()
    result = pe.deterministic_edit(img, "turn blue into purple")
    assert result is not None
    _, log = result
    assert "->" in log


def test_edit_layer_is_reversible():
    img = _solid_bg_with_disc()
    layer = Layer("subject", _png(img), img.size)
    before = layer.image_bytes
    src = pe.edit_layer(layer, "make it gold", prefer_generative=False)
    assert src.startswith("recolor")
    assert layer.original_image_bytes is not None
    assert layer.image_bytes != before
    assert pe.revert_layer(layer) is True
    assert layer.image_bytes == before
    assert layer.original_image_bytes is None


def test_edit_layer_no_match_returns_empty():
    layer = Layer("subject", _png(_solid_bg_with_disc()), (200, 200))
    assert pe.edit_layer(layer, "do something vague", prefer_generative=False) == ""


# --------------------------------------------------- non-destructive project io
def test_project_roundtrip_preserves_new_fields():
    img = _solid_bg_with_disc()
    layer = Layer("frame", _png(img), img.size, role="frame")
    layer.preserve_original()
    proj = Project(original_image=_png(img))
    proj.log_operation("import", "a.png")
    proj.add_layer(layer)

    restored = project_from_dict(project_to_dict(proj))
    assert restored.original_image is not None
    assert restored.history == [{"kind": "import", "detail": "a.png"}]
    assert restored.layers[0].role == "frame"
    assert restored.layers[0].original_image_bytes is not None
