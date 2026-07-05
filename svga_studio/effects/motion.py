"""Animation presets ("AI animation") implemented as real keyframe generators.

These are fully SVGA-native: they write keyframes onto a layer's transform /
opacity tracks, so they export losslessly to SVGA v2 and play in any official
player. Each preset samples a smooth motion curve at a configurable resolution.
"""
from __future__ import annotations

import math
from typing import Callable, Dict

from svga_studio.core.model import (
    PROP_OPACITY,
    PROP_ROTATION,
    PROP_SCALE_X,
    PROP_SCALE_Y,
    PROP_X,
    PROP_Y,
    Layer,
)

# name -> human description, shown in the UI preset list.
PRESETS: Dict[str, str] = {
    "floating": "Gentle up/down float",
    "pulse": "Rhythmic scale pulse",
    "breathing": "Slow breathing scale",
    "shake": "Fast horizontal shake",
    "rotate": "Continuous rotation",
    "swing": "Pendulum swing rotation",
    "blink": "Opacity blink",
    "wave": "Combined x/y wave motion",
    "border_movement": "Orbit around a small circle",
    "energy_flow": "Opacity + scale energy pulse",
    "shine": "Quick opacity shine sweep",
}


def _sample(track, count: int, base: float, fn: Callable[[float], float], keys: int) -> None:
    """Write ``keys`` evenly-spaced keyframes sampling ``fn(phase)`` in [0, 1)."""
    keys = max(2, keys)
    for i in range(keys):
        frame = round(i * (count - 1) / (keys - 1))
        phase = frame / max(1, count)
        track.set_key(int(frame), base + fn(phase), "linear")


def apply_preset(
    layer: Layer,
    name: str,
    frame_count: int,
    *,
    intensity: float = 1.0,
    cycles: int = 1,
    keys: int = 16,
) -> None:
    """Apply a motion preset to ``layer`` over ``frame_count`` frames."""
    two_pi = 2 * math.pi * max(1, cycles)
    bx = layer.tracks[PROP_X].default
    by = layer.tracks[PROP_Y].default
    bsx = layer.tracks[PROP_SCALE_X].default
    bsy = layer.tracks[PROP_SCALE_Y].default
    brot = layer.tracks[PROP_ROTATION].default

    if name == "floating":
        amp = 18 * intensity
        _sample(layer.tracks[PROP_Y], frame_count, by,
                lambda p: -amp * math.sin(two_pi * p), keys)
    elif name == "pulse":
        amp = 0.12 * intensity
        f = lambda p: amp * (0.5 - 0.5 * math.cos(two_pi * p))
        _sample(layer.tracks[PROP_SCALE_X], frame_count, bsx, f, keys)
        _sample(layer.tracks[PROP_SCALE_Y], frame_count, bsy, f, keys)
    elif name == "breathing":
        amp = 0.06 * intensity
        f = lambda p: amp * math.sin(two_pi * p)
        _sample(layer.tracks[PROP_SCALE_X], frame_count, bsx, f, keys)
        _sample(layer.tracks[PROP_SCALE_Y], frame_count, bsy, f, keys)
    elif name == "shake":
        amp = 14 * intensity
        _sample(layer.tracks[PROP_X], frame_count, bx,
                lambda p: amp * math.sin(2 * math.pi * 6 * max(1, cycles) * p), keys * 2)
    elif name == "rotate":
        layer.tracks[PROP_ROTATION].set_key(0, brot, "linear")
        layer.tracks[PROP_ROTATION].set_key(frame_count - 1, brot + 360 * max(1, cycles), "linear")
    elif name == "swing":
        amp = 20 * intensity
        _sample(layer.tracks[PROP_ROTATION], frame_count, brot,
                lambda p: amp * math.sin(two_pi * p), keys)
    elif name == "blink":
        _sample(layer.tracks[PROP_OPACITY], frame_count, 0,
                lambda p: 0.5 + 0.5 * math.sin(two_pi * p) * intensity, keys)
    elif name == "wave":
        ax, ay = 16 * intensity, 12 * intensity
        _sample(layer.tracks[PROP_X], frame_count, bx,
                lambda p: ax * math.sin(two_pi * p), keys)
        _sample(layer.tracks[PROP_Y], frame_count, by,
                lambda p: ay * math.cos(two_pi * p), keys)
    elif name == "border_movement":
        r = 20 * intensity
        _sample(layer.tracks[PROP_X], frame_count, bx,
                lambda p: r * math.cos(two_pi * p), keys)
        _sample(layer.tracks[PROP_Y], frame_count, by,
                lambda p: r * math.sin(two_pi * p), keys)
    elif name == "energy_flow":
        _sample(layer.tracks[PROP_OPACITY], frame_count, 0,
                lambda p: 0.7 + 0.3 * math.sin(two_pi * p), keys)
        amp = 0.05 * intensity
        f = lambda p: amp * math.sin(two_pi * p)
        _sample(layer.tracks[PROP_SCALE_X], frame_count, bsx, f, keys)
        _sample(layer.tracks[PROP_SCALE_Y], frame_count, bsy, f, keys)
    elif name == "shine":
        _sample(layer.tracks[PROP_OPACITY], frame_count, 0,
                lambda p: max(0.0, min(1.0, 0.6 + 0.4 * math.cos(two_pi * p))), keys)
    else:
        raise ValueError(f"Unknown preset: {name}")
