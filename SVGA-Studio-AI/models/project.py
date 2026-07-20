"""Pure data models for a project (the "M" in MVC).

These classes hold state only — no Qt, no I/O, no business logic — so they can be
serialised, unit-tested and reused by any layer of the application.
"""
from __future__ import annotations

import itertools
from dataclasses import dataclass, field

from models.enums import Easing, LayerType, PropertyKind

_layer_ids = itertools.count(1)


@dataclass
class Keyframe:
    frame: int
    value: float
    easing: Easing = Easing.LINEAR
    bezier: tuple[float, float, float, float] | None = None


@dataclass
class Track:
    """An animatable property with an ordered list of keyframes."""

    kind: PropertyKind
    default: float = 0.0
    keyframes: list[Keyframe] = field(default_factory=list)

    def set_key(self, frame: int, value: float, easing: Easing = Easing.LINEAR) -> Keyframe:
        for kf in self.keyframes:
            if kf.frame == frame:
                kf.value, kf.easing = value, easing
                return kf
        kf = Keyframe(frame, value, easing)
        self.keyframes.append(kf)
        self.keyframes.sort(key=lambda k: k.frame)
        return kf


def _default_tracks() -> dict[PropertyKind, Track]:
    tracks = {k: Track(k) for k in PropertyKind}
    tracks[PropertyKind.SCALE_X].default = 1.0
    tracks[PropertyKind.SCALE_Y].default = 1.0
    tracks[PropertyKind.OPACITY].default = 1.0
    return tracks


@dataclass
class Layer:
    name: str
    layer_type: LayerType = LayerType.IMAGE
    layer_id: int = field(default_factory=lambda: next(_layer_ids))
    visible: bool = True
    locked: bool = False
    source_path: str | None = None
    tracks: dict[PropertyKind, Track] = field(default_factory=_default_tracks)


@dataclass
class Project:
    name: str = "Untitled"
    width: int = 750
    height: int = 750
    fps: int = 24
    frame_count: int = 48
    loop: bool = True
    layers: list[Layer] = field(default_factory=list)
    path: str | None = None
    dirty: bool = False

    def add_layer(self, layer: Layer, index: int | None = None) -> Layer:
        if index is None:
            self.layers.append(layer)
        else:
            self.layers.insert(index, layer)
        self.dirty = True
        return layer

    def remove_layer(self, layer: Layer) -> None:
        if layer in self.layers:
            self.layers.remove(layer)
            self.dirty = True

    def index_of(self, layer: Layer) -> int:
        return self.layers.index(layer)
