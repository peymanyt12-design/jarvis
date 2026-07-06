"""Automatic layer separation for flat images.

This is a computer-vision heuristic pipeline (OpenCV + NumPy), not a black-box
neural net, so it is deterministic, inspectable and dependency-light. It splits
a flat artwork into editable, transparent sub-layers:

    background, glow, frame, foreground, particles, text, decorations

Each returned layer is a full-canvas RGBA image containing only that component's
pixels, ready to be added to the timeline and animated independently.
"""
from __future__ import annotations

import io
from typing import Dict, List, Optional

import cv2
import numpy as np
from PIL import Image

from svga_studio.core.model import Layer

LAYER_ORDER = [
    "background",
    "glow",
    "frame",
    "decorations",
    "foreground",
    "particles",
    "text",
    "logo",
]


def _to_rgba(img: Image.Image) -> np.ndarray:
    return np.asarray(img.convert("RGBA")).astype(np.uint8)


def _layer_from_mask(name: str, rgba: np.ndarray, mask: np.ndarray) -> Layer:
    out = rgba.copy()
    out[..., 3] = np.where(mask > 0, rgba[..., 3], 0)
    pil = Image.fromarray(out, "RGBA")
    buf = io.BytesIO()
    pil.save(buf, "PNG")
    layer = Layer(name=name, image_bytes=buf.getvalue(), source_size=pil.size, role=name)
    layer.tracks["anchor_x"].default = pil.size[0] / 2.0
    layer.tracks["anchor_y"].default = pil.size[1] / 2.0
    return layer


def detect_inner_hole(image: Image.Image) -> Optional[dict]:
    """Detect a transparent/enclosed avatar hole around the image centre.

    Returns ``{"cx","cy","radius","bbox"}`` (all pixel units) or ``None`` when
    the centre is opaque (no hole).
    """
    rgba = _to_rgba(image)
    h, w = rgba.shape[:2]
    alpha = rgba[..., 3]
    subject = alpha > 16
    non_subject = (~subject).astype(np.uint8)

    cx0, cy0 = w // 2, h // 2
    if subject[cy0, cx0]:
        return None  # centre is painted -> no hole
    # Flood the centre-connected transparent region.
    mask = np.zeros((h + 2, w + 2), np.uint8)
    cv2.floodFill(non_subject.copy(), mask, (cx0, cy0), 0, 0, 0, 4 | (255 << 8) | cv2.FLOODFILL_MASK_ONLY)
    hole = mask[1:-1, 1:-1] > 0
    # Reject if it leaks to the border (that's background, not an enclosed hole).
    if hole[0, :].any() or hole[-1, :].any() or hole[:, 0].any() or hole[:, -1].any():
        return None
    ys, xs = np.where(hole)
    if xs.size == 0:
        return None
    x0, x1, y0, y1 = int(xs.min()), int(xs.max()), int(ys.min()), int(ys.max())
    dist = cv2.distanceTransform(hole.astype(np.uint8), cv2.DIST_L2, 5)
    radius = float(dist.max())
    return {
        "cx": float(xs.mean()),
        "cy": float(ys.mean()),
        "radius": radius,
        "bbox": (x0, y0, x1 - x0 + 1, y1 - y0 + 1),
    }


def analyze_frame(image: Image.Image) -> dict:
    """Structured detection report for an imported frame (no pixel layers)."""
    rgba = _to_rgba(image)
    alpha = rgba[..., 3]
    opaque = alpha > 16
    layers = separate(image)
    return {
        "size": image.size,
        "has_background": opaque.mean() > 0.98 or (~opaque).mean() > 0.02,
        "transparent_ratio": float((alpha < 16).mean()),
        "inner_hole": detect_inner_hole(image),
        "detected_layers": [ly.role or ly.name for ly in layers],
    }


def separate(image: Image.Image, min_particle: int = 4, max_particle: int = 400) -> List[Layer]:
    rgba = _to_rgba(image)
    h, w = rgba.shape[:2]
    rgb = rgba[..., :3]
    alpha = rgba[..., 3]
    opaque = alpha > 16

    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    lum = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    sat = hsv[..., 1]

    masks: Dict[str, np.ndarray] = {}

    # --- Background: transparent regions, or (if fully opaque) the border-
    # connected dominant colour region.
    if opaque.mean() < 0.98:
        masks["background"] = (~opaque).astype(np.uint8) * 255
        subject = opaque
    else:
        border = np.zeros((h, w), np.uint8)
        border[0:2, :] = border[-2:, :] = border[:, 0:2] = border[:, -2:] = 1
        seed_color = rgb[border.astype(bool)].reshape(-1, 3).mean(axis=0)
        dist = np.linalg.norm(rgb.astype(np.float32) - seed_color, axis=2)
        bg = (dist < 40).astype(np.uint8)
        bg = cv2.morphologyEx(bg, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        masks["background"] = bg * 255
        subject = (bg == 0) & opaque

    # --- Glow: bright, low-saturation bloom that is part of the subject.
    glow = ((lum > 200) & (sat < 60)).astype(np.uint8)
    glow = cv2.GaussianBlur(glow * 255, (0, 0), 3)
    masks["glow"] = ((glow > 40) & opaque).astype(np.uint8) * 255

    # --- Frame: decorative ring near the border of the subject.
    yy, xx = np.mgrid[0:h, 0:w]
    cx, cy = w / 2.0, h / 2.0
    radius = np.sqrt((xx - cx) ** 2 + (yy - cy) ** 2)
    rmax = radius.max()
    frame_ring = (radius > 0.68 * rmax)
    masks["frame"] = (frame_ring & subject).astype(np.uint8) * 255

    # --- Particles: small, bright, isolated connected components.
    bright = ((lum > 180) & subject).astype(np.uint8)
    num, labels, stats, _ = cv2.connectedComponentsWithStats(bright, connectivity=8)
    particles = np.zeros((h, w), np.uint8)
    for i in range(1, num):
        area = stats[i, cv2.CC_STAT_AREA]
        if min_particle <= area <= max_particle:
            particles[labels == i] = 255
    masks["particles"] = particles

    # --- Text: MSER regions with text-like aspect/size.
    text = np.zeros((h, w), np.uint8)
    try:
        mser = cv2.MSER_create()
        mser.setMinArea(30)
        mser.setMaxArea(int(0.05 * h * w))
        regions, _ = mser.detectRegions(lum)
        for region in regions:
            x, y, rw, rh = cv2.boundingRect(region.reshape(-1, 1, 2))
            ar = rw / max(1, rh)
            if 0.1 < ar < 10 and rh < h * 0.3:
                cv2.fillPoly(text, [cv2.convexHull(region.reshape(-1, 1, 2))], 255)
    except Exception:
        pass
    masks["text"] = (text & (subject.astype(np.uint8) * 255)).astype(np.uint8)

    # --- Logo: colourful, medium-sized components off the decorative ring
    # (e.g. a brand mark or emblem placed on the frame).
    colourful = ((sat > 90) & subject & (~frame_ring)).astype(np.uint8)
    num_l, labels_l, stats_l, _ = cv2.connectedComponentsWithStats(colourful, connectivity=8)
    logo = np.zeros((h, w), np.uint8)
    lo_area, hi_area = max_particle, int(0.05 * h * w)
    for i in range(1, num_l):
        if lo_area <= stats_l[i, cv2.CC_STAT_AREA] <= hi_area:
            logo[labels_l == i] = 255
    masks["logo"] = logo

    # --- Foreground: subject minus everything already claimed.
    claimed = np.zeros((h, w), bool)
    for name in ("glow", "frame", "particles", "text", "logo"):
        claimed |= masks[name] > 0
    foreground = subject & (~claimed)
    foreground = cv2.morphologyEx(
        foreground.astype(np.uint8), cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8)
    )
    masks["foreground"] = foreground * 255

    # --- Decorations: mid-size non-foreground subject bits.
    decorations = subject & (~claimed) & (foreground == 0)
    masks["decorations"] = decorations.astype(np.uint8) * 255

    layers: List[Layer] = []
    for name in LAYER_ORDER:
        mask = masks.get(name)
        if mask is None or mask.max() == 0:
            continue
        layers.append(_layer_from_mask(name, rgba, mask))
    return layers
