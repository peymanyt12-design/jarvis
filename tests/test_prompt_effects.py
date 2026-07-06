"""Tests for the prompt-driven AI effects (deterministic keyword path)."""
import io

from PIL import Image

from svga_studio.ai.prompt_effects import apply_prompt, interpret_prompt
from svga_studio.core.model import Layer, Project


def _layer():
    buf = io.BytesIO()
    Image.new("RGBA", (64, 64), (200, 120, 60, 255)).save(buf, "PNG")
    return Layer("subject", buf.getvalue(), (64, 64))


def test_interpret_english_prompt():
    plan = interpret_prompt("make it float with a strong golden glow")
    assert "floating" in plan.motions
    assert any(a.kind == "glow" and a.color == (255, 205, 90) for a in plan.appearance)
    assert plan.intensity == 2.0


def test_interpret_turkish_prompt():
    # "golden particles and a pulsing effect"
    plan = interpret_prompt("altın parçacıklar ve nabız gibi atan bir efekt")
    assert "golden" in plan.particles
    assert "pulse" in plan.motions


def test_interpret_turkish_snow_neon():
    plan = interpret_prompt("kar yağsın ve mavi neon olsun")
    assert "snow" in plan.particles
    assert any(a.kind == "neon" and a.color == (70, 140, 255) for a in plan.appearance)


def test_subtle_intensity():
    assert interpret_prompt("a subtle shake").intensity == 0.6
    assert interpret_prompt("hafif bir titreşim").intensity == 0.6


def test_unknown_prompt_is_empty():
    plan = interpret_prompt("hello there friend")
    assert not plan.particles and not plan.motions and not plan.appearance


def test_apply_prompt_motion_bakes_keyframes():
    proj = Project(width=128, height=128, fps=24, frame_count=24)
    layer = _layer()
    layer.tracks["x"].default = 64
    layer.tracks["y"].default = 64
    proj.add_layer(layer)
    plan, log = apply_prompt(proj, "pulse animation", layer, use_llm=False)
    assert "pulse" in plan.motions
    # Keyframes were written on the scale tracks.
    assert len(layer.tracks["scale_x"].keyframes) > 1
    assert log


def test_apply_prompt_adds_particle_layer():
    proj = Project(width=128, height=128, fps=12, frame_count=6)
    proj.add_layer(_layer())
    before = len(proj.layers)
    plan, log = apply_prompt(proj, "add some magic", use_llm=False)
    assert plan.particles == ["magic"]
    assert len(proj.layers) == before + 1
    # The new particle layer is a flipbook (one image per frame).
    assert proj.layers[-1].frame_images is not None


def test_apply_prompt_glow_changes_bitmap():
    proj = Project(width=128, height=128, fps=24, frame_count=12)
    layer = _layer()
    proj.add_layer(layer)
    original = layer.image_bytes
    apply_prompt(proj, "add a red glow", layer, use_llm=False)
    # Glow bakes into (and enlarges) the bitmap.
    assert layer.image_bytes != original


def test_end_to_end_exports_real_svga(tmp_path):
    from svga_studio.core.svga.decoder import read_movie
    from svga_studio.io.exporters import export_svga
    proj = Project(width=128, height=128, fps=24, frame_count=16)
    layer = _layer()
    layer.tracks["x"].default = 64
    layer.tracks["y"].default = 64
    proj.add_layer(layer)
    apply_prompt(proj, "floating with a golden glow and snow", layer, use_llm=False)
    out = tmp_path / "prompt.svga"
    export_svga(proj, str(out))
    data = out.read_bytes()
    assert data[0] == 0x78  # real zlib+protobuf SVGA, not zip/json
    movie = read_movie(str(out))
    assert movie.frames == 16
    assert len(movie.sprites) >= 2  # subject + snow particle frames
