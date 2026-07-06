"""Project data model: layers, animatable property tracks and keyframes.

A :class:`Project` compiles down to an SVGA :class:`~svga_studio.core.svga.encoder.Movie`,
which is the single representation used for BOTH realtime preview and export.
That guarantees "what you preview is what you export" and that every export path
goes through the same verified SVGA pipeline.
"""
from __future__ import annotations

import math
import uuid
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Tuple

import numpy as np

from svga_studio.core.interpolation import apply_easing, cubic_bezier
from svga_studio.core.svga.encoder import Frame, Movie, Sprite

# Canonical animatable property names.
PROP_X = "x"
PROP_Y = "y"
PROP_ANCHOR_X = "anchor_x"
PROP_ANCHOR_Y = "anchor_y"
PROP_SCALE_X = "scale_x"
PROP_SCALE_Y = "scale_y"
PROP_ROTATION = "rotation"
PROP_OPACITY = "opacity"

DEFAULTS: Dict[str, float] = {
    PROP_X: 0.0,
    PROP_Y: 0.0,
    PROP_ANCHOR_X: 0.0,
    PROP_ANCHOR_Y: 0.0,
    PROP_SCALE_X: 1.0,
    PROP_SCALE_Y: 1.0,
    PROP_ROTATION: 0.0,
    PROP_OPACITY: 1.0,
}

# Fixed avatar-frame geometry for voice-chat frames.
AVATAR_FRAME_SIZE = 300   # outer frame, px
AVATAR_HOLE_SIZE = 152    # inner transparent avatar hole, px


@dataclass
class Keyframe:
    frame: int
    value: float
    easing: str = "linear"
    # Optional custom cubic-bezier control points (overrides ``easing``).
    bezier: Optional[Tuple[float, float, float, float]] = None


@dataclass
class Track:
    """An animatable property: an ordered list of keyframes over time."""

    name: str
    default: float = 0.0
    keyframes: List[Keyframe] = field(default_factory=list)

    def set_key(self, frame: int, value: float, easing: str = "linear",
                bezier: Optional[Tuple[float, float, float, float]] = None) -> Keyframe:
        for kf in self.keyframes:
            if kf.frame == frame:
                kf.value = value
                kf.easing = easing
                kf.bezier = bezier
                return kf
        kf = Keyframe(frame=frame, value=value, easing=easing, bezier=bezier)
        self.keyframes.append(kf)
        self.keyframes.sort(key=lambda k: k.frame)
        return kf

    def remove_key(self, frame: int) -> None:
        self.keyframes = [k for k in self.keyframes if k.frame != frame]

    def value_at(self, frame: float) -> float:
        if not self.keyframes:
            return self.default
        if frame <= self.keyframes[0].frame:
            return self.keyframes[0].value
        if frame >= self.keyframes[-1].frame:
            return self.keyframes[-1].value
        for i in range(len(self.keyframes) - 1):
            a, b = self.keyframes[i], self.keyframes[i + 1]
            if a.frame <= frame <= b.frame:
                span = b.frame - a.frame
                if span <= 0:
                    return b.value
                t = (frame - a.frame) / span
                if b.bezier is not None:
                    e = cubic_bezier(t, *b.bezier)
                else:
                    e = apply_easing(b.easing, t)
                return a.value + (b.value - a.value) * e
        return self.keyframes[-1].value


@dataclass
class Layer:
    name: str
    image_bytes: bytes  # PNG binary (the still image, or first frame of a sequence)
    source_size: Tuple[int, int]
    layer_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    visible: bool = True
    tracks: Dict[str, Track] = field(default_factory=dict)
    effects: List[dict] = field(default_factory=list)
    # For animated (flipbook) imports: one PNG per source frame. When set the
    # layer plays these images in sequence while still honouring the TRS/opacity
    # tracks below.
    frame_images: Optional[List[bytes]] = None
    # Semantic role from AI analysis: background/glow/frame/avatar_hole/
    # decorations/particles/text/logo/foreground. Empty for plain imports.
    role: str = ""
    # Pristine pixels captured the first time the layer is edited, so any AI
    # edit (recolor/restyle/bg-removal) stays fully reversible.
    original_image_bytes: Optional[bytes] = None

    def preserve_original(self) -> None:
        """Snapshot current pixels as the revertible original (once)."""
        if self.original_image_bytes is None:
            self.original_image_bytes = self.image_bytes

    def __post_init__(self) -> None:
        for name, default in DEFAULTS.items():
            self.tracks.setdefault(name, Track(name=name, default=default))
        # Default the anchor to the image centre for natural scale/rotate.
        w, h = self.source_size
        if not self.tracks[PROP_ANCHOR_X].keyframes:
            self.tracks[PROP_ANCHOR_X].default = w / 2.0
        if not self.tracks[PROP_ANCHOR_Y].keyframes:
            self.tracks[PROP_ANCHOR_Y].default = h / 2.0

    def track(self, name: str) -> Track:
        return self.tracks[name]

    def value(self, name: str, frame: float) -> float:
        return self.tracks[name].value_at(frame)


def _affine_matrix(px, py, ax, ay, sx, sy, rot_deg) -> Tuple[float, ...]:
    """Compose Translate(p) * Rotate * Scale * Translate(-anchor).

    Returns SVGA transform tuple ``(a, b, c, d, tx, ty)`` where
    ``x' = a*x + c*y + tx`` and ``y' = b*x + d*y + ty``.
    """
    theta = math.radians(rot_deg)
    T_p = np.array([[1, 0, px], [0, 1, py], [0, 0, 1]], dtype=float)
    R = np.array(
        [[math.cos(theta), -math.sin(theta), 0],
         [math.sin(theta), math.cos(theta), 0],
         [0, 0, 1]],
        dtype=float,
    )
    S = np.array([[sx, 0, 0], [0, sy, 0], [0, 0, 1]], dtype=float)
    T_a = np.array([[1, 0, -ax], [0, 1, -ay], [0, 0, 1]], dtype=float)
    m = T_p @ R @ S @ T_a
    return (m[0, 0], m[1, 0], m[0, 1], m[1, 1], m[0, 2], m[1, 2])


@dataclass
class Project:
    name: str = "Untitled"
    width: int = 750
    height: int = 750
    fps: int = 24
    frame_count: int = 48
    background: Tuple[int, int, int, int] = (0, 0, 0, 0)
    loop: bool = True
    layers: List[Layer] = field(default_factory=list)
    path: Optional[str] = None
    # Non-destructive editing record. ``original_image`` is the untouched PNG the
    # user first imported; ``history`` logs every AI operation (import, bg
    # removal, separation, each prompt) so a reopened project restores exactly.
    original_image: Optional[bytes] = None
    history: List[dict] = field(default_factory=list)

    def log_operation(self, kind: str, detail: str = "") -> None:
        self.history.append({"kind": kind, "detail": detail})

    def add_layer(self, layer: Layer, index: Optional[int] = None) -> Layer:
        if index is None:
            self.layers.append(layer)
        else:
            self.layers.insert(index, layer)
        return layer

    def remove_layer(self, layer_id: str) -> None:
        self.layers = [l for l in self.layers if l.layer_id != layer_id]

    def move_layer(self, layer_id: str, delta: int) -> None:
        idx = next((i for i, l in enumerate(self.layers) if l.layer_id == layer_id), None)
        if idx is None:
            return
        new = max(0, min(len(self.layers) - 1, idx + delta))
        self.layers.insert(new, self.layers.pop(idx))

    def compile_to_movie(self) -> Movie:
        """Bake every layer/track/keyframe into a concrete SVGA movie."""
        movie = Movie(
            width=self.width,
            height=self.height,
            fps=self.fps,
            frames=self.frame_count,
        )
        for layer in self.layers:
            if not layer.visible:
                continue
            w, h = layer.source_size

            def trs(f: int):
                return _affine_matrix(
                    layer.value(PROP_X, f),
                    layer.value(PROP_Y, f),
                    layer.value(PROP_ANCHOR_X, f),
                    layer.value(PROP_ANCHOR_Y, f),
                    layer.value(PROP_SCALE_X, f),
                    layer.value(PROP_SCALE_Y, f),
                    layer.value(PROP_ROTATION, f),
                )

            if layer.frame_images:
                # Flipbook: one sprite per source image, visible only on the
                # timeline frames that map to it.
                n = len(layer.frame_images)
                for i, img in enumerate(layer.frame_images):
                    key = f"{layer.layer_id}#{i}"
                    movie.add_image(key, img)
                    sprite = Sprite(image_key=key)
                    for f in range(self.frame_count):
                        disp = f if self.frame_count == n else min(
                            n - 1, int(round(f * n / max(1, self.frame_count)))
                        )
                        base = max(0.0, min(1.0, layer.value(PROP_OPACITY, f)))
                        alpha = base if disp == i else 0.0
                        sprite.frames.append(
                            Frame(alpha=alpha, transform=trs(f),
                                  layout=(0.0, 0.0, float(w), float(h)))
                        )
                    movie.add_sprite(sprite)
                continue

            key = layer.layer_id
            movie.add_image(key, layer.image_bytes)
            sprite = Sprite(image_key=key)
            for f in range(self.frame_count):
                alpha = max(0.0, min(1.0, layer.value(PROP_OPACITY, f)))
                sprite.frames.append(
                    Frame(alpha=alpha, transform=trs(f),
                          layout=(0.0, 0.0, float(w), float(h)))
                )
            movie.add_sprite(sprite)
        return movie
