"""Mathematical verification layer (SymPy symbolic + mpmath 50-digit + fallback 3A)."""

from math_engine.verifier.base import StepVerificationOutcome, Verifier
from math_engine.verifier.fallback import FallbackOutcome, run_verified_fallback
from math_engine.verifier.numeric_mpmath import verify_numeric_equivalence
from math_engine.verifier.symbolic_sympy import (
    ast_to_sympy,
    sympy_to_ast,
    verify_symbolic_equivalence,
)

__all__ = [
    "FallbackOutcome",
    "StepVerificationOutcome",
    "Verifier",
    "ast_to_sympy",
    "run_verified_fallback",
    "sympy_to_ast",
    "verify_numeric_equivalence",
    "verify_symbolic_equivalence",
]
