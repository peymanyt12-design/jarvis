"""Software compositor that rasterizes an SVGA :class:`Movie` frame by frame.

Used for the realtime preview and for the PNG/GIF/MP4/WebM exporters. The
transform math mirrors the official SVGAPlayer so that what you preview matches
what plays back in a real SVGA player.
"""
from __future__ import annotations

import io
from typing import Dict, Optional, Tuple

from PIL import Image

from svga_studio.core.svga.encoder import Movie


def _affine_output_to_input(transform: Tuple[float, ...]) -> Optional[Tuple[float, ...]]:
    """Convert an SVGA forward transform into PIL's output->input coefficients."""
    a, b, c, d, tx, ty = transform
    det = a * d - c * b
    if abs(det) < 1e-12:
        return None
    return (
        d / det,
        -c / det,
        (c * ty - d * tx) / det,
        -b / det,
        a / det,
        (b * tx - a * ty) / det,
    )


class MovieRenderer:
    def __init__(self, movie: Movie):
        self.movie = movie
        self._decoded: Dict[str, Image.Image] = {}

    def _image(self, key: str) -> Optional[Image.Image]:
        if key not in self._decoded:
            data = self.movie.images.get(key)
            if not data:
                return None
            self._decoded[key] = Image.open(io.BytesIO(data)).convert("RGBA")
        return self._decoded[key]

    @property
    def frame_count(self) -> int:
        if self.movie.frames:
            return self.movie.frames
        return max((len(s.frames) for s in self.movie.sprites), default=0)

    def render_frame(
        self,
        index: int,
        background: Optional[Tuple[int, int, int, int]] = (0, 0, 0, 0),
    ) -> Image.Image:
        w = max(1, int(round(self.movie.width)))
        h = max(1, int(round(self.movie.height)))
        canvas = Image.new("RGBA", (w, h), background or (0, 0, 0, 0))

        for sprite in self.movie.sprites:
            if index < 0 or index >= len(sprite.frames):
                continue
            frame = sprite.frames[index]
            if frame.alpha <= 0.0:
                continue
            src = self._image(sprite.image_key)
            if src is None:
                continue

            lx, ly, lw, lh = frame.layout
            if lw > 0 and lh > 0 and (lw, lh) != src.size:
                src = src.crop(
                    (int(lx), int(ly), int(lx + lw), int(ly + lh))
                )

            coeffs = _affine_output_to_input(frame.transform)
            if coeffs is None:
                continue
            warped = src.transform(
                (w, h), Image.AFFINE, coeffs, resample=Image.BILINEAR
            )

            if frame.alpha < 1.0:
                alpha = warped.getchannel("A").point(
                    lambda v, a=frame.alpha: int(v * a)
                )
                warped.putalpha(alpha)

            canvas = Image.alpha_composite(canvas, warped)

        return canvas
