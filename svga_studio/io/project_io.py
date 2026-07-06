"""Project (.sfsproj) save / load.

Projects are stored as JSON with base64-embedded PNG bitmaps so a project file
is fully self-contained and portable.
"""
from __future__ import annotations

import base64
import json
from typing import Any, Dict

from svga_studio.core.model import Keyframe, Layer, Project, Track

FORMAT_VERSION = 2


def _track_to_dict(track: Track) -> Dict[str, Any]:
    return {
        "name": track.name,
        "default": track.default,
        "keyframes": [
            {"frame": k.frame, "value": k.value, "easing": k.easing, "bezier": k.bezier}
            for k in track.keyframes
        ],
    }


def _layer_to_dict(layer: Layer) -> Dict[str, Any]:
    d: Dict[str, Any] = {
        "name": layer.name,
        "layer_id": layer.layer_id,
        "visible": layer.visible,
        "source_size": list(layer.source_size),
        "image": base64.b64encode(layer.image_bytes).decode("ascii"),
        "tracks": {name: _track_to_dict(t) for name, t in layer.tracks.items()},
        "effects": layer.effects,
        "role": layer.role,
    }
    if layer.frame_images:
        d["frame_images"] = [base64.b64encode(b).decode("ascii") for b in layer.frame_images]
    if layer.original_image_bytes is not None:
        d["original_image"] = base64.b64encode(layer.original_image_bytes).decode("ascii")
    return d


def project_to_dict(project: Project) -> Dict[str, Any]:
    return {
        "format": FORMAT_VERSION,
        "app": "SVGA Frame Studio",
        "name": project.name,
        "width": project.width,
        "height": project.height,
        "fps": project.fps,
        "frame_count": project.frame_count,
        "background": list(project.background),
        "loop": project.loop,
        "layers": [_layer_to_dict(l) for l in project.layers],
        "history": project.history,
        "original_image": (
            base64.b64encode(project.original_image).decode("ascii")
            if project.original_image is not None else None
        ),
    }


def save_project(project: Project, path: str) -> str:
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(project_to_dict(project), fh, indent=2)
    project.path = path
    return path


def _track_from_dict(d: Dict[str, Any]) -> Track:
    track = Track(name=d["name"], default=d.get("default", 0.0))
    for k in d.get("keyframes", []):
        bez = k.get("bezier")
        track.keyframes.append(
            Keyframe(
                frame=k["frame"],
                value=k["value"],
                easing=k.get("easing", "linear"),
                bezier=tuple(bez) if bez else None,
            )
        )
    track.keyframes.sort(key=lambda kf: kf.frame)
    return track


def _layer_from_dict(d: Dict[str, Any]) -> Layer:
    layer = Layer(
        name=d["name"],
        image_bytes=base64.b64decode(d["image"]),
        source_size=tuple(d["source_size"]),
        layer_id=d.get("layer_id"),
        visible=d.get("visible", True),
        effects=d.get("effects", []),
        role=d.get("role", ""),
    )
    if "frame_images" in d:
        layer.frame_images = [base64.b64decode(b) for b in d["frame_images"]]
    if d.get("original_image"):
        layer.original_image_bytes = base64.b64decode(d["original_image"])
    tracks = d.get("tracks", {})
    for name, td in tracks.items():
        layer.tracks[name] = _track_from_dict(td)
    return layer


def project_from_dict(d: Dict[str, Any]) -> Project:
    project = Project(
        name=d.get("name", "Untitled"),
        width=d.get("width", 750),
        height=d.get("height", 750),
        fps=d.get("fps", 24),
        frame_count=d.get("frame_count", 48),
        background=tuple(d.get("background", [0, 0, 0, 0])),
        loop=d.get("loop", True),
    )
    project.history = d.get("history", []) or []
    if d.get("original_image"):
        project.original_image = base64.b64decode(d["original_image"])
    for ld in d.get("layers", []):
        project.add_layer(_layer_from_dict(ld))
    return project


def load_project(path: str) -> Project:
    with open(path, "r", encoding="utf-8") as fh:
        d = json.load(fh)
    project = project_from_dict(d)
    project.path = path
    return project
