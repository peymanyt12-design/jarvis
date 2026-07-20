"""Plugin contract.

A plugin is any object exposing :meth:`register`, which receives the running
:class:`AppController` so it can add tools, exporters, panels or menu actions.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from core.app_controller import AppController


class Plugin(ABC):
    name: str = "plugin"
    version: str = "0.0.0"

    @abstractmethod
    def register(self, controller: "AppController") -> None:
        """Called once at startup to wire the plugin into the application."""
