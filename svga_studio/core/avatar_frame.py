"""Fixed-geometry avatar frame helpers.

Voice-chat avatar frames use a fixed 300x300 outer canvas with a 152x152
transparent avatar hole dead-centre. These helpers create such a project and
normalise an imported frame image to that geometry so everything stays aligned.
"""
from __future__ import annotations

from PIL import Image

from svga_studio.core.model import AVATAR_FRAME_SIZE, AVATAR_HOLE_SIZE, Project


def new_avatar_frame_project(name: str = "Avatar Frame") -> Project:
    """A blank project sized for a 300x300 avatar frame with transparent bg."""
    return Project(
        name=name,
        width=AVATAR_FRAME_SIZE,
        height=AVATAR_FRAME_SIZE,
        fps=24,
        frame_count=48,
        background=(0, 0, 0, 0),
        loop=True,
    )


def hole_rect(size: int = AVATAR_FRAME_SIZE, hole: int = AVATAR_HOLE_SIZE):
    """Return the centred (x, y, w, h) of the avatar hole on a size x size canvas."""
    off = (size - hole) // 2
    return (off, off, hole, hole)


def fit_to_frame(image: Image.Image, size: int = AVATAR_FRAME_SIZE) -> Image.Image:
    """Contain-fit ``image`` onto a transparent size x size canvas, centred.

    Keeps aspect ratio so the frame artwork is not distorted, guaranteeing the
    outer frame and inner hole stay aligned to the fixed geometry.
    """
    src = image.convert("RGBA")
    if src.size == (size, size):
        return src
    w, h = src.size
    scale = min(size / w, size / h)
    new_w, new_h = max(1, round(w * scale)), max(1, round(h * scale))
    resized = src.resize((new_w, new_h), Image.LANCZOS)
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    canvas.paste(resized, ((size - new_w) // 2, (size - new_h) // 2), resized)
    return canvas
