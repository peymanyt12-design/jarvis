"""Bottom panel: timeline with transport controls and a frame scrubber."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QSlider,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

if TYPE_CHECKING:
    from core.app_controller import AppController


class TimelinePanel(QWidget):
    def __init__(self, controller: "AppController") -> None:
        super().__init__()
        self._c = controller

        self.play_btn = QPushButton("► Play")
        self.play_btn.clicked.connect(controller.animation.toggle)

        self.frame_spin = QSpinBox()
        self.frame_spin.setRange(0, controller.project.frame_count - 1)
        self.frame_spin.valueChanged.connect(controller.set_frame)

        self.slider = QSlider(Qt.Horizontal)
        self.slider.setRange(0, controller.project.frame_count - 1)
        self.slider.valueChanged.connect(controller.set_frame)

        self.total = QLabel(self._total_text())

        top = QHBoxLayout()
        top.addWidget(self.play_btn)
        top.addWidget(QLabel("Frame"))
        top.addWidget(self.frame_spin)
        top.addStretch(1)
        top.addWidget(self.total)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(10, 8, 10, 8)
        layout.addLayout(top)
        layout.addWidget(self.slider)

        controller.bus.frame_changed.connect(self._on_frame)
        controller.bus.playback_toggled.connect(self._on_play)
        controller.bus.project_changed.connect(lambda _p: self._on_project())

    def _total_text(self) -> str:
        p = self._c.project
        return f"{p.frame_count} frames @ {p.fps} fps"

    def _on_project(self) -> None:
        n = self._c.project.frame_count - 1
        self.frame_spin.setRange(0, n)
        self.slider.setRange(0, n)
        self.total.setText(self._total_text())

    def _on_frame(self, frame: int) -> None:
        for w in (self.frame_spin, self.slider):
            w.blockSignals(True)
            w.setValue(frame)
            w.blockSignals(False)

    def _on_play(self, playing: bool) -> None:
        self.play_btn.setText("❚❚ Pause" if playing else "► Play")
