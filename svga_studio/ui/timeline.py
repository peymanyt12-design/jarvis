"""After Effects-style timeline: frame ruler, playhead, per-layer keyframe rows."""
from __future__ import annotations

from typing import Optional, Set

from PySide6.QtCore import QPoint, QRect, Qt
from PySide6.QtGui import QColor, QFont, QMouseEvent, QPainter, QPolygon
from PySide6.QtWidgets import QWidget

from svga_studio.ui.controller import Studio

RULER_H = 24
ROW_H = 26
LABEL_W = 150


class TimelineWidget(QWidget):
    def __init__(self, studio: Studio):
        super().__init__()
        self.studio = studio
        self.setMinimumHeight(140)
        self.setMouseTracking(True)
        self._dragging_playhead = False
        studio.frame_changed.connect(lambda *_: self.update())
        studio.project_changed.connect(self.update)
        studio.selection_changed.connect(lambda *_: self.update())

    # --------------------------------------------------------------- geometry
    def _frame_area_w(self) -> int:
        return max(1, self.width() - LABEL_W - 12)

    def _frame_to_x(self, frame: float) -> float:
        n = max(1, self.studio.frame_count - 1)
        return LABEL_W + 6 + (frame / n) * self._frame_area_w()

    def _x_to_frame(self, x: float) -> int:
        n = max(1, self.studio.frame_count - 1)
        t = (x - LABEL_W - 6) / self._frame_area_w()
        return int(round(max(0.0, min(1.0, t)) * n))

    # ----------------------------------------------------------------- painting
    def paintEvent(self, event) -> None:
        p = QPainter(self)
        p.fillRect(self.rect(), QColor(26, 27, 30))
        studio = self.studio
        n = studio.frame_count

        # Ruler
        p.fillRect(0, 0, self.width(), RULER_H, QColor(35, 36, 40))
        p.setPen(QColor(120, 122, 128))
        f = QFont(); f.setPointSize(8); p.setFont(f)
        step = max(1, n // 12)
        for frame in range(0, n, step):
            x = int(self._frame_to_x(frame))
            p.drawLine(x, RULER_H - 6, x, RULER_H)
            p.drawText(x + 2, RULER_H - 8, str(frame))

        # Layer rows
        p.setFont(QFont())
        for i, layer in enumerate(studio.project.layers):
            y = RULER_H + i * ROW_H
            selected = layer.layer_id == studio.selected_layer_id
            if selected:
                p.fillRect(0, y, self.width(), ROW_H, QColor(60, 80, 130, 90))
            p.fillRect(0, y, LABEL_W, ROW_H, QColor(44, 46, 51) if not selected else QColor(58, 78, 128))
            p.setPen(QColor(230, 230, 232))
            name = layer.name if len(layer.name) < 20 else layer.name[:18] + "…"
            vis = "●" if layer.visible else "○"
            p.drawText(QRect(8, y, LABEL_W - 10, ROW_H), Qt.AlignVCenter, f"{vis}  {name}")
            p.setPen(QColor(58, 60, 66))
            p.drawLine(LABEL_W, y + ROW_H, self.width(), y + ROW_H)

            frames: Set[int] = set()
            for track in layer.tracks.values():
                for kf in track.keyframes:
                    frames.add(kf.frame)
            for fr in frames:
                cx = int(self._frame_to_x(fr))
                cy = y + ROW_H // 2
                diamond = QPolygon([
                    QPoint(cx, cy - 5), QPoint(cx + 5, cy),
                    QPoint(cx, cy + 5), QPoint(cx - 5, cy),
                ])
                p.setBrush(QColor(255, 205, 90))
                p.setPen(QColor(120, 90, 20))
                p.drawPolygon(diamond)

        # Playhead
        px = int(self._frame_to_x(studio.current_frame))
        p.setPen(QColor(76, 141, 255))
        p.drawLine(px, 0, px, self.height())
        head = QPolygon([
            QPoint(px - 6, 0), QPoint(px + 6, 0), QPoint(px, 10),
        ])
        p.setBrush(QColor(76, 141, 255))
        p.drawPolygon(head)
        p.end()

    # ------------------------------------------------------------------- events
    def _layer_at(self, y: float) -> Optional[str]:
        idx = int((y - RULER_H) // ROW_H)
        if 0 <= idx < len(self.studio.project.layers):
            return self.studio.project.layers[idx].layer_id
        return None

    def mousePressEvent(self, event: QMouseEvent) -> None:
        pos = event.position()
        if pos.y() <= RULER_H or pos.x() > LABEL_W:
            self._dragging_playhead = True
            self.studio.set_frame(self._x_to_frame(pos.x()))
        if pos.x() <= LABEL_W and pos.y() > RULER_H:
            lid = self._layer_at(pos.y())
            if lid:
                self.studio.select_layer(lid)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:
        if self._dragging_playhead:
            self.studio.set_frame(self._x_to_frame(event.position().x()))

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:
        self._dragging_playhead = False

    def sizeHint(self):
        from PySide6.QtCore import QSize
        rows = max(3, len(self.studio.project.layers))
        return QSize(600, RULER_H + rows * ROW_H + 10)
