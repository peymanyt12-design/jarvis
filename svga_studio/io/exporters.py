"""Exporters: SVGA v2, PNG sequence, GIF, MP4, WebM.

Every raster exporter renders through the same :class:`MovieRenderer` used by
the live preview, and the SVGA exporter goes through the verified real encoder,
so exports always match the preview and are genuine SVGA v2 files.
"""
from __future__ import annotations

import os
from typing import Callable, List, Optional, Tuple

import numpy as np
from PIL import Image

from svga_studio.core.model import Project
from svga_studio.core.svga.encoder import write_svga
from svga_studio.render.renderer import MovieRenderer

ProgressCb = Optional[Callable[[int, int], None]]


def _render_frames(
    project: Project,
    background: Optional[Tuple[int, int, int, int]],
    progress: ProgressCb = None,
) -> List[Image.Image]:
    movie = project.compile_to_movie()
    renderer = MovieRenderer(movie)
    total = renderer.frame_count
    frames = []
    for i in range(total):
        frames.append(renderer.render_frame(i, background=background))
        if progress:
            progress(i + 1, total)
    return frames


def export_svga(project: Project, path: str) -> str:
    """Export a real, official-player-compatible ``.svga`` v2 file."""
    movie = project.compile_to_movie()
    write_svga(movie, path)
    return path


def export_png_sequence(project: Project, out_dir: str, progress: ProgressCb = None) -> List[str]:
    os.makedirs(out_dir, exist_ok=True)
    frames = _render_frames(project, background=(0, 0, 0, 0), progress=progress)
    paths = []
    for i, frame in enumerate(frames):
        p = os.path.join(out_dir, f"frame_{i:04d}.png")
        frame.save(p)
        paths.append(p)
    return paths


def export_gif(project: Project, path: str, progress: ProgressCb = None) -> str:
    frames = _render_frames(project, background=(0, 0, 0, 0), progress=progress)
    if not frames:
        raise ValueError("Nothing to export")
    duration = int(1000 / max(1, project.fps))
    # Quantize with transparency preserved.
    conv = [f.convert("RGBA") for f in frames]
    conv[0].save(
        path,
        save_all=True,
        append_images=conv[1:],
        duration=duration,
        loop=0 if project.loop else 1,
        disposal=2,
        transparency=0,
    )
    return path


def _write_video(
    project: Project,
    path: str,
    codec: str,
    background: Tuple[int, int, int, int],
    progress: ProgressCb = None,
) -> str:
    import imageio.v2 as imageio

    frames = _render_frames(project, background=background, progress=progress)
    if not frames:
        raise ValueError("Nothing to export")
    writer = imageio.get_writer(
        path, fps=project.fps, codec=codec, macro_block_size=None, quality=8
    )
    try:
        for f in frames:
            writer.append_data(np.asarray(f.convert("RGB")))
    finally:
        writer.close()
    return path


def export_mp4(project: Project, path: str, progress: ProgressCb = None,
               background: Tuple[int, int, int, int] = (0, 0, 0, 255)) -> str:
    return _write_video(project, path, "libx264", background, progress)


def export_webm(project: Project, path: str, progress: ProgressCb = None,
                background: Tuple[int, int, int, int] = (0, 0, 0, 255)) -> str:
    return _write_video(project, path, "libvpx-vp9", background, progress)
