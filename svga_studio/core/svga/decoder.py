"""Real SVGA 2.0 decoder.

Reads ``.svga`` v2 files (zlib-compressed protobuf ``MovieEntity``) and also
transparently handles the legacy v1 format (a ZIP archive containing
``movie.spec`` JSON + PNG frames) so that "import existing SVGA" works for real
files found in the wild.
"""
from __future__ import annotations

import io
import json
import zipfile
import zlib

from svga_studio.core.proto import svga_pb2
from svga_studio.core.svga.encoder import Frame, Movie, Sprite


def _is_zip(data: bytes) -> bool:
    return data[:2] == b"PK"


def decode_bytes(data: bytes) -> svga_pb2.MovieEntity:
    """Decode raw ``.svga`` v2 bytes into a protobuf ``MovieEntity``."""
    raw = zlib.decompress(data)
    entity = svga_pb2.MovieEntity()
    entity.ParseFromString(raw)
    return entity


def read_movie_entity(path: str) -> svga_pb2.MovieEntity:
    with open(path, "rb") as fh:
        data = fh.read()
    if _is_zip(data):
        raise ValueError(
            "This is a legacy SVGA v1 (ZIP) file; use read_movie() to import it."
        )
    return decode_bytes(data)


def _entity_to_movie(entity: svga_pb2.MovieEntity) -> Movie:
    movie = Movie(
        width=entity.params.viewBoxWidth,
        height=entity.params.viewBoxHeight,
        fps=entity.params.fps or 24,
        frames=entity.params.frames,
        version=entity.version or "2.0.0",
    )
    for key in entity.images:
        movie.images[key] = bytes(entity.images[key])
    for pb_sprite in entity.sprites:
        sprite = Sprite(image_key=pb_sprite.imageKey, matte_key=pb_sprite.matteKey)
        for pb_frame in pb_sprite.frames:
            sprite.frames.append(
                Frame(
                    alpha=pb_frame.alpha,
                    transform=(
                        pb_frame.transform.a,
                        pb_frame.transform.b,
                        pb_frame.transform.c,
                        pb_frame.transform.d,
                        pb_frame.transform.tx,
                        pb_frame.transform.ty,
                    ),
                    layout=(
                        pb_frame.layout.x,
                        pb_frame.layout.y,
                        pb_frame.layout.width,
                        pb_frame.layout.height,
                    ),
                    clip_path=pb_frame.clipPath,
                )
            )
        movie.sprites.append(sprite)
    return movie


def _decode_v1_zip(data: bytes) -> Movie:
    with zipfile.ZipFile(io.BytesIO(data)) as zf:
        spec_raw = zf.read("movie.spec")
        spec = json.loads(spec_raw)
        params = spec.get("movie", {}).get("params", spec.get("params", {}))
        movie = Movie(
            width=params.get("viewBoxWidth", 0.0),
            height=params.get("viewBoxHeight", 0.0),
            fps=params.get("fps", 24),
            frames=params.get("frames", 0),
            version=spec.get("ver", "1.0.0"),
        )
        images = spec.get("images", {})
        for key, filename in images.items():
            candidate = filename if filename.endswith(".png") else filename + ".png"
            try:
                movie.images[key] = zf.read(candidate)
            except KeyError:
                if key + ".png" in zf.namelist():
                    movie.images[key] = zf.read(key + ".png")
        for pb_sprite in spec.get("sprites", []):
            sprite = Sprite(image_key=pb_sprite.get("imageKey", ""))
            for f in pb_sprite.get("frames", []):
                t = f.get("transform", {}) or {}
                lay = f.get("layout", {}) or {}
                sprite.frames.append(
                    Frame(
                        alpha=f.get("alpha", 1.0),
                        transform=(
                            t.get("a", 1.0),
                            t.get("b", 0.0),
                            t.get("c", 0.0),
                            t.get("d", 1.0),
                            t.get("tx", 0.0),
                            t.get("ty", 0.0),
                        ),
                        layout=(
                            lay.get("x", 0.0),
                            lay.get("y", 0.0),
                            lay.get("width", 0.0),
                            lay.get("height", 0.0),
                        ),
                        clip_path=f.get("clipPath", ""),
                    )
                )
            movie.sprites.append(sprite)
        return movie


def read_movie(path: str) -> Movie:
    """Read any SVGA file (v2 protobuf or legacy v1 zip) into a :class:`Movie`."""
    with open(path, "rb") as fh:
        data = fh.read()
    if _is_zip(data):
        return _decode_v1_zip(data)
    return _entity_to_movie(decode_bytes(data))
