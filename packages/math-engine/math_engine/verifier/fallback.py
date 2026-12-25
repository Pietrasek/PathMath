"""Decision 3A verified fallback handler (mandatory symbolic/numeric verification)."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import BinaryOpNode, ExprNode, IntegralNode, SymbolNode
from math_engine.context.assumptions import AssumptionContext
from math_engine.verifier.integral_verifier import (
    verify_definite_integral,
    verify_indefinite_integral,
)
from math_engine.verifier.numeric_mpmath import verify_numeric_equivalence
from math_engine.verifier.symbolic_sympy import (
    ast_to_sympy,
    sympy_to_ast,
    verify_symbolic_equivalence,
)
from shared_schemas import ConventionProfile, VerificationResult


@dataclass(frozen=True, slots=True)
class FallbackOutcome:
    """Result of executing the verified fallback strategy (Decision 3A)."""

    status: Literal["solved_with_fallback", "verification_failed", "unsupported"]
    result_latex: str | None
    verification: VerificationResult
    candidate_ast: ExprNode | None = None


def _run_integral_fallback(
    node: IntegralNode,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
    verify_override: Callable[[ExprNode, ExprNode], VerificationResult] | None = None,
) -> FallbackOutcome:
    sym_int: Any = ast_to_sympy(node, assumptions, conventions)
    if sym_int is None or not isinstance(sym_int, sp.Integral):
        return FallbackOutcome(
            status="unsupported",
            result_latex=None,
            verification=VerificationResult(
                method="fallback_sympy",
                status="skipped",
                numeric_max_error=None,
                dimensional_ok=None,
            ),
        )

    evaluated = sym_int.doit()
    if isinstance(evaluated, sp.Integral) or evaluated.has(sp.Integral):
        return FallbackOutcome(
            status="unsupported",
            result_latex=None,
            verification=VerificationResult(
                method="fallback_sympy",
                status="skipped",
                numeric_max_error=None,
                dimensional_ok=None,
            ),
        )

    candidate_ast = sympy_to_ast(evaluated)
    base_latex = to_latex(candidate_ast) if candidate_ast is not None else sp.latex(evaluated)

    if node.lower is None or node.upper is None:
        result_latex = f"{base_latex} + C"
        if verify_override is not None and candidate_ast is not None:
            verification = verify_override(node, BinaryOpNode("+", candidate_ast, SymbolNode("C")))
        elif candidate_ast is not None:
            verification = verify_indefinite_integral(
                node.integrand, candidate_ast, node.variable, assumptions, conventions
            )
        else:
            var = sp.Symbol(node.variable, **assumptions.to_sympy_assumptions(node.variable))
            f_sp = ast_to_sympy(node.integrand, assumptions, conventions)
            ok = False
            try:
                ok = f_sp is not None and bool(sp.simplify(sp.diff(evaluated, var) - f_sp) == 0)
            except Exception:
                ok = False
            verification = VerificationResult(
                method="symbolic_diff",
                status="passed" if ok else "failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
    else:
        result_latex = base_latex
        if verify_override is not None and candidate_ast is not None:
            verification = verify_override(node, candidate_ast)
        elif candidate_ast is not None:
            verification = verify_definite_integral(
                node.integrand,
                candidate_ast,
                node.variable,
                node.lower,
                node.upper,
                assumptions,
                conventions,
            )
        else:
            verification = VerificationResult(
                method="numeric_mpmath_quad",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )

    if verification.status != "passed":
        return FallbackOutcome(
            status="verification_failed",
            result_latex=None,
            verification=verification,
        )

    return FallbackOutcome(
        status="solved_with_fallback",
        result_latex=result_latex,
        verification=verification,
        candidate_ast=candidate_ast,
    )


def run_verified_fallback(
    node: ExprNode,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
    *,
    verify_override: Callable[[ExprNode, ExprNode], VerificationResult] | None = None,
) -> FallbackOutcome:
    """Attempt SymPy fallback and enforce mandatory verification before returning any answer."""
    if isinstance(node, IntegralNode):
        return _run_integral_fallback(node, assumptions, conventions, verify_override)

    sym_expr: Any = ast_to_sympy(node, assumptions, conventions)
    if sym_expr is None or isinstance(
        sym_expr, (sp.Integral, sp.Limit, sp.Derivative, sp.Equality)
    ):
        return FallbackOutcome(
            status="unsupported",
            result_latex=None,
            verification=VerificationResult(
                method="fallback_sympy",
                status="skipped",
                numeric_max_error=None,
                dimensional_ok=None,
            ),
        )

    simplified = sp.simplify(sym_expr)
    candidate_ast = sympy_to_ast(simplified)
    result_latex = to_latex(candidate_ast) if candidate_ast is not None else sp.latex(simplified)

    if verify_override is not None:
        check_ast = candidate_ast if candidate_ast is not None else node
        verification = verify_override(node, check_ast)
    elif candidate_ast is not None:
        sym_check = verify_symbolic_equivalence(node, candidate_ast, assumptions, conventions)
        num_check = verify_numeric_equivalence(node, candidate_ast, assumptions, conventions)
        if sym_check.status == "passed" and num_check.status in ("passed", "skipped"):
            verification = num_check if num_check.status == "passed" else sym_check
        elif sym_check.status == "failed" or num_check.status == "failed":
            verification = sym_check if sym_check.status == "failed" else num_check
        else:
            verification = VerificationResult(
                method="fallback_sympy",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
    else:
        # When candidate cannot round-trip to Typed AST, verify directly in SymPy.
        try:
            diff_zero = bool(sp.simplify(sym_expr - simplified) == 0)
            verification = VerificationResult(
                method="symbolic_sympy",
                status="passed" if diff_zero else "failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        except Exception:
            verification = VerificationResult(
                method="symbolic_sympy",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )

    if verification.status != "passed":
        return FallbackOutcome(
            status="verification_failed",
            result_latex=None,
            verification=verification,
        )

    return FallbackOutcome(
        status="solved_with_fallback",
        result_latex=result_latex,
        verification=verification,
    )
