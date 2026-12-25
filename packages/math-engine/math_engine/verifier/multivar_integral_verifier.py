"""Independent symbolic (SymPy) and numeric (mpmath.quad) verifier for multivariable integrals."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import mpmath as mp
import sympy as sp

from shared_schemas import VerificationResult

_METHOD = "multivar_integral_numeric"
_PARAM_VALUES: tuple[str, ...] = ("1.37", "0.83", "1.19", "0.71", "1.53")
_QUAD_REL_TOL = mp.mpf("1e-5")


def _ok(max_err: float | None = 0.0) -> VerificationResult:
    return VerificationResult(
        method=_METHOD,
        status="passed",
        numeric_max_error=max_err,
        dimensional_ok=None,
    )


def _fail(max_err: float | None = None) -> VerificationResult:
    return VerificationResult(
        method=_METHOD,
        status="failed",
        numeric_max_error=max_err,
        dimensional_ok=None,
    )


def _sym_equal(lhs: Any, rhs: Any) -> bool:
    try:
        if lhs == rhs:
            return True
        diff = lhs - rhs
        if sp.simplify(diff) == 0:
            return True
        if sp.simplify(sp.trigsimp(diff)) == 0:
            return True
        if sp.simplify(sp.expand(diff)) == 0:
            return True
        if diff.equals(0) is True:
            return True
    except Exception:
        return False
    return False


def _eval_mp(expr: Any, subs_map: dict[sp.Symbol, mp.mpf]) -> mp.mpf | mp.mpc | None:
    try:
        sp_subs = {k: sp.Float(str(v), 30) for k, v in subs_map.items()}
        val = expr.subs(sp_subs).evalf(30)
        if val.has(sp.oo, -sp.oo, sp.zoo, sp.nan):
            return None
        re_p, im_p = val.as_real_imag()
        re_f = mp.mpf(str(re_p))
        im_f = mp.mpf(str(im_p))
        if not (mp.isfinite(re_f) and mp.isfinite(im_f)):
            return None
        return re_f if abs(im_f) < mp.mpf("1e-20") else mp.mpc(re_f, im_f)
    except Exception:
        return None


def _numeric_nquad(
    integrand_sp: sp.Expr,
    bounds_outer_to_inner: Sequence[tuple[sp.Symbol, Any, Any]],
    param_subs: dict[sp.Symbol, mp.mpf],
) -> mp.mpf | None:
    """Compute nested definite integral via compiled mpmath Gauss-Legendre quadrature."""
    n = len(bounds_outer_to_inner)
    if n < 1 or n > 3:
        return None

    sp_param_subs = {k: sp.Float(str(v), 20) for k, v in param_subs.items()}
    ig_sub = integrand_sp.subs(sp_param_subs) if sp_param_subs else integrand_sp
    vars_seq = [v for v, _, _ in bounds_outer_to_inner]

    try:
        ig_fn = sp.lambdify(tuple(vars_seq), ig_sub, modules=["mpmath"])
    except Exception:
        ig_fn = None

    bound_fns: list[tuple[Any, Any]] = []
    for idx, (_v, lo, hi) in enumerate(bounds_outer_to_inner):
        dep_vars = tuple(vars_seq[:idx])
        lo_s = lo.subs(sp_param_subs) if isinstance(lo, sp.Basic) and sp_param_subs else lo
        hi_s = hi.subs(sp_param_subs) if isinstance(hi, sp.Basic) and sp_param_subs else hi
        if not dep_vars:
            bound_fns.append(
                (
                    float(lo_s.evalf(20)) if isinstance(lo_s, sp.Basic) else float(lo_s),
                    float(hi_s.evalf(20)) if isinstance(hi_s, sp.Basic) else float(hi_s),
                )
            )
        else:
            bound_fns.append(
                (
                    sp.lambdify(dep_vars, lo_s, modules=["mpmath"]),
                    sp.lambdify(dep_vars, hi_s, modules=["mpmath"]),
                )
            )

    def _eval_ig(*args: Any) -> mp.mpf:
        if ig_fn is not None:
            raw = ig_fn(*args)
            if isinstance(raw, mp.mpc):
                return mp.mpf(raw.real)
            return mp.mpf(raw)
        cur_subs = {**param_subs, **dict(zip(vars_seq, args, strict=True))}
        val = _eval_mp(integrand_sp, cur_subs)
        if val is None:
            return mp.mpf("0")
        return val.real if isinstance(val, mp.mpc) else val

    with mp.workdps(18):
        if n == 1:
            lo0, hi0 = bound_fns[0]
            res = mp.quad(_eval_ig, [lo0, hi0], method="gauss-legendre", maxdegree=5)
            return mp.mpf(res.real if isinstance(res, mp.mpc) else res)

        if n == 2:
            lo0, hi0 = bound_fns[0]
            lo1_fn, hi1_fn = bound_fns[1]

            def _inner2(x0: Any) -> mp.mpf:
                a1 = mp.re(lo1_fn(x0)) if callable(lo1_fn) else lo1_fn
                b1 = mp.re(hi1_fn(x0)) if callable(hi1_fn) else hi1_fn
                if abs(b1 - a1) < mp.mpf("1e-16"):
                    return mp.mpf("0")
                r1 = mp.quad(
                    lambda x1: _eval_ig(x0, x1),
                    [a1, b1],
                    method="gauss-legendre",
                    maxdegree=4,
                )
                return mp.mpf(r1.real if isinstance(r1, mp.mpc) else r1)

            res2 = mp.quad(_inner2, [lo0, hi0], method="gauss-legendre", maxdegree=4)
            return mp.mpf(res2.real if isinstance(res2, mp.mpc) else res2)

        lo0, hi0 = bound_fns[0]
        lo1_fn, hi1_fn = bound_fns[1]
        lo2_fn, hi2_fn = bound_fns[2]

        def _mid3(x0: Any) -> mp.mpf:
            a1 = mp.re(lo1_fn(x0)) if callable(lo1_fn) else lo1_fn
            b1 = mp.re(hi1_fn(x0)) if callable(hi1_fn) else hi1_fn
            if abs(b1 - a1) < mp.mpf("1e-16"):
                return mp.mpf("0")

            def _inner3(x1: Any) -> mp.mpf:
                a2 = mp.re(lo2_fn(x0, x1)) if callable(lo2_fn) else lo2_fn
                b2 = mp.re(hi2_fn(x0, x1)) if callable(hi2_fn) else hi2_fn
                if abs(b2 - a2) < mp.mpf("1e-16"):
                    return mp.mpf("0")
                r2 = mp.quad(
                    lambda x2: _eval_ig(x0, x1, x2),
                    [a2, b2],
                    method="gauss-legendre",
                    maxdegree=3,
                )
                return mp.mpf(r2.real if isinstance(r2, mp.mpc) else r2)

            r1 = mp.quad(_inner3, [a1, b1], method="gauss-legendre", maxdegree=3)
            return mp.mpf(r1.real if isinstance(r1, mp.mpc) else r1)

        res3 = mp.quad(_mid3, [lo0, hi0], method="gauss-legendre", maxdegree=3)
        return mp.mpf(res3.real if isinstance(res3, mp.mpc) else res3)


def _param_subs_for(
    integrand_sp: Any,
    bounds_outer_to_inner: Sequence[tuple[sp.Symbol, Any, Any]],
    candidate_sp: Any,
) -> dict[sp.Symbol, mp.mpf]:
    bound_names = {v.name for v, _, _ in bounds_outer_to_inner}
    free: set[sp.Symbol] = set()
    for expr in (integrand_sp, candidate_sp):
        if isinstance(expr, sp.Basic):
            free.update(s for s in expr.free_symbols if s.name not in bound_names)
    for _, lo, hi in bounds_outer_to_inner:
        for expr in (lo, hi):
            if isinstance(expr, sp.Basic):
                free.update(s for s in expr.free_symbols if s.name not in bound_names)
    ordered = sorted(free, key=lambda s: s.name)
    return {sym: mp.mpf(_PARAM_VALUES[i % len(_PARAM_VALUES)]) for i, sym in enumerate(ordered)}


def _normalize_sym_assumptions(
    integrand_sp: Any,
    bounds_outer_to_inner: Sequence[tuple[sp.Symbol, Any, Any]],
    candidate_sp: Any,
) -> tuple[sp.Expr, list[tuple[sp.Symbol, Any, Any]], sp.Expr]:
    vars_by_name = {v.name: v for v, _, _ in bounds_outer_to_inner}
    # Also unify free parameter symbols by name so Symbol('R', positive=True) == Symbol('R')
    params_by_name: dict[str, sp.Symbol] = {}
    for expr in (
        integrand_sp,
        candidate_sp,
        *[b for _, lo, hi in bounds_outer_to_inner for b in (lo, hi)],
    ):
        if isinstance(expr, sp.Basic):
            for s in expr.free_symbols:
                if s.name not in vars_by_name and s.name not in params_by_name:
                    params_by_name[s.name] = sp.Symbol(s.name, real=True)
    merge = {**params_by_name, **vars_by_name}

    def _remap(e: Any) -> Any:
        if not isinstance(e, sp.Basic):
            return sp.Integer(e) if isinstance(e, int) else sp.Float(e)
        subs = {s: merge[s.name] for s in e.free_symbols if s.name in merge and s != merge[s.name]}
        return e.subs(subs) if subs else e

    new_bounds = [(v, _remap(lo), _remap(hi)) for v, lo, hi in bounds_outer_to_inner]
    return (_remap(integrand_sp), new_bounds, _remap(candidate_sp))


def verify_iterated_integral(
    integrand_sp: Any,
    bounds_outer_to_inner: Sequence[tuple[sp.Symbol, Any, Any]],
    candidate_sp: Any,
) -> VerificationResult:
    """Verify multiple integral symbolically (SymPy) and numerically (nested mpmath.quad)."""
    try:
        ig_sp, bounds, cand_sp = _normalize_sym_assumptions(
            integrand_sp, bounds_outer_to_inner, candidate_sp
        )
        # 1. Exact symbolic check (innermost first)
        expected = ig_sp
        for var, lo, hi in reversed(bounds):
            expected = sp.integrate(expected, (var, lo, hi))
        expected = sp.trigsimp(sp.simplify(expected))
        sym_ok = _sym_equal(expected, cand_sp)

        # 2. Numeric cross-check with mpmath.quad
        param_subs = _param_subs_for(ig_sp, bounds, cand_sp)
        num_err: float | None = None
        num_ok = False
        try:
            q_val = _numeric_nquad(ig_sp, bounds, param_subs)
            c_val = _eval_mp(cand_sp, param_subs)
            if q_val is not None and c_val is not None:
                c_real = c_val.real if isinstance(c_val, mp.mpc) else c_val
                scale = max(mp.mpf("1"), abs(c_real))
                rel_err = abs(q_val - c_real) / scale
                num_err = float(rel_err)
                num_ok = bool(rel_err <= _QUAD_REL_TOL)
        except Exception:
            num_ok = False

        if sym_ok and (num_ok or num_err is None):
            return _ok(num_err if num_err is not None else 0.0)
        if not sym_ok and num_ok and num_err is not None and num_err <= float(mp.mpf("1e-9")):
            return _ok(num_err)
        return _fail(num_err)
    except Exception:
        return _fail()


def verify_line_integral_scalar(
    f_sp: Any,
    r_vec_sp: Sequence[Any],
    coord_vars: Sequence[sp.Symbol],
    t_sym: sp.Symbol,
    t_lo: Any,
    t_hi: Any,
    candidate_sp: Any,
) -> VerificationResult:
    """Verify Type I scalar line integral int_C f ds via independent substitution & nquad."""
    try:
        sub_map = dict(zip(coord_vars, r_vec_sp, strict=True))
        f_basic = (
            f_sp
            if isinstance(f_sp, sp.Basic)
            else (sp.Integer(f_sp) if isinstance(f_sp, int) else sp.Float(f_sp))
        )
        f_sub = f_basic.subs(sub_map)
        dr = [sp.diff(comp, t_sym) for comp in r_vec_sp]
        speed = sp.sqrt(sp.trigsimp(sum(c**2 for c in dr)))
        ig = sp.simplify(f_sub * speed)
        return verify_iterated_integral(ig, [(t_sym, t_lo, t_hi)], candidate_sp)
    except Exception:
        return _fail()


def verify_line_integral_vector(
    field_sp: Sequence[Any],
    r_vec_sp: Sequence[Any],
    coord_vars: Sequence[sp.Symbol],
    t_sym: sp.Symbol,
    t_lo: Any,
    t_hi: Any,
    candidate_sp: Any,
) -> VerificationResult:
    """Verify Type II vector line integral int_C F . dr via independent substitution & nquad."""
    try:
        sub_map = dict(zip(coord_vars, r_vec_sp, strict=True))
        dr = [sp.diff(comp, t_sym) for comp in r_vec_sp]
        f_basics = [
            c if isinstance(c, sp.Basic) else (sp.Integer(c) if isinstance(c, int) else sp.Float(c))
            for c in field_sp
        ]
        ig = sp.simplify(
            sum(f_i.subs(sub_map) * dr_i for f_i, dr_i in zip(f_basics, dr, strict=True))
        )
        return verify_iterated_integral(ig, [(t_sym, t_lo, t_hi)], candidate_sp)
    except Exception:
        return _fail()
