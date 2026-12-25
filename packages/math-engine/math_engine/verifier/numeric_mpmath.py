"""High-precision (50-digit) deterministic numerical equivalence verifier via mpmath."""

from __future__ import annotations

import random
from typing import Any

import mpmath as mp
import sympy as sp
from sympy.core.relational import Relational

from math_engine.ast.nodes import ExprNode, SolutionSetNode
from math_engine.context.assumptions import AssumptionContext
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import ConventionProfile, VerificationResult

_DEFAULT_SEED = 20261225
_TOLERANCE = mp.mpf("1e-35")


def _sample_value(rng: random.Random, sym_name: str, assumptions: AssumptionContext) -> float:
    if assumptions.is_positive(sym_name) or assumptions.is_nonnegative(sym_name):
        return rng.uniform(0.35, 3.75)
    # Default positive-safe range when logarithms or fractional powers appear is handled by retries.
    return rng.uniform(-2.75, 2.75) or 1.13


def _eval_mp(expr: Any, subs: dict[Any, Any], dps: int) -> Any:
    val = expr.subs(subs).evalf(dps)
    if val in (sp.oo, -sp.oo, sp.zoo, sp.nan):
        raise ValueError("non-finite evaluation")
    if expr.has(sp.I) or val.has(sp.I):
        return complex(val)
    return mp.mpf(val)


def verify_numeric_equivalence(
    before: ExprNode,
    after: ExprNode,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
    *,
    dps: int = 50,
    samples: int = 5,
    seed: int = _DEFAULT_SEED,
) -> VerificationResult:
    """Compare before and after numerically at deterministic domain points with mpmath."""
    try:
        if isinstance(after, SolutionSetNode):
            return VerificationResult(
                method="numeric_mpmath",
                status="skipped",
                numeric_max_error=None,
                dimensional_ok=None,
            )

        lhs_raw = ast_to_sympy(before, assumptions, conventions)
        rhs_raw = ast_to_sympy(after, assumptions, conventions)
        if lhs_raw is None or rhs_raw is None:
            return VerificationResult(
                method="numeric_mpmath",
                status="skipped",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        if isinstance(lhs_raw, Relational) or isinstance(rhs_raw, Relational):
            return VerificationResult(
                method="numeric_mpmath",
                status="skipped",
                numeric_max_error=None,
                dimensional_ok=None,
            )

        lhs = lhs_raw.doit() if lhs_raw.has(sp.Derivative, sp.Limit) else lhs_raw
        rhs = rhs_raw.doit() if rhs_raw.has(sp.Derivative, sp.Limit) else rhs_raw

        if lhs in (sp.oo, -sp.oo, sp.zoo) or rhs in (sp.oo, -sp.oo, sp.zoo):
            return VerificationResult(
                method="numeric_mpmath",
                status="skipped",
                numeric_max_error=None,
                dimensional_ok=None,
            )

        needs_positive = lhs.has(sp.log) or rhs.has(sp.log)
        free_syms = sorted(lhs.free_symbols | rhs.free_symbols, key=lambda s: s.name)
        rng = random.Random(seed)  # noqa: S311 (deterministic test sampling)

        with mp.workdps(dps):
            max_err = mp.mpf("0")
            effective_samples = 1 if not free_syms else samples
            checked = 0
            attempts = 0
            max_attempts = effective_samples * 8

            while checked < effective_samples and attempts < max_attempts:
                attempts += 1
                subs: dict[Any, Any] = {}
                for sym in free_syms:
                    if needs_positive:
                        v = rng.uniform(0.35, 3.75)
                    else:
                        v = _sample_value(rng, sym.name, assumptions)
                    subs[sym] = sp.Float(v, dps)
                try:
                    val_l = _eval_mp(lhs, subs, dps)
                    val_r = _eval_mp(rhs, subs, dps)
                except Exception:
                    continue

                if isinstance(val_l, complex) or isinstance(val_r, complex):
                    abs_err = mp.mpf(abs(complex(val_l) - complex(val_r)))
                    scale = max(mp.mpf("1"), mp.mpf(abs(complex(val_l))))
                else:
                    abs_err = abs(val_l - val_r)
                    scale = max(mp.mpf("1"), abs(val_l))
                rel_err = abs_err / scale
                if rel_err > max_err:
                    max_err = rel_err
                checked += 1

            if checked == 0:
                return VerificationResult(
                    method="numeric_mpmath",
                    status="skipped",
                    numeric_max_error=None,
                    dimensional_ok=None,
                )

            passed = max_err <= _TOLERANCE
            return VerificationResult(
                method="numeric_mpmath",
                status="passed" if passed else "failed",
                numeric_max_error=float(max_err),
                dimensional_ok=None,
            )
    except Exception:
        return VerificationResult(
            method="numeric_mpmath",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )
