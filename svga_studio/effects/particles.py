"""Procedural particle systems rendered to per-frame PNGs (a flipbook layer).

A real, deterministic 2D particle simulator. Each preset configures spawn rate,
motion, colour and shape. The output is a :class:`Layer` with ``frame_images``
so the whole particle animation exports natively to SVGA v2.

Presets: sparkles, snow, rain, fire, smoke, magic, golden, energy, lightning,
floating (bokeh).
"""
from __future__ import annotations

import io
import math
from dataclasses import dataclass
from typing import List, Tuple

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from svga_studio.core.model import Layer


@dataclass
class ParticleConfig:
    color: Tuple[int, int, int]
    count: int = 60
    size: Tuple[float, float] = (2.0, 6.0)
    speed: Tuple[float, float] = (20.0, 60.0)      # px/sec, downward positive
    drift: float = 10.0                             # horizontal sway amplitude
    gravity: float = 0.0
    life: Tuple[float, float] = (1.0, 2.5)          # seconds
    upward: bool = False
    glow: int = 3
    fade: bool = True
    shape: str = "circle"                           # circle | streak | star


PRESETS = {
    "sparkles": ParticleConfig((255, 240, 180), count=70, size=(1.5, 4.5),
                               speed=(4, 16), drift=6, life=(0.6, 1.4), glow=4, shape="star"),
    "snow": ParticleConfig((255, 255, 255), count=90, size=(2, 6),
                            speed=(20, 55), drift=16, life=(2.0, 4.0), glow=2),
    "rain": ParticleConfig((180, 210, 255), count=120, size=(1, 2),
                           speed=(220, 380), drift=2, life=(0.4, 0.8), glow=0, shape="streak"),
    "fire": ParticleConfig((255, 140, 40), count=80, size=(3, 9),
                           speed=(40, 90), drift=10, life=(0.5, 1.2), upward=True, glow=5),
    "smoke": ParticleConfig((120, 120, 130), count=45, size=(8, 22),
                            speed=(15, 35), drift=14, life=(1.5, 3.0), upward=True, glow=6, fade=True),
    "magic": ParticleConfig((190, 120, 255), count=75, size=(2, 6),
                            speed=(10, 40), drift=22, life=(0.8, 1.8), glow=5, shape="star"),
    "golden": ParticleConfig((255, 205, 90), count=70, size=(2, 7),
                             speed=(8, 26), drift=12, life=(1.0, 2.4), glow=5, shape="star"),
    "energy": ParticleConfig((90, 220, 255), count=80, size=(2, 5),
                             speed=(30, 80), drift=18, life=(0.6, 1.4), glow=6),
    "lightning": ParticleConfig((200, 230, 255), count=30, size=(1, 3),
                                speed=(200, 320), drift=4, life=(0.2, 0.5), glow=3, shape="streak"),
    "floating": ParticleConfig((255, 255, 255), count=40, size=(4, 12),
                               speed=(6, 18), drift=20, life=(2.0, 4.0), glow=6),
}


class _RNG:
    def __init__(self, seed: int = 1234):
        self.rng = np.random.default_rng(seed)

    def uniform(self, a, b, n=None):
        return self.rng.uniform(a, b, n)


def _draw_particle(draw: ImageDraw.ImageDraw, x, y, r, color, alpha, shape):
    c = color + (int(max(0, min(255, alpha))),)
    if shape == "streak":
        draw.line([(x, y), (x, y + r * 6)], fill=c, width=max(1, int(r)))
    elif shape == "star":
        pts = []
        for k in range(10):
            ang = math.pi / 5 * k - math.pi / 2
            rad = r if k % 2 == 0 else r * 0.42
            pts.append((x + rad * math.cos(ang), y + rad * math.sin(ang)))
        draw.polygon(pts, fill=c)
    else:
        draw.ellipse([x - r, y - r, x + r, y + r], fill=c)


def generate_particle_layer(
    preset: str,
    width: int,
    height: int,
    frame_count: int,
    fps: int = 24,
    seed: int = 7,
) -> Layer:
    cfg = PRESETS.get(preset)
    if cfg is None:
        raise ValueError(f"Unknown particle preset: {preset}")
    rng = _RNG(seed)
    dt = 1.0 / max(1, fps)
    duration = frame_count * dt

    n = cfg.count
    # Randomised, but deterministic per-particle attributes.
    px = rng.uniform(0, width, n)
    py = rng.uniform(0, height, n)
    size = rng.uniform(cfg.size[0], cfg.size[1], n)
    speed = rng.uniform(cfg.speed[0], cfg.speed[1], n)
    life = rng.uniform(cfg.life[0], cfg.life[1], n)
    birth = rng.uniform(-life, duration, n)
    drift_phase = rng.uniform(0, 2 * math.pi, n)
    drift_freq = rng.uniform(0.5, 1.5, n)

    frames: List[bytes] = []
    direction = -1.0 if cfg.upward else 1.0
    for f in range(frame_count):
        t = f * dt
        img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        age = (t - birth) % (life + 1e-6)
        frac = age / (life + 1e-6)
        for i in range(n):
            if birth[i] > t and birth[i] - duration > t:
                pass
            a = age[i]
            fr = frac[i]
            # Position at time a since (re)birth.
            y = py[i] + direction * speed[i] * a + 0.5 * cfg.gravity * a * a
            y = y % (height + 40) if not cfg.upward else (py[i] - speed[i] * a) % (height + 40)
            x = px[i] + cfg.drift * math.sin(drift_freq[i] * 2 * math.pi * a + drift_phase[i])
            if cfg.fade:
                alpha = 255 * math.sin(math.pi * min(1.0, max(0.0, fr)))
            else:
                alpha = 255 * (1.0 - fr) if fr > 0.6 else 255
            _draw_particle(draw, x, y, size[i], cfg.color, alpha, cfg.shape)
        if cfg.glow:
            glow = img.filter(ImageFilter.GaussianBlur(cfg.glow))
            img = Image.alpha_composite(glow, img)
        buf = io.BytesIO()
        img.save(buf, "PNG")
        frames.append(buf.getvalue())

    layer = Layer(
        name=f"{preset} particles",
        image_bytes=frames[0],
        source_size=(width, height),
        frame_images=frames,
    )
    layer.tracks["anchor_x"].default = 0.0
    layer.tracks["anchor_y"].default = 0.0
    return layer
