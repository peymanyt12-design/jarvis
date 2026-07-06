"""Application controller: owns the Project, playback state, undo/redo and the
render cache. The UI observes it through Qt signals.
"""
from __future__ import annotations

from typing import List, Optional

from PIL import Image
from PySide6.QtCore import QObject, Signal

from svga_studio.core.model import Layer, Project
from svga_studio.io.project_io import project_from_dict, project_to_dict
from svga_studio.render.renderer import MovieRenderer

MAX_HISTORY = 60


class Studio(QObject):
    project_changed = Signal()            # structure changed (layers, keyframes)
    frame_changed = Signal(int)           # playhead moved
    selection_changed = Signal(object)    # selected Layer or None
    status = Signal(str)

    def __init__(self, project: Optional[Project] = None):
        super().__init__()
        self.project = project or Project()
        self.current_frame = 0
        self.selected_layer_id: Optional[str] = None
        self._undo: List[dict] = []
        self._redo: List[dict] = []
        self._renderer: Optional[MovieRenderer] = None
        self._cache: dict[int, Image.Image] = {}
        self._dirty = True

    # ------------------------------------------------------------------ history
    def snapshot(self) -> None:
        """Record current state for undo BEFORE mutating the project."""
        self._undo.append(project_to_dict(self.project))
        if len(self._undo) > MAX_HISTORY:
            self._undo.pop(0)
        self._redo.clear()

    def can_undo(self) -> bool:
        return bool(self._undo)

    def can_redo(self) -> bool:
        return bool(self._redo)

    def undo(self) -> None:
        if not self._undo:
            return
        self._redo.append(project_to_dict(self.project))
        self._restore(self._undo.pop())
        self.status.emit("Undo")

    def redo(self) -> None:
        if not self._redo:
            return
        self._undo.append(project_to_dict(self.project))
        self._restore(self._redo.pop())
        self.status.emit("Redo")

    def _restore(self, data: dict) -> None:
        path = self.project.path
        self.project = project_from_dict(data)
        self.project.path = path
        self.selected_layer_id = None
        self.invalidate()
        self.selection_changed.emit(None)
        self.project_changed.emit()

    # ------------------------------------------------------------------ editing
    def invalidate(self) -> None:
        self._dirty = True
        self._cache.clear()

    def commit(self) -> None:
        """Signal that a recorded edit is complete."""
        self.invalidate()
        self.project_changed.emit()

    def load_project(self, project: Project) -> None:
        self.project = project
        self._undo.clear()
        self._redo.clear()
        self.current_frame = 0
        self.selected_layer_id = None
        self.invalidate()
        self.selection_changed.emit(None)
        self.project_changed.emit()
        self.frame_changed.emit(0)

    # ---------------------------------------------------------------- selection
    @property
    def selected_layer(self) -> Optional[Layer]:
        if not self.selected_layer_id:
            return None
        return next(
            (l for l in self.project.layers if l.layer_id == self.selected_layer_id),
            None,
        )

    def select_layer(self, layer_id: Optional[str]) -> None:
        self.selected_layer_id = layer_id
        self.selection_changed.emit(self.selected_layer)

    # ---------------------------------------------------------------- rendering
    def _ensure_renderer(self) -> MovieRenderer:
        if self._dirty or self._renderer is None:
            self._renderer = MovieRenderer(self.project.compile_to_movie())
            self._cache.clear()
            self._dirty = False
        return self._renderer

    def render_current(self, background=None) -> Image.Image:
        return self.render_frame(self.current_frame, background)

    def render_frame(self, index: int, background=None) -> Image.Image:
        renderer = self._ensure_renderer()
        bg = background if background is not None else self.project.background
        if background is None and index in self._cache:
            return self._cache[index]
        img = renderer.render_frame(index, background=bg)
        if background is None:
            self._cache[index] = img
        return img

    @property
    def frame_count(self) -> int:
        return self.project.frame_count

    def set_frame(self, index: int) -> None:
        index = max(0, min(self.frame_count - 1, index))
        if index != self.current_frame:
            self.current_frame = index
            self.frame_changed.emit(index)
