"""Keyframe interpolation and easing functions."""
from __future__ import annotations

import math
from typing import Callable, Dict

EASINGS: Dict[str, Callable[[float], float]] = {}


def _register(name: str) -> Callable[[Callable[[float], float]], Callable[[float], float]]:
    def deco(fn: Callable[[float], float]) -> Callable[[float], float]:
        EASINGS[name] = fn
        return fn

    return deco


@_register("linear")
def linear(t: float) -> float:
    return t


@_register("ease_in")
def ease_in(t: float) -> float:
    return t * t


@_register("ease_out")
def ease_out(t: float) -> float:
    return 1.0 - (1.0 - t) * (1.0 - t)


@_register("ease_in_out")
def ease_in_out(t: float) -> float:
    return 2 * t * t if t < 0.5 else 1.0 - pow(-2 * t + 2, 2) / 2


@_register("bounce")
def bounce(t: float) -> float:
    n1, d1 = 7.5625, 2.75
    if t < 1 / d1:
        return n1 * t * t
    if t < 2 / d1:
        t -= 1.5 / d1
        return n1 * t * t + 0.75
    if t < 2.5 / d1:
        t -= 2.25 / d1
        return n1 * t * t + 0.9375
    t -= 2.625 / d1
    return n1 * t * t + 0.984375


@_register("elastic")
def elastic(t: float) -> float:
    if t in (0.0, 1.0):
        return t
    c4 = (2 * math.pi) / 3
    return pow(2, -10 * t) * math.sin((t * 10 - 0.75) * c4) + 1


def cubic_bezier(t: float, p1x: float, p1y: float, p2x: float, p2y: float) -> float:
    """Evaluate a CSS-style cubic bezier easing at parameter ``t`` in [0, 1]."""

    def sample_curve_x(u: float) -> float:
        return 3 * (1 - u) ** 2 * u * p1x + 3 * (1 - u) * u ** 2 * p2x + u ** 3

    def sample_curve_y(u: float) -> float:
        return 3 * (1 - u) ** 2 * u * p1y + 3 * (1 - u) * u ** 2 * p2y + u ** 3

    lo, hi = 0.0, 1.0
    u = t
    for _ in range(24):
        x = sample_curve_x(u)
        if abs(x - t) < 1e-5:
            break
        if x < t:
            lo = u
        else:
            hi = u
        u = (lo + hi) / 2
    return sample_curve_y(u)


def apply_easing(name: str, t: float) -> float:
    fn = EASINGS.get(name, linear)
    return fn(max(0.0, min(1.0, t)))
