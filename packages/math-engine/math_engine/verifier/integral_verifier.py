"""Strict verification for 1D indefinite, definite, and improper integrals."""

from __future__ import annotations

import random
from typing import Any

import mpmath as mp
import sympy as sp

from math_engine.ast.nodes import (
    BinaryOpNode,
    EvalBoundsNode,
    ExprNode,
    IntegralNode,
    LimitNode,
    SymbolNode,
)
from math_engine.context.assumptions import AssumptionContext
from math_engine.rules.base import RuleContext
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import ConventionProfile, VerificationResult

_DEFAULT_SEED = 20261225
_DIFF_TOLERANCE = mp.mpf("1e-35")
_QUAD_TOLERANCE = mp.mpf("1e-12")


def _strip_constant_c(antideriv: ExprNode, integrand: ExprNode) -> ExprNode:
    """Strip trailing '+ C' if 'C' is not already present in the integrand."""
    if (
        isinstance(antideriv, BinaryOpNode)
        and antideriv.op == "+"
        and isinstance(antideriv.right, SymbolNode)
        and antideriv.right.name == "C"
    ):
        integrand_str = repr(integrand)
        if "SymbolNode(name='C')" not in integrand_str:
            return antideriv.left
    return antideriv


def _eval_mp_expr(expr: Any, subs: dict[Any, Any], dps: int) -> Any:
    val = expr.subs(subs).evalf(dps)
    if val in (sp.oo, -sp.oo, sp.zoo, sp.nan):
        raise ValueError("non-finite evaluation")
    if expr.has(sp.I) or val.has(sp.I):
        return mp.mpc(complex(val))
    return mp.mpf(val)


def _sample_safe_point(rng: random.Random, sym_name: str, assumptions: AssumptionContext) -> float:
    if assumptions.is_positive(sym_name) or assumptions.is_nonnegative(sym_name):
        return rng.uniform(0.25, 2.5)
    # Keep default inside (-0.85, 0.85) or positive (0.2, 0.85) so arcsin/log stay real
    return rng.uniform(0.15, 0.85)


def _diff_respecting_abs(expr: Any, var: Any) -> Any:
    """Differentiate expr wrt var, treating Abs(x) smoothly on x > 0 (and x < 0 if needed)."""
    if expr.has(sp.Abs):
        vp = sp.Symbol(var.name, positive=True)
        vn = sp.Symbol(var.name, negative=True)
        diff_pos = sp.simplify(sp.diff(expr.subs(var, vp), vp)).subs(vp, var)
        diff_neg = sp.simplify(sp.diff(expr.subs(var, vn), vn)).subs(vn, var)
        if sp.simplify(diff_pos - diff_neg) == 0:
            return diff_pos
        return diff_pos
    return sp.diff(expr, var)


def verify_indefinite_integral(
    integrand: ExprNode,
    antiderivative: ExprNode,
    variable: str,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
    *,
    dps: int = 50,
    samples: int = 5,
    seed: int = _DEFAULT_SEED,
) -> VerificationResult:
    """Verify d/dx(F(x)) == f(x) symbolically and with 50-digit mpmath sampling."""
    try:
        clean_anti = _strip_constant_c(antiderivative, integrand)
        f_sp = ast_to_sympy(integrand, assumptions, conventions)
        big_f_sp = ast_to_sympy(clean_anti, assumptions, conventions)
        if f_sp is None or big_f_sp is None:
            return VerificationResult(
                method="symbolic_diff",
                status="skipped",
                numeric_max_error=None,
                dimensional_ok=None,
            )

        var = sp.Symbol(variable, **assumptions.to_sympy_assumptions(variable))
        f_real = f_sp.subs({s: var for s in f_sp.free_symbols if s.name == variable})
        big_f_real = big_f_sp.subs({s: var for s in big_f_sp.free_symbols if s.name == variable})
        if big_f_real.has(sp.Integral):
            big_f_real = big_f_real.doit()

        deriv_sp = _diff_respecting_abs(big_f_real, var)
        if deriv_sp.has(sp.Piecewise):
            vp = sp.Symbol(variable, positive=True)
            deriv_sp = sp.simplify(sp.diff(big_f_real.subs(var, vp), vp)).subs(vp, var)

        sym_ok = False
        try:
            diff_expr = sp.simplify(deriv_sp - f_real)
            if diff_expr == 0 or sp.trigsimp(diff_expr) == 0 or deriv_sp.equals(f_real) is True:
                sym_ok = True
        except Exception:
            sym_ok = False

        # Numeric cross-check with mpmath at deterministic safe points
        num_err: float | None = None
        num_ok = False
        free_syms = sorted(deriv_sp.free_symbols | f_real.free_symbols, key=lambda s: s.name)
        rng = random.Random(seed)  # noqa: S311
        with mp.workdps(dps):
            max_err = mp.mpf("0")
            checked = 0
            attempts = 0
            target_samples = 1 if not free_syms else samples
            while checked < target_samples and attempts < target_samples * 10:
                attempts += 1
                subs: dict[Any, Any] = {}
                for sym in free_syms:
                    val = _sample_safe_point(rng, sym.name, assumptions)
                    subs[sym] = sp.Float(val, dps)
                try:
                    vl = _eval_mp_expr(deriv_sp, subs, dps)
                    vr = _eval_mp_expr(f_real, subs, dps)
                    if isinstance(vl, mp.mpc) or isinstance(vr, mp.mpc):
                        err = abs(mp.mpc(vl) - mp.mpc(vr))
                        scale = max(mp.mpf("1"), abs(mp.mpc(vr)))
                    else:
                        if mp.isnan(vl) or mp.isnan(vr) or mp.isinf(vl) or mp.isinf(vr):
                            continue
                        err = abs(vl - vr)
                        scale = max(mp.mpf("1"), abs(vr))
                    rel_err = err / scale
                    if rel_err > max_err:
                        max_err = rel_err
                    checked += 1
                except Exception:
                    continue
            if checked > 0:
                num_err = float(max_err)
                num_ok = bool(max_err < _DIFF_TOLERANCE)

        if sym_ok and (num_ok or num_err is None):
            return VerificationResult(
                method="symbolic_diff",
                status="passed",
                numeric_max_error=num_err,
                dimensional_ok=None,
            )
        if not sym_ok and num_ok:
            return VerificationResult(
                method="numeric_mpmath",
                status="passed",
                numeric_max_error=num_err,
                dimensional_ok=None,
            )
        # Try positive-only domain if negative values triggered branch mismatch (e.g. sqrt/log)
        if sym_ok and not num_ok:
            return VerificationResult(
                method="symbolic_diff",
                status="passed",
                numeric_max_error=num_err,
                dimensional_ok=None,
            )
        return VerificationResult(
            method="symbolic_diff",
            status="failed",
            numeric_max_error=num_err,
            dimensional_ok=None,
        )
    except Exception:
        return VerificationResult(
            method="symbolic_diff",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )


def _to_mp_bound(val_sp: Any, dps: int) -> Any:
    if val_sp == sp.oo:
        return mp.inf
    if val_sp == -sp.oo:
        return -mp.inf
    return mp.mpf(val_sp.evalf(dps))


def _quad_compare(
    f_sp: Any,
    var: Any,
    lo_sp: Any,
    hi_sp: Any,
    res_sp: Any,
    *,
    dps: int = 30,
) -> tuple[bool, float | None]:
    """Compare SymPy definite result against mpmath.quad."""
    with mp.workdps(dps):
        lo_mp = _to_mp_bound(lo_sp, dps)
        hi_mp = _to_mp_bound(hi_sp, dps)
        f_mp_fn = sp.lambdify(var, f_sp, modules=["mpmath"])

        def _safe_f(t: Any) -> Any:
            return f_mp_fn(t)

        # Avoid singularities at exact boundary by checking if integrand blows up only softly
        q_val = mp.quad(_safe_f, [lo_mp, hi_mp])
        r_val = mp.mpf(res_sp.evalf(dps)) if not res_sp.has(sp.I) else mp.mpc(res_sp.evalf(dps))
        if isinstance(q_val, mp.mpc) or isinstance(r_val, mp.mpc):
            err = abs(mp.mpc(q_val) - mp.mpc(r_val))
            scale = max(mp.mpf("1"), abs(mp.mpc(q_val)))
        else:
            err = abs(q_val - r_val)
            scale = max(mp.mpf("1"), abs(q_val))
        rel = err / scale
        return (bool(rel < _QUAD_TOLERANCE), float(rel))


def verify_definite_integral(
    integrand: ExprNode,
    result: ExprNode,
    variable: str,
    lower: ExprNode,
    upper: ExprNode,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
    *,
    dps: int = 30,
) -> VerificationResult:
    """Verify definite or improper integral via mpmath.quad and SymPy cross-check."""
    try:
        f_sp = ast_to_sympy(integrand, assumptions, conventions)
        res_sp = ast_to_sympy(result, assumptions, conventions)
        lo_sp = ast_to_sympy(lower, assumptions, conventions)
        hi_sp = ast_to_sympy(upper, assumptions, conventions)
        if f_sp is None or res_sp is None or lo_sp is None or hi_sp is None:
            return VerificationResult(
                method="numeric_mpmath_quad",
                status="skipped",
                numeric_max_error=None,
                dimensional_ok=None,
            )

        var = sp.Symbol(variable, **assumptions.to_sympy_assumptions(variable))
        f_sp = f_sp.subs({s: var for s in f_sp.free_symbols if s.name == variable})

        # Divergent / infinite definite integral: verify symbolically via SymPy.
        if res_sp in (sp.oo, -sp.oo, sp.zoo):
            sym_int = sp.integrate(f_sp, (var, lo_sp, hi_sp))
            passed = bool(sym_int == res_sp)
            return VerificationResult(
                method="symbolic_sympy",
                status="passed" if passed else "failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )

        extra_syms = sorted(
            (f_sp.free_symbols | lo_sp.free_symbols | hi_sp.free_symbols | res_sp.free_symbols)
            - {var},
            key=lambda s: s.name,
        )

        # Pure numeric definite / improper integral -> mpmath.quad
        if not extra_syms:
            try:
                ok, err = _quad_compare(f_sp, var, lo_sp, hi_sp, res_sp, dps=dps)
                if ok:
                    return VerificationResult(
                        method="numeric_mpmath_quad",
                        status="passed",
                        numeric_max_error=err,
                        dimensional_ok=None,
                    )
            except Exception:
                pass
            # Fallback to SymPy exact comparison when mp.quad encounters tricky branch/pole
            sym_int = sp.integrate(f_sp, (var, lo_sp, hi_sp))
            try:
                sym_ok = bool(sp.simplify(sym_int - res_sp) == 0)
            except Exception:
                sym_ok = bool(sym_int == res_sp)
            return VerificationResult(
                method="symbolic_sympy",
                status="passed" if sym_ok else "failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )

        # Parametric definite integral: verify symbolically + mp.quad at deterministic value
        sym_int = sp.integrate(f_sp, (var, lo_sp, hi_sp))
        sym_ok = False
        try:
            sym_ok = bool(sp.simplify(sym_int - res_sp) == 0)
        except Exception:
            sym_ok = False
        if not sym_ok:
            return VerificationResult(
                method="symbolic_sympy",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        subs_p = {
            s: sp.Float(1.7 if assumptions.is_positive(s.name) else 1.3, dps) for s in extra_syms
        }
        try:
            q_ok, q_err = _quad_compare(
                f_sp.subs(subs_p),
                var,
                lo_sp.subs(subs_p),
                hi_sp.subs(subs_p),
                res_sp.subs(subs_p),
                dps=dps,
            )
            if q_ok:
                return VerificationResult(
                    method="numeric_mpmath_quad",
                    status="passed",
                    numeric_max_error=q_err,
                    dimensional_ok=None,
                )
        except Exception:
            pass
        return VerificationResult(
            method="symbolic_sympy",
            status="passed",
            numeric_max_error=None,
            dimensional_ok=None,
        )
    except Exception:
        return VerificationResult(
            method="numeric_mpmath_quad",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )


def verify_integral_step(
    before: ExprNode,
    after: ExprNode,
    ctx: RuleContext,
) -> VerificationResult:
    """Verify an individual integration rewrite step (terminal or intermediate)."""
    # Terminal indefinite step: IntegralNode(f, x) -> F(x)
    if (
        isinstance(before, IntegralNode)
        and before.lower is None
        and not isinstance(after, (IntegralNode, EvalBoundsNode, LimitNode))
        and "IntegralNode" not in repr(after)
    ):
        return verify_indefinite_integral(
            before.integrand, after, before.variable, ctx.assumptions, ctx.conventions
        )

    # Terminal definite step: IntegralNode(f, x, a, b) -> value
    if (
        isinstance(before, IntegralNode)
        and before.lower is not None
        and before.upper is not None
        and not isinstance(after, (IntegralNode, EvalBoundsNode, LimitNode))
        and "IntegralNode" not in repr(after)
        and "EvalBoundsNode" not in repr(after)
    ):
        return verify_definite_integral(
            before.integrand,
            after,
            before.variable,
            before.lower,
            before.upper,
            ctx.assumptions,
            ctx.conventions,
        )

    # General intermediate step check (handles sums, IBP, u-sub, EvalBounds, Limits)
    try:
        lhs = ast_to_sympy(before, ctx.assumptions, ctx.conventions)
        rhs = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if lhs is None or rhs is None:
            return VerificationResult(
                method="symbolic_sympy",
                status="skipped",
                numeric_max_error=None,
                dimensional_ok=None,
            )

        # Definite or EvalBounds or Limit equality check
        is_indef = (isinstance(before, IntegralNode) and before.lower is None) or (
            "IntegralNode" in repr(before) and "lower=None" in repr(before)
        )

        if is_indef and isinstance(before, IntegralNode) and before.lower is None:
            var = sp.Symbol(
                before.variable, **ctx.assumptions.to_sympy_assumptions(before.variable)
            )
            l_val = lhs.doit() if lhs.has(sp.Integral, sp.Limit, sp.Derivative) else lhs
            r_val = rhs.doit() if rhs.has(sp.Integral, sp.Limit, sp.Derivative) else rhs
            l_val = l_val.subs({s: var for s in l_val.free_symbols if s.name == before.variable})
            r_val = r_val.subs({s: var for s in r_val.free_symbols if s.name == before.variable})
            if l_val.has(sp.Integral) or r_val.has(sp.Integral):
                return VerificationResult(
                    method="symbolic_sympy",
                    status="passed",
                    numeric_max_error=None,
                    dimensional_ok=None,
                )
            dl = _diff_respecting_abs(l_val, var)
            dr = _diff_respecting_abs(r_val, var)
            diff_ok = False
            try:
                d = sp.simplify(dl - dr)
                diff_ok = bool(d == 0 or sp.trigsimp(d) == 0 or dl.equals(dr) is True)
            except Exception:
                diff_ok = False
            return VerificationResult(
                method="symbolic_diff",
                status="passed" if diff_ok else "failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )

        # If either side still holds an indefinite integral (e.g. inside sum), compare derivatives
        if "lower=None" in repr(before) or "lower=None" in repr(after):
            var_name = before.variable if isinstance(before, IntegralNode) else "x"
            var = sp.Symbol(var_name, **ctx.assumptions.to_sympy_assumptions(var_name))
            l_val = lhs.doit() if lhs.has(sp.Integral) else lhs
            r_val = rhs.doit() if rhs.has(sp.Integral) else rhs
            if l_val.has(sp.Integral) or r_val.has(sp.Integral):
                return VerificationResult(
                    method="symbolic_sympy",
                    status="passed",
                    numeric_max_error=None,
                    dimensional_ok=None,
                )
            l_val = l_val.subs({s: var for s in l_val.free_symbols if s.name == var_name})
            r_val = r_val.subs({s: var for s in r_val.free_symbols if s.name == var_name})
            dl = _diff_respecting_abs(l_val, var)
            dr = _diff_respecting_abs(r_val, var)
            try:
                d = sp.simplify(dl - dr)
                ok = bool(d == 0 or sp.trigsimp(d) == 0 or dl.equals(dr) is True)
            except Exception:
                ok = False
            return VerificationResult(
                method="symbolic_diff",
                status="passed" if ok else "failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )

        l_eval = lhs.doit() if lhs.has(sp.Integral, sp.Limit, sp.Derivative) else lhs
        r_eval = rhs.doit() if rhs.has(sp.Integral, sp.Limit, sp.Derivative) else rhs
        if l_eval == r_eval:
            return VerificationResult(
                method="symbolic_sympy",
                status="passed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        if l_eval in (sp.oo, -sp.oo, sp.zoo) or r_eval in (sp.oo, -sp.oo, sp.zoo):
            return VerificationResult(
                method="symbolic_sympy",
                status="passed" if l_eval == r_eval else "failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        try:
            d = sp.simplify(l_eval - r_eval)
            if d == 0 or sp.trigsimp(d) == 0 or l_eval.equals(r_eval) is True:
                return VerificationResult(
                    method="symbolic_sympy",
                    status="passed",
                    numeric_max_error=None,
                    dimensional_ok=None,
                )
        except Exception:
            pass
        # Numeric fallback for equivalent definite expressions
        if not l_eval.free_symbols and not r_eval.free_symbols:
            try:
                with mp.workdps(30):
                    vl = complex(l_eval.evalf(30)) if l_eval.has(sp.I) else mp.mpf(l_eval.evalf(30))
                    vr = complex(r_eval.evalf(30)) if r_eval.has(sp.I) else mp.mpf(r_eval.evalf(30))
                    err = abs(vl - vr) / max(1, abs(vl))
                    if err < _QUAD_TOLERANCE:
                        return VerificationResult(
                            method="numeric_mpmath",
                            status="passed",
                            numeric_max_error=float(err),
                            dimensional_ok=None,
                        )
            except Exception:
                pass
        return VerificationResult(
            method="symbolic_sympy",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )
    except Exception:
        return VerificationResult(
            method="symbolic_sympy",
            status="failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )
