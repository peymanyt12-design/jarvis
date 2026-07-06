"""Realtime preview canvas with zoom, pan, checkerboard/solid background."""
from __future__ import annotations

from typing import Optional

from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter, QPixmap
from PySide6.QtWidgets import QWidget

from svga_studio.ui.controller import Studio
from svga_studio.ui.util import pil_to_qimage


class PreviewCanvas(QWidget):
    def __init__(self, studio: Studio):
        super().__init__()
        self.studio = studio
        self.setMinimumSize(320, 320)
        self.setMouseTracking(True)
        self._zoom = 1.0
        self._offset = QPointF(0, 0)
        self._panning = False
        self._last_pos = QPoint()
        self._qimg: Optional[QImage] = None
        self._bg_mode = "checker"  # checker | solid | project
        self._solid = QColor(20, 20, 26)
        self._checker = self._make_checker()

        studio.frame_changed.connect(lambda *_: self.refresh())
        studio.project_changed.connect(self.refresh)

    def _make_checker(self) -> QPixmap:
        size = 16
        pm = QPixmap(size * 2, size * 2)
        pm.fill(QColor(64, 64, 68))
        p = QPainter(pm)
        c = QColor(48, 48, 52)
        p.fillRect(0, 0, size, size, c)
        p.fillRect(size, size, size, size, c)
        p.end()
        return pm

    # --------------------------------------------------------------- appearance
    def set_background_mode(self, mode: str) -> None:
        self._bg_mode = mode
        self.refresh()

    def set_solid_color(self, color: QColor) -> None:
        self._solid = color
        self._bg_mode = "solid"
        self.refresh()

    def fit(self) -> None:
        if not self._qimg:
            return
        aw, ah = self.width() - 40, self.height() - 40
        iw, ih = self._qimg.width(), self._qimg.height()
        if iw and ih:
            self._zoom = max(0.05, min(aw / iw, ah / ih))
            self._offset = QPointF(0, 0)
        self.update()

    def set_zoom(self, z: float) -> None:
        self._zoom = max(0.05, min(16.0, z))
        self.update()

    # ------------------------------------------------------------------- render
    def refresh(self) -> None:
        try:
            transparent = self._bg_mode != "project"
            bg = (0, 0, 0, 0) if transparent else None
            img = self.studio.render_frame(self.studio.current_frame, background=bg)
            self._qimg = pil_to_qimage(img)
        except Exception:
            self._qimg = None
        self.update()

    def _img_rect(self) -> QRectF:
        if not self._qimg:
            return QRectF()
        w = self._qimg.width() * self._zoom
        h = self._qimg.height() * self._zoom
        cx = self.width() / 2 + self._offset.x()
        cy = self.height() / 2 + self._offset.y()
        return QRectF(cx - w / 2, cy - h / 2, w, h)

    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(26, 27, 30))
        if not self._qimg:
            p.setPen(QColor(140, 140, 146))
            p.drawText(self.rect(), Qt.AlignCenter, "Import media to begin")
            p.end()
            return
        rect = self._img_rect()
        if self._bg_mode == "checker":
            p.save()
            p.setClipRect(rect)
            p.drawTiledPixmap(rect, self._checker)
            p.restore()
        elif self._bg_mode == "solid":
            p.fillRect(rect, self._solid)
        p.setRenderHint(QPainter.SmoothPixmapTransform, self._zoom < 4)
        p.drawImage(rect, self._qimg)
        p.setPen(QColor(70, 72, 80))
        p.drawRect(rect)
        p.end()

    # ------------------------------------------------------------------- events
    def wheelEvent(self, event) -> None:
        factor = 1.0015 ** event.angleDelta().y()
        self.set_zoom(self._zoom * factor)

    def mousePressEvent(self, event) -> None:
        if event.button() in (Qt.MiddleButton, Qt.LeftButton):
            self._panning = True
            self._last_pos = event.position().toPoint()

    def mouseMoveEvent(self, event) -> None:
        if self._panning:
            pos = event.position().toPoint()
            d = pos - self._last_pos
            self._offset += QPointF(d.x(), d.y())
            self._last_pos = pos
            self.update()

    def mouseReleaseEvent(self, event) -> None:
        self._panning = False

    def resizeEvent(self, event) -> None:
        if self._zoom == 1.0 and self._offset == QPointF(0, 0):
            self.fit()
        super().resizeEvent(event)
