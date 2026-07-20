"""Export subsystem.

Defines the exporter interface and a registry keyed by :class:`ExportFormat`.
Concrete encoders (SVGA v2, PNG sequence, GIF, MP4, JSON) are registered here in
later milestones — the framework and wiring are complete.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING

from models.enums import ExportFormat
from models.project import Project

if TYPE_CHECKING:
    from core.app_controller import AppController


class Exporter(ABC):
    """Base class for all exporters."""

    fmt: ExportFormat

    @abstractmethod
    def export(self, project: Project, path: str) -> str:
        """Write ``project`` to ``path`` and return the written path."""


class ExportManager:
    def __init__(self, controller: "AppController") -> None:
        self._c = controller
        self._registry: dict[ExportFormat, Exporter] = {}

    def register(self, exporter: Exporter) -> None:
        self._registry[exporter.fmt] = exporter

    def available_formats(self) -> list[ExportFormat]:
        return list(self._registry.keys())

    def export(self, fmt: ExportFormat, path: str) -> str:
        exporter = self._registry.get(fmt)
        if exporter is None:
            raise NotImplementedError(f"No exporter registered for {fmt.value!r}")
        return exporter.export(self._c.project, path)
