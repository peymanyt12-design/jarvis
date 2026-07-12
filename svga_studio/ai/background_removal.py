"""Automatic background removal for a single flat frame.

Deterministic OpenCV pipeline (no network, no model download), consistent with
the rest of this app's "AI". It removes a solid or smoothly-graded background
while preserving the qualities the brief calls out:

* **glow / bloom** — bright, low-saturation halo pixels near the subject are kept
  (partially transparent) instead of being cut away,
* **soft shadows** and **anti-aliased edges** — the cut mask is feathered so edge
  pixels keep fractional alpha rather than a hard 1-bit stair-step,
* **fine detail** — a GrabCut refinement recovers thin structures that a plain
  colour flood-fill would drop.

If the image already carries meaningful transparency it is treated as
already-cut-out and returned unchanged.
"""
from __future__ import annotations

import cv2
import numpy as np
from PIL import Image


def has_transparency(image: Image.Image, threshold: float = 0.02) -> bool:
    """True if a non-trivial fraction of pixels are already transparent."""
    if image.mode != "RGBA":
        return False
    alpha = np.asarray(image)[..., 3]
    return float((alpha < 250).mean()) > threshold


def _border_background_mask(rgb: np.ndarray, tolerance: int) -> np.ndarray:
    """Flood-fill from the four corners to find the border-connected background.

    Uses a floating (neighbour-relative) range so smooth gradients are followed.
    """
    h, w = rgb.shape[:2]
    filled = np.zeros((h, w), bool)
    flags = 4 | cv2.FLOODFILL_MASK_ONLY | (255 << 8)
    lo = (tolerance,) * 3
    up = (tolerance,) * 3
    for seed in ((0, 0), (w - 1, 0), (0, h - 1), (w - 1, h - 1),
                 (w // 2, 0), (w // 2, h - 1), (0, h // 2), (w - 1, h // 2)):
        mask = np.zeros((h + 2, w + 2), np.uint8)
        cv2.floodFill(rgb.copy(), mask, seed, 0, lo, up, flags)
        filled |= mask[1:-1, 1:-1] > 0
    return filled


def remove_background(
    image: Image.Image,
    *,
    tolerance: int = 22,
    feather: float = 1.2,
    force: bool = False,
) -> Image.Image:
    """Return an RGBA copy with the background made transparent.

    ``force`` re-runs removal even if the image already has transparency.
    """
    if not force and has_transparency(image):
        return image.convert("RGBA")

    rgba = np.asarray(image.convert("RGBA")).astype(np.uint8)
    h, w = rgba.shape[:2]
    rgb = np.ascontiguousarray(rgba[..., :3])

    bg = _border_background_mask(rgb, tolerance)
    if not bg.any():
        return image.convert("RGBA")

    # Refine with GrabCut: border-connected -> probable/definite background,
    # everything else -> probable foreground. Recovers thin detail and edges.
    gc = np.full((h, w), cv2.GC_PR_FGD, np.uint8)
    gc[bg] = cv2.GC_PR_BGD
    ring = np.zeros((h, w), bool)
    ring[0, :] = ring[-1, :] = ring[:, 0] = ring[:, -1] = True
    gc[bg & ring] = cv2.GC_BGD
    try:
        bgd = np.zeros((1, 65), np.float64)
        fgd = np.zeros((1, 65), np.float64)
        cv2.grabCut(rgb, gc, None, bgd, fgd, 3, cv2.GC_INIT_WITH_MASK)
        fg = (gc == cv2.GC_FGD) | (gc == cv2.GC_PR_FGD)
    except cv2.error:
        fg = ~bg

    # Clean up specks, then feather to keep anti-aliased edges.
    fg_u8 = cv2.morphologyEx(fg.astype(np.uint8), cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    fg_u8 = cv2.morphologyEx(fg_u8, cv2.MORPH_CLOSE, np.ones((3, 3), np.uint8))
    alpha = cv2.GaussianBlur(fg_u8.astype(np.float32), (0, 0), feather)

    # Preserve glow: bright low-saturation bloom near the subject stays visible.
    hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)
    lum = cv2.cvtColor(rgb, cv2.COLOR_RGB2GRAY)
    near = cv2.dilate(fg_u8, np.ones((9, 9), np.uint8)) > 0
    glow = (lum > 205) & (hsv[..., 1] < 60) & near
    alpha = np.maximum(alpha, glow.astype(np.float32) * 0.65)

    out_alpha = np.clip(alpha * 255.0, 0, 255).astype(np.uint8)
    out = rgba.copy()
    out[..., 3] = np.minimum(rgba[..., 3], out_alpha)
    return Image.fromarray(out, "RGBA")
