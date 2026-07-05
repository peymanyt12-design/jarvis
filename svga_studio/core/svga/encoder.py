"""Real SVGA 2.0 encoder.

Produces byte-for-byte spec-compliant ``.svga`` files that play in the official
SVGAPlayer (iOS / Android / Web) v2. A v2 file is simply::

    zlib.compress(MovieEntity.SerializeToString())

Nothing here is faked: the output is a protobuf ``MovieEntity`` compressed with
raw zlib, exactly as the official players expect.
"""
from __future__ import annotations

import zlib
from dataclasses import dataclass, field
from typing import Dict, List

from svga_studio.core.proto import svga_pb2

# SVGA v2 format version string written into the MovieEntity.
SVGA_VERSION = "2.0.0"


@dataclass
class Frame:
    """A single sprite frame.

    The transform is a 2x3 affine matrix ``[a, b, c, d, tx, ty]`` following the
    same convention as ``CGAffineTransform`` used by the official players::

        x' = a*x + c*y + tx
        y' = b*x + d*y + ty

    ``layout`` is the source bitmap rectangle (usually ``0, 0, w, h``).
    """

    alpha: float = 1.0
    transform: tuple = (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)
    layout: tuple = (0.0, 0.0, 0.0, 0.0)
    clip_path: str = ""


@dataclass
class Sprite:
    image_key: str
    frames: List[Frame] = field(default_factory=list)
    matte_key: str = ""


@dataclass
class Movie:
    """High-level, encoder-agnostic representation of an SVGA movie."""

    width: float
    height: float
    fps: int = 24
    frames: int = 0
    images: Dict[str, bytes] = field(default_factory=dict)
    sprites: List[Sprite] = field(default_factory=list)
    version: str = SVGA_VERSION

    def add_image(self, key: str, png_bytes: bytes) -> None:
        self.images[key] = png_bytes

    def add_sprite(self, sprite: Sprite) -> None:
        self.sprites.append(sprite)


def _fill_transform(dst, t: tuple) -> None:
    a, b, c, d, tx, ty = t
    dst.a, dst.b, dst.c, dst.d, dst.tx, dst.ty = (
        float(a),
        float(b),
        float(c),
        float(d),
        float(tx),
        float(ty),
    )


def build_movie_entity(movie: Movie) -> svga_pb2.MovieEntity:
    """Convert a :class:`Movie` into a protobuf ``MovieEntity``."""
    entity = svga_pb2.MovieEntity()
    entity.version = movie.version

    frame_count = movie.frames
    if frame_count <= 0:
        frame_count = max((len(s.frames) for s in movie.sprites), default=0)

    entity.params.viewBoxWidth = float(movie.width)
    entity.params.viewBoxHeight = float(movie.height)
    entity.params.fps = int(movie.fps)
    entity.params.frames = int(frame_count)

    for key, data in movie.images.items():
        entity.images[key] = data

    for sprite in movie.sprites:
        pb_sprite = entity.sprites.add()
        pb_sprite.imageKey = sprite.image_key
        if sprite.matte_key:
            pb_sprite.matteKey = sprite.matte_key
        for frame in sprite.frames:
            pb_frame = pb_sprite.frames.add()
            pb_frame.alpha = float(frame.alpha)
            lx, ly, lw, lh = frame.layout
            pb_frame.layout.x = float(lx)
            pb_frame.layout.y = float(ly)
            pb_frame.layout.width = float(lw)
            pb_frame.layout.height = float(lh)
            _fill_transform(pb_frame.transform, frame.transform)
            if frame.clip_path:
                pb_frame.clipPath = frame.clip_path

    return entity


def encode_movie(movie: Movie) -> bytes:
    """Serialize and zlib-compress a :class:`Movie` into ``.svga`` v2 bytes."""
    entity = build_movie_entity(movie)
    raw = entity.SerializeToString()
    return zlib.compress(raw, level=zlib.Z_BEST_COMPRESSION)


def write_svga(movie: Movie, path: str) -> None:
    """Encode ``movie`` and write it to ``path`` as a real ``.svga`` v2 file."""
    data = encode_movie(movie)
    with open(path, "wb") as fh:
        fh.write(data)
