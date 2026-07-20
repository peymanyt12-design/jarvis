"""Plugin discovery and loading.

Scans the ``plugins`` package for modules exposing a top-level ``PLUGIN`` object
(an instance of :class:`Plugin`) and registers each one. Failures are logged and
skipped so a bad plugin never prevents the app from starting.
"""
from __future__ import annotations

import importlib
import pkgutil
from typing import TYPE_CHECKING

from plugins.plugin_base import Plugin
from utils.logger import get_logger

if TYPE_CHECKING:
    from core.app_controller import AppController

log = get_logger(__name__)


class PluginManager:
    def __init__(self, controller: "AppController") -> None:
        self._c = controller
        self._loaded: list[Plugin] = []

    @property
    def loaded(self) -> list[Plugin]:
        return list(self._loaded)

    def discover(self) -> None:
        import plugins as pkg

        for info in pkgutil.iter_modules(pkg.__path__):
            if info.name in {"plugin_base", "manager"}:
                continue
            try:
                module = importlib.import_module(f"plugins.{info.name}")
                plugin = getattr(module, "PLUGIN", None)
                if isinstance(plugin, Plugin):
                    plugin.register(self._c)
                    self._loaded.append(plugin)
                    log.info("Loaded plugin %s v%s", plugin.name, plugin.version)
            except Exception as exc:  # noqa: BLE001 - never crash on a bad plugin
                log.warning("Failed to load plugin %r: %s", info.name, exc)
