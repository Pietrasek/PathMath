"""Default v1 no-op narration adapter (zero LLM calls)."""

from __future__ import annotations

from shared_schemas import SolutionDocument


class NullNarrationAdapter:
    """Returns the verified SolutionDocument unchanged."""

    def enrich(self, document: SolutionDocument) -> SolutionDocument:
        return document
