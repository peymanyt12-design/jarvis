"""Application bootstrap: build the controller, window and event loop."""
from __future__ import annotations

import sys

from app.application import SvgaStudioApp
from core.app_controller import AppController
from ui.main_window import MainWindow
from utils.logger import get_logger

log = get_logger(__name__)


def run(argv: list[str] | None = None) -> int:
    app = SvgaStudioApp(argv)
    controller = AppController()
    controller.plugins.discover()

    window = MainWindow(controller)
    window.show()
    log.info("SVGA Studio AI started")
    return app.exec()


if __name__ == "__main__":
    sys.exit(run())
