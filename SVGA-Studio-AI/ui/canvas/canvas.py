"""Center canvas.

A ``QGraphicsView`` showing the composition area. When available it uses a
``QOpenGLWidget`` viewport so the canvas is GPU-accelerated; it degrades cleanly
to the raster viewport otherwise.
"""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtCore import QRectF
from PySide6.QtGui import QBrush, QColor, QPainter, QPen
from PySide6.QtWidgets import QGraphicsScene, QGraphicsView

from utils.logger import get_logger

if TYPE_CHECKING:
    from core.app_controller import AppController

log = get_logger(__name__)


class CanvasView(QGraphicsView):
    def __init__(self, controller: "AppController") -> None:
        super().__init__()
        self._c = controller
        self._scene = QGraphicsScene(self)
        self.setScene(self._scene)
        self.setRenderHints(QPainter.Antialiasing | QPainter.SmoothPixmapTransform)
        self.setDragMode(QGraphicsView.RubberBandDrag)
        self.setTransformationAnchor(QGraphicsView.AnchorUnderMouse)
        self.setBackgroundBrush(QColor("#141417"))
        self._try_enable_opengl()
        self._build_scene()

        controller.bus.project_changed.connect(lambda _p: self._build_scene())

    def _try_enable_opengl(self) -> None:
        try:
            from PySide6.QtOpenGLWidgets import QOpenGLWidget

            self.setViewport(QOpenGLWidget())
            log.info("Canvas: OpenGL viewport enabled (GPU-accelerated)")
        except Exception as exc:  # noqa: BLE001
            log.info("Canvas: using raster viewport (%s)", exc)

    def _build_scene(self) -> None:
        self._scene.clear()
        p = self._c.project
        rect = QRectF(0, 0, p.width, p.height)
        self._scene.setSceneRect(rect.adjusted(-200, -200, 200, 200))
        # artboard
        self._scene.addRect(
            rect,
            QPen(QColor("#3a3a44"), 1),
            QBrush(QColor("#232329")),
        )
        label = self._scene.addSimpleText(f"{p.width} x {p.height}")
        label.setBrush(QColor("#55555f"))
        label.setPos(6, 6)
        self.centerOn(rect.center())

    def wheelEvent(self, event) -> None:  # noqa: N802 (Qt signature)
        factor = 1.15 if event.angleDelta().y() > 0 else 1 / 1.15
        self.scale(factor, factor)

    def reset_zoom(self) -> None:
        self.resetTransform()
        self._build_scene()
