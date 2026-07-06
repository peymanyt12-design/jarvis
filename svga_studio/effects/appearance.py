"""Appearance effects baked into layer bitmaps.

Because SVGA sprites only carry an image + affine transform + alpha, per-pixel
effects (glow, shadow, neon) are baked into the layer's PNG so they survive
export to real SVGA. Implemented with Pillow + NumPy.
"""
from __future__ import annotations

import io
from typing import Tuple

import numpy as np
from PIL import Image, ImageFilter

from svga_studio.core.model import Layer


def _load(layer: Layer) -> Image.Image:
    return Image.open(io.BytesIO(layer.image_bytes)).convert("RGBA")


def _store(layer: Layer, img: Image.Image) -> None:
    buf = io.BytesIO()
    img.save(buf, "PNG")
    layer.image_bytes = buf.getvalue()
    layer.source_size = img.size
    # Re-centre the anchor on the new (padded) bitmap.
    layer.tracks["anchor_x"].default = img.size[0] / 2.0
    layer.tracks["anchor_y"].default = img.size[1] / 2.0


def _pad(img: Image.Image, pad: int) -> Image.Image:
    w, h = img.size
    out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
    out.paste(img, (pad, pad), img)
    return out


def apply_glow(layer: Layer, color: Tuple[int, int, int] = (255, 220, 120),
               radius: int = 16, intensity: float = 1.2) -> None:
    src = _load(layer)
    pad = radius * 2
    base = _pad(src, pad)
    alpha = base.getchannel("A")
    glow_mask = alpha.filter(ImageFilter.GaussianBlur(radius))
    glow = Image.new("RGBA", base.size, color + (0,))
    glow.putalpha(glow_mask.point(lambda v: int(min(255, v * intensity))))
    out = Image.alpha_composite(glow, base)
    _store(layer, out)


def apply_shadow(layer: Layer, offset: Tuple[int, int] = (6, 8),
                 blur: int = 10, opacity: float = 0.5) -> None:
    src = _load(layer)
    pad = blur * 2 + max(abs(offset[0]), abs(offset[1]))
    base = _pad(src, pad)
    alpha = base.getchannel("A")
    shadow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    shmask = alpha.filter(ImageFilter.GaussianBlur(blur)).point(
        lambda v: int(v * opacity)
    )
    black = Image.new("RGBA", base.size, (0, 0, 0, 255))
    black.putalpha(shmask)
    shadow = Image.new("RGBA", base.size, (0, 0, 0, 0))
    shadow.paste(black, offset)
    out = Image.alpha_composite(shadow, base)
    _store(layer, out)


def apply_neon(layer: Layer, color: Tuple[int, int, int] = (60, 200, 255),
               radius: int = 12) -> None:
    # Two-pass glow (tight + wide) for a neon look.
    apply_glow(layer, color=color, radius=radius, intensity=1.6)
    apply_glow(layer, color=color, radius=radius * 2, intensity=0.8)


def tint_color(layer: Layer, color: Tuple[int, int, int], strength: float = 0.5) -> None:
    src = _load(layer)
    arr = np.asarray(src).astype(np.float32)
    rgb = arr[..., :3]
    target = np.array(color, dtype=np.float32)
    arr[..., :3] = rgb * (1 - strength) + target * strength
    out = Image.fromarray(arr.clip(0, 255).astype(np.uint8), "RGBA")
    _store(layer, out)
