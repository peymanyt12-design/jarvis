"""Verify the SVGA encoder produces real, spec-compliant v2 files."""
import io
import zlib

from PIL import Image

from svga_studio.core.proto import svga_pb2
from svga_studio.core.svga.decoder import decode_bytes, read_movie
from svga_studio.core.svga.encoder import Frame, Movie, Sprite, encode_movie, write_svga


def _png(color=(255, 0, 0, 255), size=(64, 64)) -> bytes:
    buf = io.BytesIO()
    Image.new("RGBA", size, color).save(buf, format="PNG")
    return buf.getvalue()


def _sample_movie() -> Movie:
    movie = Movie(width=200, height=200, fps=24, frames=3)
    png = _png()
    movie.add_image("img0", png)
    sprite = Sprite(image_key="img0")
    for i in range(3):
        sprite.frames.append(
            Frame(
                alpha=1.0 - i * 0.1,
                transform=(1.0, 0.0, 0.0, 1.0, float(i * 10), 0.0),
                layout=(0.0, 0.0, 64.0, 64.0),
            )
        )
    movie.add_sprite(sprite)
    return movie


def test_output_is_zlib_protobuf():
    data = encode_movie(_sample_movie())
    # Must be raw zlib (starts with 0x78) NOT a zip ("PK") or JSON ("{").
    assert data[0] == 0x78
    assert data[:2] != b"PK"
    raw = zlib.decompress(data)
    entity = svga_pb2.MovieEntity()
    entity.ParseFromString(raw)  # raises if not valid protobuf
    assert entity.version == "2.0.0"


def test_roundtrip_preserves_data():
    movie = _sample_movie()
    entity = decode_bytes(encode_movie(movie))
    assert entity.params.viewBoxWidth == 200
    assert entity.params.viewBoxHeight == 200
    assert entity.params.fps == 24
    assert entity.params.frames == 3
    assert set(entity.images.keys()) == {"img0"}
    assert bytes(entity.images["img0"]).startswith(b"\x89PNG")
    assert len(entity.sprites) == 1
    sprite = entity.sprites[0]
    assert sprite.imageKey == "img0"
    assert len(sprite.frames) == 3
    assert abs(sprite.frames[1].transform.tx - 10.0) < 1e-4
    assert abs(sprite.frames[2].alpha - 0.8) < 1e-4


def test_write_and_read_file(tmp_path):
    path = tmp_path / "sample.svga"
    write_svga(_sample_movie(), str(path))
    movie = read_movie(str(path))
    assert movie.width == 200
    assert len(movie.sprites) == 1
    assert len(movie.sprites[0].frames) == 3
