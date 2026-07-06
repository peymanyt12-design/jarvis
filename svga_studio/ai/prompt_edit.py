"""Prompt-based *pixel* editing of a frame layer.

Where :mod:`svga_studio.ai.prompt_effects` adds animation/particles, this module
changes the artwork itself from a natural-language instruction such as
``"make the frame gold"`` or ``"turn the blue glow into purple"``.

Two paths, mirroring the rest of the app:

* **Generative** — if ``GEMINI_API_KEY`` is set, the layer image + instruction are
  sent to Google's image model (``gemini-2.5-flash-image``), which returns an
  edited PNG. This handles open-ended restyles ("cyberpunk", "replace flowers
  with flames", "add butterflies").
* **Deterministic** — a no-network fallback that performs real HSV recolouring:
  hue-replace ("blue -> purple") or tint ("make it gold"), preserving luminance,
  transparency and anti-aliasing.

Editing is non-destructive: the layer's pristine pixels are preserved so the
edit can always be reverted.
"""
from __future__ import annotations

import base64
import io
import json
import os
import urllib.error
import urllib.request
from typing import Optional, Tuple

import cv2
import numpy as np
from PIL import Image

from svga_studio.ai.prompt_effects import COLOR_WORDS, _normalise
from svga_studio.core.model import Layer

RGB = Tuple[int, int, int]

# Words that indicate the user wants to *replace* one colour with another.
_FROM_TO = ["into", "to", "with", "olsun", "yap", "cevir", "donustur", "->"]


def _rgb_to_hue_sat(rgb: RGB) -> Tuple[float, float]:
    px = np.array([[list(rgb)]], np.uint8)
    hsv = cv2.cvtColor(px, cv2.COLOR_RGB2HSV)[0, 0]
    return float(hsv[0]), float(hsv[1])


def _find_colors(text: str) -> list[RGB]:
    """Colours in prompt order (deduplicated), for from->to recolouring."""
    hits: list[Tuple[int, RGB]] = []
    for word, rgb in COLOR_WORDS.items():
        idx = text.find(word)
        if idx >= 0:
            hits.append((idx, rgb))
    hits.sort(key=lambda t: t[0])
    out: list[RGB] = []
    for _, rgb in hits:
        if rgb not in out:
            out.append(rgb)
    return out


def _to_png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.convert("RGBA").save(buf, "PNG")
    return buf.getvalue()


# --------------------------------------------------------------- deterministic
def tint_to(img: Image.Image, rgb: RGB, strength: float = 0.85) -> Image.Image:
    """Recolour all opaque pixels toward ``rgb`` while keeping their luminance."""
    arr = np.asarray(img.convert("RGBA"))
    rgb_ch = arr[..., :3]
    alpha = arr[..., 3]
    hsv = cv2.cvtColor(rgb_ch, cv2.COLOR_RGB2HSV).astype(np.float32)
    th, ts = _rgb_to_hue_sat(rgb)
    opaque = alpha > 16
    hsv[..., 0][opaque] = th
    hsv[..., 1][opaque] = np.clip(
        hsv[..., 1][opaque] * (1 - strength) + ts * strength, 0, 255
    )
    out_rgb = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)
    out = arr.copy()
    out[..., :3] = out_rgb
    return Image.fromarray(out, "RGBA")


def replace_hue(img: Image.Image, src: RGB, dst: RGB, tol: float = 22.0) -> Image.Image:
    """Replace pixels near ``src`` hue with ``dst`` hue (e.g. blue glow -> purple)."""
    arr = np.asarray(img.convert("RGBA"))
    alpha = arr[..., 3]
    hsv = cv2.cvtColor(arr[..., :3], cv2.COLOR_RGB2HSV).astype(np.float32)
    sh, _ = _rgb_to_hue_sat(src)
    dh, ds = _rgb_to_hue_sat(dst)
    hue = hsv[..., 0]
    dist = np.minimum(np.abs(hue - sh), 180.0 - np.abs(hue - sh))
    mask = (dist < tol) & (hsv[..., 1] > 40) & (alpha > 16)
    hsv[..., 0][mask] = dh
    hsv[..., 1][mask] = np.clip(np.maximum(hsv[..., 1][mask], ds * 0.6), 0, 255)
    out_rgb = cv2.cvtColor(hsv.astype(np.uint8), cv2.COLOR_HSV2RGB)
    out = arr.copy()
    out[..., :3] = out_rgb
    return Image.fromarray(out, "RGBA")


def deterministic_edit(img: Image.Image, prompt: str) -> Optional[Tuple[Image.Image, str]]:
    """Offline recolour edit. Returns ``(image, log)`` or ``None`` if no match."""
    text = _normalise(prompt)
    colors = _find_colors(text)
    if not colors:
        return None
    wants_replace = any(w in text for w in _FROM_TO) and len(colors) >= 2
    if wants_replace:
        src, dst = colors[0], colors[1]
        return replace_hue(img, src, dst), f"recolor {src} -> {dst}"
    return tint_to(img, colors[-1]), f"tint -> {colors[-1]}"


# ------------------------------------------------------------------ generative
_EDIT_SYSTEM = (
    "You are an image editor for transparent voice-chat avatar frames. Apply the "
    "user's requested change to the supplied PNG. Preserve the existing "
    "transparency/alpha and the central avatar hole. Keep the overall composition "
    "and framing; only change what the user asked. Return a single edited PNG."
)


def gemini_image_edit(
    img: Image.Image, prompt: str, *, timeout: float = 60.0
) -> Optional[Image.Image]:
    api_key = os.environ.get("GEMINI_API_KEY")
    if not api_key:
        return None
    model = os.environ.get("SVGA_GEMINI_IMAGE_MODEL", "gemini-2.5-flash-image")
    url = (
        f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        f"?key={api_key}"
    )
    body = json.dumps({
        "contents": [{
            "role": "user",
            "parts": [
                {"text": f"{_EDIT_SYSTEM}\n\nEdit request: {prompt}"},
                {"inlineData": {
                    "mimeType": "image/png",
                    "data": base64.b64encode(_to_png(img)).decode("ascii"),
                }},
            ],
        }],
        "generationConfig": {"responseModalities": ["IMAGE"], "temperature": 0.4},
    }).encode()
    req = urllib.request.Request(
        url, data=body, headers={"Content-Type": "application/json"}
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            payload = json.loads(resp.read())
        parts = payload["candidates"][0]["content"]["parts"]
    except (urllib.error.URLError, KeyError, IndexError, ValueError, TimeoutError, OSError):
        return None
    for part in parts:
        inline = part.get("inlineData") or part.get("inline_data")
        if inline and inline.get("data"):
            try:
                raw = base64.b64decode(inline["data"])
                return Image.open(io.BytesIO(raw)).convert("RGBA")
            except (ValueError, OSError):
                return None
    return None


# ----------------------------------------------------------------------- apply
def edit_layer(layer: Layer, prompt: str, *, prefer_generative: bool = True) -> str:
    """Apply a prompt edit to ``layer`` in place (non-destructive). Returns a log.

    Returns an empty string if nothing could be applied (caller may then route
    the prompt to :mod:`prompt_effects` to add animation/particles instead).
    """
    img = Image.open(io.BytesIO(layer.image_bytes)).convert("RGBA")
    edited: Optional[Image.Image] = None
    source = ""

    if prefer_generative:
        edited = gemini_image_edit(img, prompt)
        if edited is not None:
            source = "gemini-image"

    if edited is None:
        det = deterministic_edit(img, prompt)
        if det is not None:
            edited, log = det
            source = f"recolor ({log})"

    if edited is None:
        return ""

    if edited.size != img.size:
        edited = edited.resize(img.size, Image.LANCZOS)

    layer.preserve_original()
    layer.image_bytes = _to_png(edited)
    layer.source_size = edited.size
    return source


def revert_layer(layer: Layer) -> bool:
    """Restore a layer's pristine pixels, if an edit was applied. Returns success."""
    if layer.original_image_bytes is None:
        return False
    layer.image_bytes = layer.original_image_bytes
    from PIL import Image as _Image
    layer.source_size = _Image.open(io.BytesIO(layer.image_bytes)).size
    layer.original_image_bytes = None
    return True
