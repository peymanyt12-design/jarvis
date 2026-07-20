"""Layer management service.

Thin, testable operations over ``project.layers`` that emit the appropriate
signals so the views stay in sync. UI code calls these instead of mutating the
model directly.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from models.project import Layer

if TYPE_CHECKING:
    from core.app_controller import AppController


class LayerManager:
    def __init__(self, controller: "AppController") -> None:
        self._c = controller

    @property
    def _layers(self) -> list[Layer]:
        return self._c.project.layers

    def add(self, layer: Layer, index: int | None = None) -> Layer:
        self._c.project.add_layer(layer, index)
        self._c.set_dirty(True)
        self._c.bus.layers_changed.emit()
        return layer

    def remove(self, layer: Layer) -> None:
        self._c.project.remove_layer(layer)
        if self._c.selected_layer is layer:
            self._c.select_layer(None)
        self._c.set_dirty(True)
        self._c.bus.layers_changed.emit()

    def move(self, layer: Layer, new_index: int) -> None:
        layers = self._layers
        if layer not in layers:
            return
        new_index = max(0, min(new_index, len(layers) - 1))
        layers.remove(layer)
        layers.insert(new_index, layer)
        self._c.set_dirty(True)
        self._c.bus.layers_changed.emit()

    def set_visibility(self, layer: Layer, visible: bool) -> None:
        layer.visible = visible
        self._c.set_dirty(True)
        self._c.bus.layers_changed.emit()

    def set_locked(self, layer: Layer, locked: bool) -> None:
        layer.locked = locked
        self._c.bus.layers_changed.emit()
