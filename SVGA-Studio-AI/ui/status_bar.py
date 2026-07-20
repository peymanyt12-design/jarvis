"""Status bar showing transient messages, current frame and dirty state."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtWidgets import QLabel, QStatusBar

from core.config import APP_VERSION

if TYPE_CHECKING:
    from core.app_controller import AppController


class StatusBar(QStatusBar):
    def __init__(self, controller: "AppController") -> None:
        super().__init__()
        self._c = controller

        self._frame = QLabel("Frame 0")
        self._dirty = QLabel("Saved")
        self._version = QLabel(f"v{APP_VERSION}")
        for w in (self._frame, self._dirty, self._version):
            self.addPermanentWidget(w)

        self.showMessage("Ready")

        controller.bus.status_message.connect(self.showMessage)
        controller.bus.frame_changed.connect(lambda f: self._frame.setText(f"Frame {f}"))
        controller.bus.project_dirty_changed.connect(
            lambda d: self._dirty.setText("Unsaved *" if d else "Saved")
        )
