"""Application-wide signal bus.

A single QObject whose Qt signals decouple the controller from the views: panels
emit/consume these signals instead of holding references to one another.
"""
from __future__ import annotations

from PySide6.QtCore import QObject, Signal

from models.project import Project


class SignalBus(QObject):
    # project lifecycle
    project_changed = Signal(Project)          # a new project became active
    project_dirty_changed = Signal(bool)

    # layer events
    layers_changed = Signal()                  # list structure changed
    layer_selected = Signal(object)            # Layer | None

    # timeline / playback
    frame_changed = Signal(int)
    playback_toggled = Signal(bool)

    # ui
    tool_changed = Signal(str)
    status_message = Signal(str, int)          # message, timeout ms
    prompt_submitted = Signal(str)             # text from the prompt panel
