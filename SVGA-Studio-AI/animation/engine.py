"""Playback / animation engine.

Drives the current-frame timeline via a Qt timer. Rendering and interpolation
are intentionally left as clearly-marked extension points for later milestones.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QObject, QTimer

if TYPE_CHECKING:
    from core.app_controller import AppController


class AnimationEngine(QObject):
    def __init__(self, controller: "AppController") -> None:
        super().__init__()
        self._c = controller
        self._playing = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)

    @property
    def is_playing(self) -> bool:
        return self._playing

    def play(self) -> None:
        if self._playing:
            return
        interval = int(1000 / max(1, self._c.project.fps))
        self._timer.start(interval)
        self._playing = True
        self._c.bus.playback_toggled.emit(True)

    def pause(self) -> None:
        self._timer.stop()
        self._playing = False
        self._c.bus.playback_toggled.emit(False)

    def toggle(self) -> None:
        self.pause() if self._playing else self.play()

    def _tick(self) -> None:
        nxt = self._c.current_frame + 1
        if nxt >= self._c.project.frame_count:
            if self._c.project.loop:
                nxt = 0
            else:
                self.pause()
                return
        self._c.set_frame(nxt)
