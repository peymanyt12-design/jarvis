"""Menu bar construction."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import QMenuBar

if TYPE_CHECKING:
    from ui.main_window import MainWindow


def build_menu_bar(window: "MainWindow") -> QMenuBar:
    c = window.controller
    bar = QMenuBar(window)

    file_menu = bar.addMenu("&File")
    _add(file_menu, "New", QKeySequence.New, c.new_project)
    _add(file_menu, "Open…", QKeySequence.Open, lambda: c.status("Open: not implemented yet"))
    _add(file_menu, "Save", QKeySequence.Save, lambda: c.status("Save: not implemented yet"))
    file_menu.addSeparator()
    _add(file_menu, "Export…", "Ctrl+E", lambda: c.status("Export: not implemented yet"))
    file_menu.addSeparator()
    _add(file_menu, "Quit", QKeySequence.Quit, window.close)

    edit_menu = bar.addMenu("&Edit")
    _add(edit_menu, "Undo", QKeySequence.Undo, c.commands.undo)
    _add(edit_menu, "Redo", QKeySequence.Redo, c.commands.redo)
    edit_menu.addSeparator()
    _add(edit_menu, "Add Layer", "Ctrl+L", c.add_placeholder_layer)

    view_menu = bar.addMenu("&View")
    _add(view_menu, "Reset Zoom", "Ctrl+0", window.canvas.reset_zoom)
    view_menu.addSeparator()
    for dock in window.docks.values():
        view_menu.addAction(dock.toggleViewAction())

    help_menu = bar.addMenu("&Help")
    _add(help_menu, "About", None, window.show_about)

    return bar


def _add(menu, text, shortcut, slot) -> QAction:
    action = QAction(text, menu)
    if shortcut:
        action.setShortcut(shortcut)
    action.triggered.connect(lambda: slot())
    menu.addAction(action)
    return action
