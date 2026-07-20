"""Right panel: properties of the selected layer."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import (
    QCheckBox,
    QDoubleSpinBox,
    QFormLayout,
    QLabel,
    QLineEdit,
    QVBoxLayout,
    QWidget,
)

from models.enums import PropertyKind
from models.project import Layer

if TYPE_CHECKING:
    from core.app_controller import AppController


class PropertiesPanel(QWidget):
    def __init__(self, controller: "AppController") -> None:
        super().__init__()
        self._c = controller
        self._layer: Layer | None = None

        self._empty = QLabel("No layer selected")
        self._empty.setObjectName("PanelHeading")

        self.name = QLineEdit()
        self.name.editingFinished.connect(self._commit_name)
        self.visible = QCheckBox("Visible")
        self.visible.toggled.connect(self._commit_visible)

        self.spins: dict[PropertyKind, QDoubleSpinBox] = {}
        form = QFormLayout()
        form.addRow("Name", self.name)
        form.addRow("", self.visible)
        for kind in PropertyKind:
            spin = QDoubleSpinBox()
            spin.setRange(-99999, 99999)
            spin.setDecimals(2)
            spin.valueChanged.connect(lambda v, k=kind: self._commit_track(k, v))
            self.spins[kind] = spin
            form.addRow(kind.value, spin)

        self._form_host = QWidget()
        self._form_host.setLayout(form)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        layout.addWidget(self._empty)
        layout.addWidget(self._form_host)
        layout.addStretch(1)

        controller.bus.layer_selected.connect(self._on_selected)
        self._on_selected(None)

    def _on_selected(self, layer: Layer | None) -> None:
        self._layer = layer
        self._empty.setVisible(layer is None)
        self._form_host.setVisible(layer is not None)
        if layer is None:
            return
        self._block(True)
        self.name.setText(layer.name)
        self.visible.setChecked(layer.visible)
        for kind, spin in self.spins.items():
            spin.setValue(layer.tracks[kind].default)
        self._block(False)

    def _block(self, on: bool) -> None:
        for w in (self.name, self.visible, *self.spins.values()):
            w.blockSignals(on)

    def _commit_name(self) -> None:
        if self._layer:
            self._layer.name = self.name.text()
            self._c.set_dirty(True)
            self._c.bus.layers_changed.emit()

    def _commit_visible(self, on: bool) -> None:
        if self._layer:
            self._c.layers.set_visibility(self._layer, on)

    def _commit_track(self, kind: PropertyKind, value: float) -> None:
        if self._layer:
            self._layer.tracks[kind].default = value
            self._c.set_dirty(True)
