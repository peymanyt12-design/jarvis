"""SVGA Frame Studio application entry point."""
from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from svga_studio.core.model import Project
from svga_studio.ui.controller import Studio
from svga_studio.ui.main_window import MainWindow
from svga_studio.ui.theme import STYLESHEET


def main() -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("SVGA Frame Studio")
    app.setOrganizationName("SVGA Frame Studio")
    app.setStyleSheet(STYLESHEET)

    studio = Studio(Project())
    window = MainWindow(studio)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
