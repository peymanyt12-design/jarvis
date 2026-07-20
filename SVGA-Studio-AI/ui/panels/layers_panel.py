"""Left panel: layer stack."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from models.project import Layer

if TYPE_CHECKING:
    from core.app_controller import AppController


class LayersPanel(QWidget):
    def __init__(self, controller: "AppController") -> None:
        super().__init__()
        self._c = controller

        self.list = QListWidget()
        self.list.itemSelectionChanged.connect(self._on_selection)

        add_btn = QPushButton("+ Add")
        add_btn.clicked.connect(self._c.add_placeholder_layer)
        del_btn = QPushButton("Delete")
        del_btn.clicked.connect(self._delete_selected)
        up_btn = QPushButton("↑")
        up_btn.clicked.connect(lambda: self._move(-1))
        down_btn = QPushButton("↓")
        down_btn.clicked.connect(lambda: self._move(1))

        buttons = QHBoxLayout()
        for b in (add_btn, del_btn, up_btn, down_btn):
            buttons.addWidget(b)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addLayout(buttons)
        layout.addWidget(self.list)

        controller.bus.layers_changed.connect(self.refresh)
        controller.bus.project_changed.connect(lambda _p: self.refresh())
        self.refresh()

    # ------------------------------------------------------------------ helpers
    def refresh(self) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        # top layer shown first
        for layer in reversed(self._c.project.layers):
            prefix = "" if layer.visible else "◌ "
            item = QListWidgetItem(f"{prefix}{layer.name}")
            item.setData(Qt.UserRole, layer)
            self.list.addItem(item)
            if layer is self._c.selected_layer:
                item.setSelected(True)
        self.list.blockSignals(False)

    def _current_layer(self) -> Layer | None:
        item = self.list.currentItem()
        return item.data(Qt.UserRole) if item else None

    def _on_selection(self) -> None:
        self._c.select_layer(self._current_layer())

    def _delete_selected(self) -> None:
        layer = self._current_layer()
        if layer:
            self._c.layers.remove(layer)

    def _move(self, delta: int) -> None:
        layer = self._current_layer()
        if not layer:
            return
        idx = self._c.project.index_of(layer)
        self._c.layers.move(layer, idx - delta)  # list is shown reversed
