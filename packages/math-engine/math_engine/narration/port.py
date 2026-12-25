"""Hexagonal read-only port for future optional LLM explanations (never mutates math)."""

from __future__ import annotations

from typing import Protocol

from shared_schemas import SolutionDocument


class OptionalNarrationPort(Protocol):
    """Read-only narration hook invoked strictly after mathematical verification."""

    def enrich(self, document: SolutionDocument) -> SolutionDocument: ...
