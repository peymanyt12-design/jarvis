"""Central application controller (the "C" in MVC).

Owns the active :class:`Project`, the undo stack and the service objects, and
mediates between them and the views via the :class:`SignalBus`. Views never talk
to each other directly — they go through the controller / signal bus.
"""
from __future__ import annotations

from animation.engine import AnimationEngine
from core.commands import CommandStack
from core.config import CANVAS, TIMELINE
from core.signals import SignalBus
from export.exporter import ExportManager
from layers.layer_manager import LayerManager
from models.enums import LayerType, Tool
from models.project import Layer, Project
from plugins.manager import PluginManager


class AppController:
    def __init__(self) -> None:
        self.bus = SignalBus()
        self.commands = CommandStack()
        self.project = self._new_project()

        self.layers = LayerManager(self)
        self.animation = AnimationEngine(self)
        self.exporter = ExportManager(self)
        self.plugins = PluginManager(self)

        self._current_frame = 0
        self._tool = Tool.SELECT
        self._selected: Layer | None = None

    # ------------------------------------------------------------------ project
    @staticmethod
    def _new_project() -> Project:
        return Project(
            width=CANVAS.width,
            height=CANVAS.height,
            fps=TIMELINE.fps,
            frame_count=TIMELINE.frame_count,
            loop=TIMELINE.loop,
        )

    def new_project(self) -> None:
        self.project = self._new_project()
        self.commands.clear()
        self._selected = None
        self._current_frame = 0
        self.bus.project_changed.emit(self.project)
        self.bus.layers_changed.emit()
        self.status("New project created")

    def set_dirty(self, dirty: bool = True) -> None:
        self.project.dirty = dirty
        self.bus.project_dirty_changed.emit(dirty)

    # ------------------------------------------------------------------ selection
    @property
    def selected_layer(self) -> Layer | None:
        return self._selected

    def select_layer(self, layer: Layer | None) -> None:
        self._selected = layer
        self.bus.layer_selected.emit(layer)

    # ------------------------------------------------------------------ frame/tool
    @property
    def current_frame(self) -> int:
        return self._current_frame

    def set_frame(self, frame: int) -> None:
        frame = max(0, min(frame, self.project.frame_count - 1))
        if frame != self._current_frame:
            self._current_frame = frame
            self.bus.frame_changed.emit(frame)

    @property
    def tool(self) -> Tool:
        return self._tool

    def set_tool(self, tool: Tool) -> None:
        self._tool = tool
        self.bus.tool_changed.emit(tool.value)

    # ------------------------------------------------------------------ helpers
    def add_placeholder_layer(self) -> Layer:
        n = len(self.project.layers) + 1
        layer = self.layers.add(Layer(name=f"Layer {n}", layer_type=LayerType.IMAGE))
        self.select_layer(layer)
        return layer

    def status(self, message: str, timeout: int = 4000) -> None:
        self.bus.status_message.emit(message, timeout)
