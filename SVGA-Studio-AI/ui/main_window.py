"""Main application window.

Assembles the menu bar, toolbar, dockable panels (Layers, Properties, Timeline,
Prompt), the central canvas and the status bar into the classic editor layout.
"""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QDockWidget, QMainWindow, QMessageBox

from core.app_controller import AppController
from core.config import APP_NAME, APP_VERSION, UI
from ui.canvas.canvas import CanvasView
from ui.menu_bar import build_menu_bar
from ui.panels.layers_panel import LayersPanel
from ui.panels.properties_panel import PropertiesPanel
from ui.panels.prompt_panel import PromptPanel
from ui.panels.timeline_panel import TimelinePanel
from ui.status_bar import StatusBar
from ui.toolbar import build_toolbar


class MainWindow(QMainWindow):
    def __init__(self, controller: AppController) -> None:
        super().__init__()
        self.controller = controller
        self.docks: dict[str, QDockWidget] = {}

        self.setWindowTitle(APP_NAME)
        self.resize(UI.window_width, UI.window_height)
        self.setDockOptions(
            QMainWindow.AnimatedDocks
            | QMainWindow.AllowNestedDocks
            | QMainWindow.AllowTabbedDocks
        )

        # central canvas
        self.canvas = CanvasView(controller)
        self.setCentralWidget(self.canvas)

        # panels
        self.layers_panel = LayersPanel(controller)
        self.properties_panel = PropertiesPanel(controller)
        self.timeline_panel = TimelinePanel(controller)
        self.prompt_panel = PromptPanel(controller)

        self._add_dock("Layers", self.layers_panel, Qt.LeftDockWidgetArea,
                       UI.left_panel_width)
        self._add_dock("Properties", self.properties_panel, Qt.RightDockWidgetArea,
                       UI.right_panel_width)
        self._add_dock("Prompt", self.prompt_panel, Qt.RightDockWidgetArea)
        self._add_dock("Timeline", self.timeline_panel, Qt.BottomDockWidgetArea,
                       height=UI.timeline_height)

        # chrome
        self.setMenuBar(build_menu_bar(self))
        self.addToolBar(build_toolbar(self))
        self.setStatusBar(StatusBar(controller))

    def _add_dock(self, title, widget, area, width=None, height=None) -> QDockWidget:
        dock = QDockWidget(title, self)
        dock.setObjectName(f"dock_{title.lower()}")
        dock.setWidget(widget)
        dock.setFeatures(
            QDockWidget.DockWidgetMovable | QDockWidget.DockWidgetFloatable
        )
        if width:
            widget.setMinimumWidth(width)
        if height:
            widget.setMinimumHeight(height)
        self.addDockWidget(area, dock)
        self.docks[title] = dock
        return dock

    def show_about(self) -> None:
        QMessageBox.about(
            self,
            f"About {APP_NAME}",
            f"<b>{APP_NAME}</b> v{APP_VERSION}<br>"
            "Modular PySide6 desktop framework for SVGA animation.<br>"
            "AI features are not enabled in this build.",
        )
