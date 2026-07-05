"""Left (layers) and right (properties / effects) dock panels."""
from __future__ import annotations

from typing import Dict, Optional

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QAbstractItemView,
    QComboBox,
    QDoubleSpinBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QListWidget,
    QListWidgetItem,
    QPushButton,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from svga_studio.core.model import (
    PROP_OPACITY,
    PROP_ROTATION,
    PROP_SCALE_X,
    PROP_SCALE_Y,
    PROP_X,
    PROP_Y,
    Layer,
)
from svga_studio.effects import appearance, motion
from svga_studio.ui.controller import Studio


class LayersPanel(QWidget):
    def __init__(self, studio: Studio):
        super().__init__()
        self.studio = studio
        layout = QVBoxLayout(self)
        layout.setContentsMargins(8, 8, 8, 8)
        heading = QLabel("LAYERS"); heading.setObjectName("heading")
        layout.addWidget(heading)

        self.list = QListWidget()
        self.list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.list.currentItemChanged.connect(self._on_select)
        self.list.itemDoubleClicked.connect(self._toggle_visibility)
        layout.addWidget(self.list, 1)

        btns = QHBoxLayout()
        for label, slot in (
            ("↑", lambda: self._move(-1)),
            ("↓", lambda: self._move(1)),
            ("👁", self._toggle_current_visibility),
            ("Delete", self._delete),
        ):
            b = QPushButton(label)
            b.clicked.connect(slot)
            btns.addWidget(b)
        layout.addLayout(btns)

        studio.project_changed.connect(self.reload)
        studio.selection_changed.connect(self._sync_selection)

    def reload(self) -> None:
        self.list.blockSignals(True)
        self.list.clear()
        # Top layer shown first (last drawn on top).
        for layer in reversed(self.studio.project.layers):
            vis = "●" if layer.visible else "○"
            item = QListWidgetItem(f"{vis}  {layer.name}")
            item.setData(Qt.UserRole, layer.layer_id)
            self.list.addItem(item)
            if layer.layer_id == self.studio.selected_layer_id:
                item.setSelected(True)
                self.list.setCurrentItem(item)
        self.list.blockSignals(False)

    def _sync_selection(self, *_):
        for i in range(self.list.count()):
            item = self.list.item(i)
            if item.data(Qt.UserRole) == self.studio.selected_layer_id:
                self.list.blockSignals(True)
                self.list.setCurrentItem(item)
                self.list.blockSignals(False)
                return

    def _on_select(self, current, _prev):
        if current:
            self.studio.select_layer(current.data(Qt.UserRole))

    def _toggle_visibility(self, item):
        lid = item.data(Qt.UserRole)
        layer = next((l for l in self.studio.project.layers if l.layer_id == lid), None)
        if layer:
            self.studio.snapshot()
            layer.visible = not layer.visible
            self.studio.commit()

    def _toggle_current_visibility(self):
        layer = self.studio.selected_layer
        if layer:
            self.studio.snapshot()
            layer.visible = not layer.visible
            self.studio.commit()

    def _move(self, delta: int):
        # List is reversed, so invert the delta for project order.
        if self.studio.selected_layer_id:
            self.studio.snapshot()
            self.studio.project.move_layer(self.studio.selected_layer_id, -delta)
            self.studio.commit()

    def _delete(self):
        lid = self.studio.selected_layer_id
        if lid:
            self.studio.snapshot()
            self.studio.project.remove_layer(lid)
            self.studio.select_layer(None)
            self.studio.commit()


class PropertiesPanel(QWidget):
    def __init__(self, studio: Studio):
        super().__init__()
        self.studio = studio
        self._layer: Optional[Layer] = None
        self._spins: Dict[str, QDoubleSpinBox] = {}
        self._building = False

        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)
        heading = QLabel("PROPERTIES"); heading.setObjectName("heading")
        root.addWidget(heading)

        self.transform_box = QGroupBox("Transform @ current frame")
        form = QFormLayout(self.transform_box)
        specs = [
            (PROP_X, "Position X", -10000, 10000, 1),
            (PROP_Y, "Position Y", -10000, 10000, 1),
            (PROP_SCALE_X, "Scale X", 0.01, 20, 0.01),
            (PROP_SCALE_Y, "Scale Y", 0.01, 20, 0.01),
            (PROP_ROTATION, "Rotation", -3600, 3600, 1),
            (PROP_OPACITY, "Opacity", 0.0, 1.0, 0.01),
        ]
        for name, label, lo, hi, step in specs:
            spin = QDoubleSpinBox()
            spin.setRange(lo, hi)
            spin.setSingleStep(step)
            spin.setDecimals(3 if step < 1 else 1)
            spin.valueChanged.connect(lambda v, n=name: self._set_value(n, v))
            self._spins[name] = spin
            form.addRow(label, spin)
        root.addWidget(self.transform_box)

        key_row = QHBoxLayout()
        add_key = QPushButton("◆ Add Keyframe (all)")
        add_key.setObjectName("accent")
        add_key.clicked.connect(self._add_keyframe_all)
        del_key = QPushButton("Remove @ frame")
        del_key.clicked.connect(self._remove_keyframe_all)
        key_row.addWidget(add_key); key_row.addWidget(del_key)
        root.addLayout(key_row)

        # Animation presets
        preset_box = QGroupBox("Animation Preset")
        pv = QVBoxLayout(preset_box)
        self.preset_combo = QComboBox()
        self.preset_combo.addItems(sorted(motion.PRESETS.keys()))
        pv.addWidget(self.preset_combo)
        row = QHBoxLayout()
        row.addWidget(QLabel("Intensity"))
        self.intensity = QDoubleSpinBox(); self.intensity.setRange(0.1, 5); self.intensity.setValue(1.0); self.intensity.setSingleStep(0.1)
        row.addWidget(self.intensity)
        row.addWidget(QLabel("Cycles"))
        self.cycles = QSpinBox(); self.cycles.setRange(1, 20); self.cycles.setValue(1)
        row.addWidget(self.cycles)
        pv.addLayout(row)
        apply_preset = QPushButton("Apply Animation")
        apply_preset.clicked.connect(self._apply_preset)
        pv.addWidget(apply_preset)
        root.addWidget(preset_box)

        # Effects
        fx_box = QGroupBox("Effects (baked)")
        fv = QVBoxLayout(fx_box)
        for label, slot in (
            ("Glow", self._glow), ("Shadow", self._shadow), ("Neon", self._neon),
        ):
            b = QPushButton(label); b.clicked.connect(slot); fv.addWidget(b)
        root.addWidget(fx_box)

        root.addStretch(1)
        self.setEnabled(False)

        studio.selection_changed.connect(self._on_selection)
        studio.frame_changed.connect(lambda *_: self._sync_from_layer())
        studio.project_changed.connect(self._sync_from_layer)

    # ------------------------------------------------------------------ helpers
    def _on_selection(self, layer):
        self._layer = layer
        self.setEnabled(layer is not None)
        self._sync_from_layer()

    def _sync_from_layer(self):
        layer = self.studio.selected_layer
        self._layer = layer
        if not layer:
            return
        f = self.studio.current_frame
        self._building = True
        for name, spin in self._spins.items():
            spin.setValue(layer.value(name, f))
        self._building = False

    def _set_value(self, name: str, value: float):
        if self._building or not self._layer:
            return
        self.studio.snapshot()
        track = self._layer.tracks[name]
        if track.keyframes:
            track.set_key(self.studio.current_frame, value)
        else:
            track.default = value
        self.studio.commit()

    def _add_keyframe_all(self):
        if not self._layer:
            return
        self.studio.snapshot()
        f = self.studio.current_frame
        for name, track in self._layer.tracks.items():
            track.set_key(f, self._layer.value(name, f))
        self.studio.commit()

    def _remove_keyframe_all(self):
        if not self._layer:
            return
        self.studio.snapshot()
        f = self.studio.current_frame
        for track in self._layer.tracks.values():
            track.remove_key(f)
        self.studio.commit()

    def _apply_preset(self):
        if not self._layer:
            return
        self.studio.snapshot()
        motion.apply_preset(
            self._layer,
            self.preset_combo.currentText(),
            self.studio.frame_count,
            intensity=self.intensity.value(),
            cycles=self.cycles.value(),
        )
        self.studio.commit()

    def _glow(self):
        self._bake(lambda l: appearance.apply_glow(l))

    def _shadow(self):
        self._bake(lambda l: appearance.apply_shadow(l))

    def _neon(self):
        self._bake(lambda l: appearance.apply_neon(l))

    def _bake(self, fn):
        if not self._layer:
            return
        self.studio.snapshot()
        fn(self._layer)
        self.studio.commit()
