"""QApplication subclass: GPU-ready attributes, metadata and theming."""
from __future__ import annotations

import sys

from PySide6.QtCore import Qt
from PySide6.QtGui import QSurfaceFormat
from PySide6.QtWidgets import QApplication

from core.config import APP_NAME, APP_ORG, APP_VERSION
from utils.theme import load_stylesheet


class SvgaStudioApp(QApplication):
    def __init__(self, argv: list[str] | None = None) -> None:
        self._configure_gl()
        super().__init__(argv if argv is not None else sys.argv)
        self.setApplicationName(APP_NAME)
        self.setOrganizationName(APP_ORG)
        self.setApplicationVersion(APP_VERSION)
        self.setStyle("Fusion")
        self.setStyleSheet(load_stylesheet())

    @staticmethod
    def _configure_gl() -> None:
        """Request a modern OpenGL context so the canvas can be GPU-accelerated."""
        QApplication.setAttribute(Qt.AA_UseDesktopOpenGL, True)
        QApplication.setAttribute(Qt.AA_ShareOpenGLContexts, True)
        fmt = QSurfaceFormat()
        fmt.setRenderableType(QSurfaceFormat.OpenGL)
        fmt.setVersion(3, 3)
        fmt.setProfile(QSurfaceFormat.CoreProfile)
        fmt.setSwapInterval(1)
        QSurfaceFormat.setDefaultFormat(fmt)
