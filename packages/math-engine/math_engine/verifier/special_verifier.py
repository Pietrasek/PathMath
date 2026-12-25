"""50-digit mpmath + SymPy verifier for special functions (Sprint 07)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import mpmath as mp
import sympy as sp

from shared_schemas import VerificationResult

_METHOD = "special_mpmath_50"
_WORK_DPS = 55
_EQ_TOL = mp.mpf("1e-40")
_DIFF_TOL = mp.mpf("1e-35")
_DEFAULT_SAMPLES: tuple[Any, ...] = (0.37, 0.73, 1.37, 2.13)
_PARAM_VALUES: tuple[str, ...] = ("1.37", "0.83", "1.19", "0.71")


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


def _to_mp(val: Any) -> mp.mpf | mp.mpc | None:
    try:
        if val is None or isinstance(val, bool):
            return None
        if isinstance(val, (mp.mpf, mp.mpc)):
            if not (mp.isfinite(val.real) and mp.isfinite(val.imag)):
                return None
            return val
        if isinstance(val, sp.Basic):
            ev = val.evalf(_WORK_DPS)
            if ev.has(sp.oo, -sp.oo, sp.zoo, sp.nan):
                return None
            re_p, im_p = ev.as_real_imag()
            re_f = mp.mpf(str(re_p))
            im_f = mp.mpf(str(im_p))
            if not (mp.isfinite(re_f) and mp.isfinite(im_f)):
                return None
            return re_f if abs(im_f) < mp.mpf("1e-45") else mp.mpc(re_f, im_f)
        ev_c = complex(val)
        return mp.mpf(str(val)) if abs(ev_c.imag) == 0 else mp.mpc(ev_c.real, ev_c.imag)
    except Exception:
        return None


def _sym_equal(lhs: Any, rhs: Any) -> bool:
    try:
        if lhs == rhs:
            return True
        for expr in (
            lhs - rhs,
            sp.expand_func(lhs) - sp.expand_func(rhs),
            sp.gammasimp(lhs - rhs),
            sp.simplify(sp.rewrite(lhs, sp.gamma) - sp.rewrite(rhs, sp.gamma)),
        ):
            if sp.simplify(expr) == 0 or sp.trigsimp(expr) == 0:
                return True
        return (lhs - rhs).equals(0) is True
    except Exception:
        return False


def _unify_free_symbols(lhs: Any, rhs: Any) -> tuple[Any, Any, list[sp.Symbol]]:
    by_name: dict[str, sp.Symbol] = {}
    for expr in (lhs, rhs):
        if isinstance(expr, sp.Basic):
            for s in expr.free_symbols:
                if s.name not in by_name:
                    by_name[s.name] = sp.Symbol(s.name, positive=True)

    def _remap(e: Any) -> Any:
        if not isinstance(e, sp.Basic):
            return sp.Integer(e) if isinstance(e, int) else sp.Float(e)
        subs = {s: by_name[s.name] for s in e.free_symbols if s != by_name[s.name]}
        return e.subs(subs) if subs else e

    return (_remap(lhs), _remap(rhs), sorted(by_name.values(), key=lambda s: s.name))


def verify_special_equality(
    lhs_sp: Any,
    rhs_sp: Any,
    *,
    sample_points: Sequence[dict[str, Any]] | None = None,
) -> VerificationResult:
    """Verify lhs == rhs symbolically and with 55-digit mpmath evaluation (< 1e-40)."""
    try:
        lhs_u, rhs_u, syms = _unify_free_symbols(lhs_sp, rhs_sp)
        sym_ok = _sym_equal(lhs_u, rhs_u)

        with mp.workdps(_WORK_DPS):
            if not syms:
                lv = _to_mp(lhs_u)
                rv = _to_mp(rhs_u)
                if lv is None or rv is None:
                    return _ok(0.0) if sym_ok else _fail()
                scale = max(mp.mpf("1"), abs(rv))
                err = abs(lv - rv) / scale
                if err <= _EQ_TOL:
                    return _ok(float(err))
                return _fail(float(err))

            pts = (
                list(sample_points)
                if sample_points
                else [
                    {
                        s.name: _DEFAULT_SAMPLES[(i + j) % len(_DEFAULT_SAMPLES)]
                        for i, s in enumerate(syms)
                    }
                    for j in range(3)
                ]
            )
            max_err = mp.mpf("0")
            checked = 0
            for pt in pts:
                sp_subs = {s: sp.Float(str(pt[s.name]), _WORK_DPS) for s in syms if s.name in pt}
                lv = _to_mp(lhs_u.subs(sp_subs))
                rv = _to_mp(rhs_u.subs(sp_subs))
                if lv is None or rv is None:
                    continue
                scale = max(mp.mpf("1"), abs(rv))
                err = abs(lv - rv) / scale
                if err > max_err:
                    max_err = err
                checked += 1
                if err > _EQ_TOL:
                    return _fail(float(err))
            if checked > 0:
                return _ok(float(max_err))
            return _ok(0.0) if sym_ok else _fail()
    except Exception:
        return _fail()


def verify_special_integral(
    integrand_sp: Any,
    var: sp.Symbol,
    lo_sp: Any,
    hi_sp: Any,
    candidate_sp: Any,
    *,
    positive_params: Sequence[str] | None = None,
) -> VerificationResult:
    """Verify definite special integral via 55-digit mpmath.quad (< 1e-40) + SymPy."""
    _ = positive_params
    try:
        ig_u, cand_u, all_syms = _unify_free_symbols(integrand_sp, candidate_sp)
        v_sym = next(
            (s for s in all_syms if s.name == var.name), sp.Symbol(var.name, positive=True)
        )
        free_params = [s for s in all_syms if s.name != var.name]
        param_subs = {
            s: sp.Float(_PARAM_VALUES[i % len(_PARAM_VALUES)], _WORK_DPS)
            for i, s in enumerate(free_params)
        }
        ig_num = ig_u.subs(param_subs) if param_subs else ig_u
        cand_num = cand_u.subs(param_subs) if param_subs else cand_u

        with mp.workdps(_WORK_DPS):
            lo_val = (
                -mp.inf
                if lo_sp == -sp.oo
                else (
                    mp.inf
                    if lo_sp == sp.oo
                    else _to_mp(lo_sp.subs(param_subs) if isinstance(lo_sp, sp.Basic) else lo_sp)
                )
            )
            hi_val = (
                mp.inf
                if hi_sp == sp.oo
                else (
                    -mp.inf
                    if hi_sp == -sp.oo
                    else _to_mp(hi_sp.subs(param_subs) if isinstance(hi_sp, sp.Basic) else hi_sp)
                )
            )
            if lo_val is None or hi_val is None:
                return _fail()

            ig_fn = sp.lambdify(v_sym, ig_num, modules=["mpmath"])
            q_val = mp.quad(lambda t: mp.re(ig_fn(t)), [lo_val, hi_val])
            c_val = _to_mp(cand_num)
            if c_val is None:
                return _fail()
            scale = max(mp.mpf("1"), abs(c_val))
            rel_err = abs(mp.re(q_val) - mp.re(c_val)) / scale
            if rel_err <= _EQ_TOL:
                return _ok(float(rel_err))
            return _fail(float(rel_err))
    except Exception:
        return _fail()


def verify_special_derivative(
    expr_sp: Any,
    var: sp.Symbol,
    candidate_sp: Any,
) -> VerificationResult:
    """Verify d/dx special_expr == candidate symbolically and with 55-digit mp.diff."""
    try:
        expr_u, cand_u, all_syms = _unify_free_symbols(expr_sp, candidate_sp)
        v_sym = next((s for s in all_syms if s.name == var.name), var)
        expected = sp.diff(expr_u, v_sym)
        sym_res = verify_special_equality(expected, cand_u)
        if sym_res.status != "passed":
            return _fail()
        with mp.workdps(_WORK_DPS):
            # Also confirm numerically via mpmath central difference when univariate
            other_syms = [s for s in all_syms if s.name != v_sym.name]
            p_subs = {
                s: sp.Float(_PARAM_VALUES[i % len(_PARAM_VALUES)], _WORK_DPS)
                for i, s in enumerate(other_syms)
            }
            e_num = expr_u.subs(p_subs) if p_subs else expr_u
            c_num = cand_u.subs(p_subs) if p_subs else cand_u
            e_fn = sp.lambdify(v_sym, e_num, modules=["mpmath"])
            c_fn = sp.lambdify(v_sym, c_num, modules=["mpmath"])
            max_err = mp.mpf("0")
            for xv in (mp.mpf("1.37"), mp.mpf("2.13")):
                try:
                    d_mp = mp.diff(e_fn, xv)
                    c_mp = c_fn(xv)
                    scale = max(mp.mpf("1"), abs(c_mp))
                    err = abs(d_mp - c_mp) / scale
                    if err > max_err:
                        max_err = err
                    if err > _DIFF_TOL:
                        return _fail(float(err))
                except Exception:
                    continue
            return _ok(float(max_err))
    except Exception:
        return _fail()
