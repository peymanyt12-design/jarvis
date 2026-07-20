"""Undo/redo command stack.

A minimal, framework-ready command pattern. Concrete edit commands live next to
the features that create them; here we only provide the base class and manager.
"""
from __future__ import annotations

from abc import ABC, abstractmethod


class Command(ABC):
    """A reversible user action."""

    text: str = "command"

    @abstractmethod
    def redo(self) -> None: ...

    @abstractmethod
    def undo(self) -> None: ...


class CommandStack:
    def __init__(self, limit: int = 200) -> None:
        self._undo: list[Command] = []
        self._redo: list[Command] = []
        self._limit = limit

    def push(self, cmd: Command) -> None:
        cmd.redo()
        self._undo.append(cmd)
        del self._undo[: max(0, len(self._undo) - self._limit)]
        self._redo.clear()

    def can_undo(self) -> bool:
        return bool(self._undo)

    def can_redo(self) -> bool:
        return bool(self._redo)

    def undo(self) -> None:
        if self._undo:
            cmd = self._undo.pop()
            cmd.undo()
            self._redo.append(cmd)

    def redo(self) -> None:
        if self._redo:
            cmd = self._redo.pop()
            cmd.redo()
            self._undo.append(cmd)

    def clear(self) -> None:
        self._undo.clear()
        self._redo.clear()
