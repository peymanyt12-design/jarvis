"""AI provider interface (NOT implemented yet, by request).

This module only defines the contract future AI providers (prompt-to-effect,
layer separation, animation generation) will implement. No model calls happen
here — attempting to use a provider raises ``NotImplementedError``.
"""
from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass
class AIRequest:
    prompt: str
    context: dict | None = None


@dataclass
class AIResult:
    ok: bool
    message: str
    data: dict | None = None


class AIProvider(ABC):
    """Contract for an AI backend. Implementations arrive in a later milestone."""

    name: str = "base"

    @abstractmethod
    def is_available(self) -> bool: ...

    @abstractmethod
    def run(self, request: AIRequest) -> AIResult: ...


class NullAIProvider(AIProvider):
    """Default provider used while AI is disabled."""

    name = "disabled"

    def is_available(self) -> bool:
        return False

    def run(self, request: AIRequest) -> AIResult:
        return AIResult(ok=False, message="AI is not enabled in this build.")
