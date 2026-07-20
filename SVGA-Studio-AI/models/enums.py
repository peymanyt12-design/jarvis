"""Enumerations shared across the model and UI layers."""
from __future__ import annotations

from enum import Enum


class LayerType(str, Enum):
    IMAGE = "image"
    GROUP = "group"
    TEXT = "text"
    EFFECT = "effect"
    PARTICLE = "particle"


class PropertyKind(str, Enum):
    X = "x"
    Y = "y"
    SCALE_X = "scale_x"
    SCALE_Y = "scale_y"
    ROTATION = "rotation"
    OPACITY = "opacity"


class Tool(str, Enum):
    SELECT = "select"
    MOVE = "move"
    ROTATE = "rotate"
    SCALE = "scale"
    HAND = "hand"


class ExportFormat(str, Enum):
    SVGA = "svga"
    PNG_SEQUENCE = "png_sequence"
    GIF = "gif"
    MP4 = "mp4"
    JSON = "json"


class Easing(str, Enum):
    LINEAR = "linear"
    EASE_IN = "ease_in"
    EASE_OUT = "ease_out"
    EASE_IN_OUT = "ease_in_out"
    BEZIER = "bezier"
