"""Optional read-only narration adapter port (isolated from CAS computations)."""

from math_engine.narration.null_adapter import NullNarrationAdapter
from math_engine.narration.port import OptionalNarrationPort

__all__ = ["NullNarrationAdapter", "OptionalNarrationPort"]
