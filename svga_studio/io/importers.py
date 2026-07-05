"""Media importers.

Every importer converts a source file into one or more :class:`Layer` objects
holding real PNG bitmap data, ready to be placed on the timeline.

Supported: PNG / transparent PNG / JPG, PSD, GIF, APNG, WebP (static &
animated), MP4 / MOV / WebM video, image sequences (a folder or list of files),
and existing SVGA files (v1 & v2).
"""
from __future__ import annotations

import io
import os
from typing import List, Optional, Sequence, Tuple

import numpy as np
from PIL import Image, ImageSequence

from svga_studio.core.model import Layer, Project
from svga_studio.core.svga.decoder import read_movie

STATIC_EXTS = {".png", ".jpg", ".jpeg", ".bmp", ".tga"}
ANIM_EXTS = {".gif", ".apng", ".webp"}
VIDEO_EXTS = {".mp4", ".mov", ".webm", ".mkv", ".avi", ".m4v"}
PSD_EXTS = {".psd"}
SVGA_EXTS = {".svga"}


def _pil_to_png_bytes(img: Image.Image) -> bytes:
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _layer_from_pil(name: str, img: Image.Image) -> Layer:
    if img.mode != "RGBA":
        img = img.convert("RGBA")
    return Layer(name=name, image_bytes=_pil_to_png_bytes(img), source_size=img.size)


def import_static_image(path: str) -> Layer:
    img = Image.open(path)
    return _layer_from_pil(os.path.splitext(os.path.basename(path))[0], img)


def _extract_pil_frames(img: Image.Image) -> Tuple[List[Image.Image], float]:
    frames: List[Image.Image] = []
    durations: List[float] = []
    for frame in ImageSequence.Iterator(img):
        frames.append(frame.convert("RGBA").copy())
        durations.append(frame.info.get("duration", 0) or 0)
    avg = np.mean([d for d in durations if d > 0]) if any(durations) else 0
    fps = 1000.0 / avg if avg else 24.0
    return frames, float(fps)


def import_animation(path: str) -> Tuple[Layer, float, int]:
    """Import an animated GIF / APNG / animated WebP as a flipbook layer.

    Returns ``(layer, fps, frame_count)``.
    """
    img = Image.open(path)
    frames, fps = _extract_pil_frames(img)
    if not frames:
        return import_static_image(path), 24.0, 1
    name = os.path.splitext(os.path.basename(path))[0]
    layer = Layer(
        name=name,
        image_bytes=_pil_to_png_bytes(frames[0]),
        source_size=frames[0].size,
        frame_images=[_pil_to_png_bytes(f) for f in frames],
    )
    return layer, fps, len(frames)


def import_video(path: str, max_frames: int = 300) -> Tuple[Layer, float, int]:
    """Import an MP4 / MOV / WebM video as a flipbook layer using OpenCV."""
    import cv2  # local import: heavy, only needed for video

    cap = cv2.VideoCapture(path)
    if not cap.isOpened():
        raise ValueError(f"Could not open video: {path}")
    fps = cap.get(cv2.CAP_PROP_FPS) or 24.0
    frames: List[bytes] = []
    size: Optional[Tuple[int, int]] = None
    while len(frames) < max_frames:
        ok, bgr = cap.read()
        if not ok:
            break
        rgb = cv2.cvtColor(bgr, cv2.COLOR_BGR2RGBA)
        pil = Image.fromarray(rgb, "RGBA")
        size = pil.size
        frames.append(_pil_to_png_bytes(pil))
    cap.release()
    if not frames:
        raise ValueError(f"No frames decoded from video: {path}")
    name = os.path.splitext(os.path.basename(path))[0]
    layer = Layer(
        name=name,
        image_bytes=frames[0],
        source_size=size or (0, 0),
        frame_images=frames,
    )
    return layer, float(fps), len(frames)


def import_image_sequence(paths: Sequence[str], fps: float = 24.0) -> Tuple[Layer, float, int]:
    """Import an ordered list of image files as a single flipbook layer."""
    ordered = sorted(paths)
    frames = [Image.open(p).convert("RGBA") for p in ordered]
    if not frames:
        raise ValueError("Empty image sequence")
    layer = Layer(
        name="sequence",
        image_bytes=_pil_to_png_bytes(frames[0]),
        source_size=frames[0].size,
        frame_images=[_pil_to_png_bytes(f) for f in frames],
    )
    return layer, fps, len(frames)


def import_psd(path: str) -> List[Layer]:
    """Import a PSD, preserving each visible raster layer as an editable layer."""
    try:
        from psd_tools import PSDImage
    except ImportError as exc:  # pragma: no cover - optional dependency
        raise ImportError(
            "Importing PSD files requires 'psd-tools' (pip install psd-tools)."
        ) from exc

    psd = PSDImage.open(path)
    layers: List[Layer] = []
    for psd_layer in psd:
        if not psd_layer.is_visible():
            continue
        pil = psd_layer.composite()
        if pil is None:
            continue
        layer = _layer_from_pil(psd_layer.name or "layer", pil.convert("RGBA"))
        # Preserve the layer's canvas offset.
        try:
            x, y = psd_layer.offset
            layer.tracks["x"].default = float(x)
            layer.tracks["y"].default = float(y)
        except Exception:
            pass
        layers.append(layer)
    if not layers:  # fall back to a flattened composite
        layers.append(_layer_from_pil(os.path.basename(path), psd.composite().convert("RGBA")))
    return layers


def import_svga(path: str) -> Project:
    """Import an existing SVGA (v1 or v2) into an editable :class:`Project`."""
    movie = read_movie(path)
    project = Project(
        name=os.path.splitext(os.path.basename(path))[0],
        width=int(movie.width) or 750,
        height=int(movie.height) or 750,
        fps=movie.fps or 24,
        frame_count=movie.frames or max((len(s.frames) for s in movie.sprites), default=1),
    )
    for i, sprite in enumerate(movie.sprites):
        data = movie.images.get(sprite.image_key)
        if not data:
            continue
        img = Image.open(io.BytesIO(data)).convert("RGBA")
        layer = Layer(
            name=sprite.image_key or f"sprite{i}",
            image_bytes=data,
            source_size=img.size,
        )
        # Anchor at origin so imported transforms map 1:1.
        layer.tracks["anchor_x"].default = 0.0
        layer.tracks["anchor_y"].default = 0.0
        _bake_sprite_tracks(layer, sprite)
        project.add_layer(layer)
    return project


def _bake_sprite_tracks(layer: Layer, sprite) -> None:
    """Recover x/y/scale/rotation/opacity keyframes from raw SVGA frames."""
    import math

    from svga_studio.core.model import (
        PROP_OPACITY,
        PROP_ROTATION,
        PROP_SCALE_X,
        PROP_SCALE_Y,
        PROP_X,
        PROP_Y,
    )

    for f, frame in enumerate(sprite.frames):
        a, b, c, d, tx, ty = frame.transform
        sx = math.hypot(a, b)
        sy = math.hypot(c, d)
        rot = math.degrees(math.atan2(b, a))
        layer.tracks[PROP_X].set_key(f, tx)
        layer.tracks[PROP_Y].set_key(f, ty)
        layer.tracks[PROP_SCALE_X].set_key(f, sx or 1.0)
        layer.tracks[PROP_SCALE_Y].set_key(f, sy or 1.0)
        layer.tracks[PROP_ROTATION].set_key(f, rot)
        layer.tracks[PROP_OPACITY].set_key(f, frame.alpha)


def import_path(path: str):
    """Dispatch on file extension. Returns a Layer, (Layer, fps, count) or Project."""
    ext = os.path.splitext(path)[1].lower()
    if ext in SVGA_EXTS:
        return import_svga(path)
    if ext in PSD_EXTS:
        return import_psd(path)
    if ext in VIDEO_EXTS:
        return import_video(path)
    if ext in ANIM_EXTS:
        # WebP/GIF may be static; detect animation.
        img = Image.open(path)
        if getattr(img, "n_frames", 1) > 1:
            return import_animation(path)
        return import_static_image(path)
    if ext in STATIC_EXTS:
        return import_static_image(path)
    # Unknown: let PIL try.
    return import_static_image(path)
