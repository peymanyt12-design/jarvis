"""Tests for importers, exporters and project serialization."""
import io

from PIL import Image

from svga_studio.core.model import PROP_X, Layer, Project
from svga_studio.effects import motion, particles
from svga_studio.io import exporters, importers
from svga_studio.io.project_io import load_project, project_from_dict, project_to_dict, save_project


def _write_png(path, color=(200, 50, 50, 255), size=(40, 40)):
    Image.new("RGBA", size, color).save(path)


def _write_gif(path, n=4, size=(32, 32)):
    frames = [Image.new("RGBA", size, (i * 40, 100, 200, 255)) for i in range(n)]
    frames[0].save(path, save_all=True, append_images=frames[1:], duration=100, loop=0)


def test_import_static(tmp_path):
    p = tmp_path / "a.png"
    _write_png(str(p))
    layer = importers.import_static_image(str(p))
    assert isinstance(layer, Layer)
    assert layer.source_size == (40, 40)
    assert layer.image_bytes[:4] == b"\x89PNG"


def test_import_animation_gif(tmp_path):
    p = tmp_path / "a.gif"
    _write_gif(str(p), n=5)
    result = importers.import_path(str(p))
    layer, fps, count = result
    assert count == 5
    assert layer.frame_images is not None
    assert len(layer.frame_images) == 5


def test_import_image_sequence(tmp_path):
    paths = []
    for i in range(3):
        p = tmp_path / f"f{i}.png"
        _write_png(str(p), color=(i * 50, 0, 0, 255))
        paths.append(str(p))
    layer, fps, count = importers.import_image_sequence(paths, fps=12)
    assert count == 3
    assert len(layer.frame_images) == 3


def _demo_project():
    buf = io.BytesIO()
    Image.new("RGBA", (60, 60), (240, 180, 60, 255)).save(buf, "PNG")
    proj = Project(width=200, height=200, fps=24, frame_count=8)
    layer = Layer("badge", buf.getvalue(), (60, 60))
    layer.tracks[PROP_X].default = 100
    layer.tracks["y"].default = 100
    motion.apply_preset(layer, "pulse", 8)
    proj.add_layer(layer)
    return proj


def test_export_svga_is_real(tmp_path):
    from svga_studio.core.svga.decoder import read_movie
    path = tmp_path / "out.svga"
    exporters.export_svga(_demo_project(), str(path))
    data = path.read_bytes()
    assert data[0] == 0x78  # zlib, not "PK" zip nor "{" json
    movie = read_movie(str(path))
    assert movie.frames == 8


def test_export_png_sequence(tmp_path):
    out = tmp_path / "seq"
    paths = exporters.export_png_sequence(_demo_project(), str(out))
    assert len(paths) == 8
    assert all(p.endswith(".png") for p in paths)


def test_export_gif(tmp_path):
    path = tmp_path / "out.gif"
    exporters.export_gif(_demo_project(), str(path))
    assert path.exists() and path.stat().st_size > 0


def test_project_roundtrip(tmp_path):
    proj = _demo_project()
    d = project_to_dict(proj)
    proj2 = project_from_dict(d)
    assert proj2.width == proj.width
    assert len(proj2.layers) == 1
    path = tmp_path / "p.sfsproj"
    save_project(proj, str(path))
    loaded = load_project(str(path))
    assert loaded.frame_count == proj.frame_count
    assert len(loaded.layers[0].tracks["scale_x"].keyframes) > 0


def test_particle_layer_generates(tmp_path):
    layer = particles.generate_particle_layer("snow", 120, 120, 6, 12)
    assert layer.frame_images is not None
    assert len(layer.frame_images) == 6
