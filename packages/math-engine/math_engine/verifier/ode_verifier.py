"""Independent verifier for ODE and IVP solutions via direct substitution."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import mpmath
import sympy as sp

from shared_schemas import VerificationResult


@dataclass(frozen=True, slots=True)
class InitialCondition:
    """Initial condition d^order y / dx^order (x0) = y0."""

    order: int
    x0: Any
    y0: Any


def _expr_is_zero(expr: Any) -> bool:
    try:
        if expr == 0:
            return True
        if sp.simplify(expr) == 0:
            return True
        if sp.trigsimp(sp.expand(expr)) == 0:
            return True
        if sp.simplify(sp.rewrite(expr, sp.exp) if hasattr(sp, "rewrite") else expr) == 0:
            return True
    except Exception:
        pass
    return False


def _numeric_residual_check(
    residual: Any,
    indep_var: sp.Symbol,
    sample_points: Sequence[float] = (0.37, 0.73, 1.13, 1.49, 2.03),
    tol: float = 1e-10,
) -> tuple[bool, float | None]:
    """Verify residual == 0 numerically with mpmath at deterministic domain points."""
    try:
        mpmath.mp.dps = 50
        subs_consts: dict[Any, Any] = {}
        const_vals = (sp.Rational(13, 10), sp.Rational(-7, 10), sp.Rational(11, 10))
        idx = 0
        for sym in sorted(residual.free_symbols, key=lambda s: s.name):
            if sym == indep_var:
                continue
            subs_consts[sym] = const_vals[idx % len(const_vals)]
            idx += 1
        expr = residual.subs(subs_consts)
        fn = sp.lambdify(indep_var, expr, modules=["mpmath"])
        max_err = 0.0
        checked = 0
        for pt in sample_points:
            try:
                val = complex(fn(mpmath.mpf(str(pt))))
            except Exception:
                continue
            if not (mpmath.isfinite(val.real) and mpmath.isfinite(val.imag)):
                continue
            err = abs(val)
            if err > max_err:
                max_err = err
            checked += 1
        if checked == 0:
            return (False, None)
        return (max_err < tol, float(max_err))
    except Exception:
        return (False, None)


def verify_ode_solution(
    ode_residual: Any,
    solution_expr: Any,
    indep_var: sp.Symbol,
    dep_func: Any,
    initial_conditions: Sequence[InitialCondition] = (),
    *,
    implicit: bool = False,
    m_expr: Any = None,
    n_expr: Any = None,
    dep_sym: sp.Symbol | None = None,
    c_value: Any = None,
) -> VerificationResult:
    """Verify an explicit y(x) or implicit Psi(x,y)=C_1 ODE solution by substitution."""
    try:
        if implicit:
            if m_expr is None or n_expr is None or dep_sym is None:
                return VerificationResult(
                    method="ode_substitution",
                    status="failed",
                    numeric_max_error=None,
                    dimensional_ok=None,
                )
            dpsi_dx = sp.diff(solution_expr, indep_var)
            dpsi_dy = sp.diff(solution_expr, dep_sym)
            # dPsi = 0 <=> Psi_x + Psi_y * y' = 0; ODE: M + N * y' = 0 => Psi_x*N - Psi_y*M == 0
            cross_res = dpsi_dx * n_expr - dpsi_dy * m_expr
            ok = _expr_is_zero(cross_res)
            max_err: float | None = 0.0 if ok else None
            if not ok:
                num_ok, num_err = _numeric_residual_check(cross_res, indep_var)
                ok = num_ok
                max_err = num_err
            if ok and initial_conditions and c_value is not None:
                for ic in initial_conditions:
                    if ic.order == 0:
                        ic_res = solution_expr.subs({indep_var: ic.x0, dep_sym: ic.y0}) - c_value
                        if not _expr_is_zero(ic_res):
                            ok = False
                            break
            return VerificationResult(
                method="ode_substitution",
                status="passed" if ok else "failed",
                numeric_max_error=max_err,
                dimensional_ok=None,
            )

        # Explicit solution: substitute y(x) and its derivatives directly into ode_residual.
        y_call = dep_func(indep_var)
        sub_map: dict[Any, Any] = {
            sp.Derivative(y_call, (indep_var, 3)): sp.diff(solution_expr, indep_var, 3),
            sp.Derivative(y_call, (indep_var, 2)): sp.diff(solution_expr, indep_var, 2),
            sp.Derivative(y_call, indep_var): sp.diff(solution_expr, indep_var, 1),
            y_call: solution_expr,
        }
        substituted = ode_residual.subs(sub_map).doit()
        ok = _expr_is_zero(substituted)
        max_err = 0.0 if ok else None
        if not ok:
            num_ok, num_err = _numeric_residual_check(substituted, indep_var)
            ok = num_ok
            max_err = num_err

        if ok and initial_conditions:
            for ic in initial_conditions:
                deriv_val = (
                    solution_expr if ic.order == 0 else sp.diff(solution_expr, indep_var, ic.order)
                )
                ic_res = deriv_val.subs(indep_var, ic.x0) - ic.y0
                if not _expr_is_zero(ic_res):
                    ok = False
                    break

        return VerificationResult(
            method="ode_substitution",
            status="passed" if ok else "failed",
            numeric_max_error=max_err,
            dimensional_ok=None,
        )
    except Exception:
        return VerificationResult(
            method="ode_substitution",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )
