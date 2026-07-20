"""Main toolbar with the tool selection group."""
from __future__ import annotations

from typing import TYPE_CHECKING

from PySide6.QtGui import QAction, QActionGroup
from PySide6.QtWidgets import QToolBar

from models.enums import Tool

if TYPE_CHECKING:
    from ui.main_window import MainWindow

_TOOLS = [
    (Tool.SELECT, "Select"),
    (Tool.MOVE, "Move"),
    (Tool.ROTATE, "Rotate"),
    (Tool.SCALE, "Scale"),
    (Tool.HAND, "Pan"),
]


def build_toolbar(window: "MainWindow") -> QToolBar:
    c = window.controller
    tb = QToolBar("Tools", window)
    tb.setMovable(False)

    group = QActionGroup(tb)
    group.setExclusive(True)
    for tool, label in _TOOLS:
        action = QAction(label, tb)
        action.setCheckable(True)
        action.setChecked(tool is Tool.SELECT)
        action.triggered.connect(lambda _checked=False, t=tool: c.set_tool(t))
        group.addAction(action)
        tb.addAction(action)

    tb.addSeparator()
    add_layer = QAction("Add Layer", tb)
    add_layer.triggered.connect(c.add_placeholder_layer)
    tb.addAction(add_layer)

    play = QAction("Play / Pause", tb)
    play.triggered.connect(c.animation.toggle)
    tb.addAction(play)

    return tb
