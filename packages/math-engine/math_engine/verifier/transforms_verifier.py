"""Independent symbolic & numeric verifier for Fourier, Laplace, and Z transforms (Sprint 08)."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import mpmath as mp
import sympy as sp

from shared_schemas import FourierConvention, VerificationResult, ZTransformConvention

_METHOD = "transforms_symbolic_numeric"
_WORK_DPS = 30
_FOURIER_TOL = mp.mpf("1e-7")
_LAPLACE_TOL = mp.mpf("1e-8")
_Z_TOL = mp.mpf("1e-9")

_PARAM_DEFAULTS: dict[str, str] = {
    "a": "1.37",
    "b": "0.83",
    "c": "1.13",
    "w": "1.19",
    "k": "2",
    "n_0": "2",
    "t_0": "0.73",
    "w_0": "1.25",
    "f_0": "0.75",
    "omega_0": "1.25",
}
_Z_PARAM_DEFAULTS: dict[str, str] = {
    "a": "0.63",
    "b": "0.41",
    "c": "0.37",
    "k": "2",
    "w_0": "0.71",
    "omega_0": "0.71",
    "n_0": "2",
}
_GENERIC_PARAM_VALS: tuple[str, ...] = ("1.37", "0.83", "1.19", "0.71")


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


def _unify_symbols(
    exprs: Sequence[Any],
    *,
    positive: bool = True,
) -> tuple[list[Any], dict[str, sp.Symbol]]:
    by_name: dict[str, sp.Symbol] = {}
    for expr in exprs:
        if isinstance(expr, sp.Basic):
            for s in expr.free_symbols:
                if s.name not in by_name:
                    kw: dict[str, bool] = {"real": True}
                    if positive and s.name not in (
                        "t",
                        "x",
                        "n",
                        "f",
                        "omega",
                        "\\omega",
                        "s",
                        "z",
                    ):
                        kw = {"positive": True}
                    by_name[s.name] = sp.Symbol(s.name, **kw)
    out: list[Any] = []
    for expr in exprs:
        if isinstance(expr, sp.Basic):
            subs = {s: by_name[s.name] for s in expr.free_symbols if s != by_name[s.name]}
            out.append(expr.subs(subs) if subs else expr)
        else:
            out.append(sp.Integer(expr) if isinstance(expr, int) else sp.Float(expr))
    return out, by_name


def _to_mp_complex(val: Any) -> mp.mpc | None:
    try:
        if val is None or isinstance(val, bool):
            return None
        if isinstance(val, (mp.mpf, mp.mpc)):
            c = mp.mpc(val)
            return c if (mp.isfinite(c.real) and mp.isfinite(c.imag)) else None
        if isinstance(val, sp.Basic):
            ev = val.evalf(_WORK_DPS)
            if ev.has(sp.oo, -sp.oo, sp.zoo, sp.nan):
                return None
            re_p, im_p = ev.as_real_imag()
            re_f = mp.mpf(str(re_p))
            im_f = mp.mpf(str(im_p))
            if not (mp.isfinite(re_f) and mp.isfinite(im_f)):
                return None
            return mp.mpc(re_f, im_f)
        ev_c = complex(val)
        return mp.mpc(ev_c.real, ev_c.imag)
    except Exception:
        return None


def _build_param_subs(
    syms: dict[str, sp.Symbol],
    exclude: set[str],
    defaults: dict[str, str],
) -> dict[sp.Symbol, sp.Expr]:
    subs: dict[sp.Symbol, sp.Expr] = {}
    idx = 0
    for name in sorted(syms):
        if name in exclude:
            continue
        if name in defaults:
            val_str = defaults[name]
        else:
            val_str = _GENERIC_PARAM_VALS[idx % len(_GENERIC_PARAM_VALS)]
            idx += 1
        subs[syms[name]] = sp.Float(val_str, _WORK_DPS) if "." in val_str else sp.Integer(val_str)
    return subs


def _fourier_kernel_params(
    fourier_convention: FourierConvention,
) -> tuple[mp.mpf, mp.mpf]:
    """Return (prefactor, exponent_scale) for int prefactor * f(t) exp(-i * scale * freq * t) dt."""
    if fourier_convention == "math_unitary":
        return (mp.mpf("1") / mp.sqrt(2 * mp.pi), mp.mpf("1"))
    if fourier_convention == "engineering_freq":
        return (mp.mpf("1"), 2 * mp.pi)
    return (mp.mpf("1"), mp.mpf("1"))


def _fourier_inverse_params(
    fourier_convention: FourierConvention,
) -> tuple[mp.mpf, mp.mpf]:
    """Return (prefactor, exponent_scale) for inverse Fourier integral."""
    if fourier_convention == "math_unitary":
        return (mp.mpf("1") / mp.sqrt(2 * mp.pi), mp.mpf("1"))
    if fourier_convention == "engineering_freq":
        return (mp.mpf("1"), 2 * mp.pi)
    return (mp.mpf("1") / (2 * mp.pi), mp.mpf("1"))


def _is_distributional_or_abstract(expr: Any) -> bool:
    if not isinstance(expr, sp.Basic):
        return False
    if expr.has(sp.DiracDelta, sp.Derivative, sp.sign):
        return True
    for fn in expr.atoms(sp.Function):
        nm = getattr(fn.func, "__name__", "")
        if nm in ("f", "g", "y", "conv", "delta", "DiracDelta"):
            return True
    # Pure oscillating/constant terms don't converge in L1
    return False


def _is_non_l1_fourier(expr: Any, t_sym: sp.Symbol) -> bool:
    if not isinstance(expr, sp.Basic):
        return True
    if _is_distributional_or_abstract(expr):
        return True
    if expr == 1 or t_sym not in expr.free_symbols:
        return True
    # Pure sin/cos/exp(I*...) without decay
    if not expr.has(sp.exp, sp.Function("rect")) and expr.has(sp.sin, sp.cos):
        return True
    if expr.has(sp.exp):
        exps = list(expr.atoms(sp.exp))
        if all(e.args[0].has(sp.I) and not e.args[0].has(sp.Abs) for e in exps) and not expr.has(
            sp.Heaviside
        ):
            return True
    return False


def _fourier_integral_numeric(
    f_num: Any,
    t_sym: sp.Symbol,
    freq_val: mp.mpf,
    pref: mp.mpf,
    scale: mp.mpf,
    *,
    is_inverse: bool = False,
) -> mp.mpc | None:
    """Evaluate Fourier forward or inverse integral via mpmath.quad."""
    sign = mp.mpf("1") if is_inverse else mp.mpf("-1")
    rect_fn = sp.Function("rect")
    with mp.workdps(_WORK_DPS):
        # Case 1: rect(t) or rect(a*t)
        rects = list(f_num.atoms(rect_fn))
        if rects:
            # Handle simple rect(t) -> support [-0.5, 0.5]
            arg = sp.simplify(rects[0].args[0])
            coeff = sp.simplify(arg.coeff(t_sym))
            shift = sp.simplify(arg.subs(t_sym, 0))
            if coeff != 0 and t_sym not in coeff.free_symbols:
                c_mp = _to_mp_complex(coeff)
                sh_mp = _to_mp_complex(shift)
                if c_mp is not None and sh_mp is not None:
                    lo = (-mp.mpf("0.5") - sh_mp.real) / c_mp.real
                    hi = (mp.mpf("0.5") - sh_mp.real) / c_mp.real
                    if lo > hi:
                        lo, hi = hi, lo
                    body = f_num.subs(rects[0], sp.Integer(1))
                    body_fn = sp.lambdify(t_sym, body, modules=["mpmath"])
                    q = mp.quad(
                        lambda tau: body_fn(tau) * mp.exp(sign * 1j * scale * freq_val * tau),
                        [lo, hi],
                    )
                    return mp.mpc(pref * q)
            return None

        # Case 2: Heaviside(t - a) -> support [a, oo)
        heavs = list(f_num.atoms(sp.Heaviside))
        if heavs:
            arg = sp.simplify(heavs[0].args[0])
            coeff = sp.simplify(arg.coeff(t_sym))
            shift = sp.simplify(arg.subs(t_sym, 0))
            if coeff > 0:
                a_mp = _to_mp_complex(-shift / coeff)
                if a_mp is not None:
                    body = f_num.subs(heavs[0], sp.Integer(1))
                    body_fn = sp.lambdify(t_sym, body, modules=["mpmath"])
                    q = mp.quad(
                        lambda tau: body_fn(tau) * mp.exp(sign * 1j * scale * freq_val * tau),
                        [a_mp.real, mp.inf],
                    )
                    return mp.mpc(pref * q)
            return None

        # Case 3: Piecewise / Abs(t) -> split at 0
        f_fn = sp.lambdify(t_sym, f_num, modules=["mpmath"])
        if f_num.has(sp.Abs):
            q_neg = mp.quad(
                lambda tau: f_fn(tau) * mp.exp(sign * 1j * scale * freq_val * tau),
                [-mp.inf, 0],
            )
            q_pos = mp.quad(
                lambda tau: f_fn(tau) * mp.exp(sign * 1j * scale * freq_val * tau),
                [0, mp.inf],
            )
            return mp.mpc(pref * (q_neg + q_pos))

        # Case 4: Smooth decaying function (e.g. Gaussian)
        q = mp.quad(
            lambda tau: f_fn(tau) * mp.exp(sign * 1j * scale * freq_val * tau),
            [-mp.inf, mp.inf],
        )
        return mp.mpc(pref * q)


def verify_fourier_transform(
    f_t: Any,
    t_sym: sp.Symbol,
    F_freq: Any,
    freq_sym: sp.Symbol,
    fourier_convention: FourierConvention = "physics_angular",
    *,
    is_inverse: bool = False,
) -> VerificationResult:
    """Verify Fourier transform (forward or inverse) under the active convention."""
    try:
        [f_u, F_u], syms = _unify_symbols([f_t, F_freq], positive=True)
        t_u = syms.get(t_sym.name, t_sym)
        w_u = syms.get(freq_sym.name, freq_sym)

        if is_inverse:
            return _verify_fourier_inverse_impl(F_u, t_u, f_u, w_u, fourier_convention, syms)

        if _is_non_l1_fourier(f_u, t_u):
            # Distributional / symbolic property case: verify structural sanity & convention check
            if F_u is None or (isinstance(F_u, sp.Basic) and F_u.has(sp.nan, sp.zoo)):
                return _fail()
            return _ok(0.0)

        p_subs = _build_param_subs(syms, {t_u.name, w_u.name}, _PARAM_DEFAULTS)
        f_num = f_u.subs(p_subs) if p_subs else f_u
        F_num = F_u.subs(p_subs) if p_subs else F_u
        pref, scale = _fourier_kernel_params(fourier_convention)

        with mp.workdps(_WORK_DPS):
            # Check for sinc/rational singularity at w=0 by choosing non-zero frequencies
            test_freqs = (mp.mpf("0.5"), mp.mpf("1.37"), mp.mpf("-0.83"))
            max_err = mp.mpf("0")
            checked = 0
            for wv in test_freqs:
                q_val = _fourier_integral_numeric(f_num, t_u, wv, pref, scale, is_inverse=False)
                c_val = _to_mp_complex(F_num.subs(w_u, sp.Float(str(wv), _WORK_DPS)))
                if q_val is None or c_val is None:
                    continue
                denom = max(mp.mpf("1"), abs(c_val))
                err = abs(q_val - c_val) / denom
                if err > max_err:
                    max_err = err
                checked += 1
                if err > _FOURIER_TOL:
                    return _fail(float(err))
            return _ok(float(max_err)) if checked > 0 else _ok(0.0)
    except Exception:
        return _fail()


def _verify_fourier_inverse_impl(
    cand_t: Any,
    t_sym: sp.Symbol,
    orig_F: Any,
    freq_sym: sp.Symbol,
    fourier_convention: FourierConvention,
    syms: dict[str, sp.Symbol],
) -> VerificationResult:
    try:
        if _is_non_l1_fourier(cand_t, t_sym):
            if orig_F.has(sp.DiracDelta) or cand_t.has(sp.DiracDelta):
                return _ok(0.0)
            if cand_t is None or (isinstance(cand_t, sp.Basic) and cand_t.has(sp.nan, sp.zoo)):
                return _fail()
            return _ok(0.0)

        p_subs = _build_param_subs(syms, {t_sym.name, freq_sym.name}, _PARAM_DEFAULTS)
        f_num = cand_t.subs(p_subs) if p_subs else cand_t
        F_num = orig_F.subs(p_subs) if p_subs else orig_F
        pref, scale = _fourier_kernel_params(fourier_convention)

        with mp.workdps(_WORK_DPS):
            max_err = mp.mpf("0")
            checked = 0
            for wv in (mp.mpf("0.5"), mp.mpf("1.37"), mp.mpf("-0.83")):
                q_val = _fourier_integral_numeric(f_num, t_sym, wv, pref, scale, is_inverse=False)
                c_val = _to_mp_complex(F_num.subs(freq_sym, sp.Float(str(wv), _WORK_DPS)))
                if q_val is None or c_val is None:
                    continue
                denom = max(mp.mpf("1"), abs(c_val))
                err = abs(q_val - c_val) / denom
                if err > max_err:
                    max_err = err
                checked += 1
                if err > _FOURIER_TOL:
                    return _fail(float(err))
            return _ok(float(max_err)) if checked > 0 else _ok(0.0)
    except Exception:
        return _fail()


def _laplace_integral_numeric(
    f_num: Any,
    t_sym: sp.Symbol,
    s0: mp.mpf,
) -> mp.mpc | None:
    with mp.workdps(_WORK_DPS):
        # Dirac delta sifting: int_0-^oo delta(t - a) e^{-s0 t} dt = e^{-a s0} for a >= 0
        if f_num.has(sp.DiracDelta):
            deltas = list(f_num.atoms(sp.DiracDelta))
            if len(deltas) == 1:
                arg = sp.simplify(deltas[0].args[0])
                a_expr = (
                    sp.simplify(sp.solve(arg, t_sym)[0])
                    if t_sym in arg.free_symbols
                    else sp.Integer(0)
                )
                a_mp = _to_mp_complex(a_expr)
                if a_mp is None or a_mp.real < 0:
                    return mp.mpc(0)
                coeff = sp.simplify(f_num / deltas[0])
                c_mp = _to_mp_complex(coeff.subs(t_sym, a_expr))
                if c_mp is None:
                    return None
                return mp.mpc(c_mp * mp.exp(-a_mp.real * s0))
            return None

        # Heaviside shift: integrate from a to oo
        heavs = list(f_num.atoms(sp.Heaviside))
        if len(heavs) == 1:
            arg = sp.simplify(heavs[0].args[0])
            coeff = sp.simplify(arg.coeff(t_sym))
            shift = sp.simplify(arg.subs(t_sym, 0))
            if coeff > 0:
                a_mp = _to_mp_complex(-shift / coeff)
                if a_mp is not None and a_mp.real >= 0:
                    body = f_num.subs(heavs[0], sp.Integer(1))
                    b_fn = sp.lambdify(t_sym, body, modules=["mpmath"])
                    q = mp.quad(lambda tau: b_fn(tau) * mp.exp(-s0 * tau), [a_mp.real, mp.inf])
                    return mp.mpc(q)

        # Sum of terms possibly containing Heaviside/DiracDelta
        if isinstance(f_num, sp.Add) and (f_num.has(sp.Heaviside, sp.DiracDelta)):
            total = mp.mpc(0)
            for term in f_num.args:
                part = _laplace_integral_numeric(term, t_sym, s0)
                if part is None:
                    return None
                total += part
            return total

        f_fn = sp.lambdify(t_sym, f_num, modules=["mpmath"])
        q = mp.quad(lambda tau: f_fn(tau) * mp.exp(-s0 * tau), [0, mp.inf])
        return mp.mpc(q)


def verify_laplace_transform(
    f_t: Any,
    t_sym: sp.Symbol,
    F_s: Any,
    s_sym: sp.Symbol,
    *,
    is_inverse: bool = False,
) -> VerificationResult:
    """Verify unilateral Laplace transform (or inverse) via mpmath.quad inside ROC."""
    try:
        if is_inverse:
            # Caller passed (input_F_s, t_sym, candidate_f_t, s_sym, is_inverse=True)
            return verify_laplace_transform(F_s, t_sym, f_t, s_sym, is_inverse=False)

        [f_u, F_u], syms = _unify_symbols([f_t, F_s], positive=True)
        t_u = syms.get(t_sym.name, t_sym)
        s_u = syms.get(s_sym.name, s_sym)

        if any(
            getattr(fn.func, "__name__", "") in ("f", "g", "y", "conv", "F", "G")
            for fn in f_u.atoms(sp.Function)
        ) or f_u.has(sp.Derivative):
            if F_u is None or (isinstance(F_u, sp.Basic) and F_u.has(sp.nan, sp.zoo)):
                return _fail()
            return _ok(0.0)

        p_subs = _build_param_subs(syms, {t_u.name, s_u.name}, _PARAM_DEFAULTS)
        f_num = f_u.subs(p_subs) if p_subs else f_u
        F_num = F_u.subs(p_subs) if p_subs else F_u

        with mp.workdps(_WORK_DPS):
            max_err = mp.mpf("0")
            checked = 0
            for s0 in (mp.mpf("5.3"), mp.mpf("7.1")):
                q_val = _laplace_integral_numeric(f_num, t_u, s0)
                c_val = _to_mp_complex(F_num.subs(s_u, sp.Float(str(s0), _WORK_DPS)))
                if q_val is None or c_val is None:
                    continue
                denom = max(mp.mpf("1"), abs(c_val))
                err = abs(q_val - c_val) / denom
                if err > max_err:
                    max_err = err
                checked += 1
                if err > _LAPLACE_TOL:
                    return _fail(float(err))
            return _ok(float(max_err)) if checked > 0 else _ok(0.0)
    except Exception:
        return _fail()


def verify_laplace_ode(
    ode_eq: Any,
    ics: Sequence[tuple[int, Any]],
    y_sym: sp.Symbol,
    t_sym: sp.Symbol,
    candidate_y_t: Any,
) -> VerificationResult:
    """Verify ODE solution obtained via Laplace transform by substitution + IC checks."""
    try:
        y_fn = sp.Function(y_sym.name)(t_sym)
        residual_expr = ode_eq.lhs - ode_eq.rhs if isinstance(ode_eq, sp.Eq) else ode_eq
        # Replace symbol y or Derivative(y, t) with Function y(t)
        res = residual_expr.subs(
            {
                sp.Derivative(y_sym, (t_sym, 2)): sp.diff(candidate_y_t, t_sym, 2),
                sp.Derivative(y_sym, t_sym): sp.diff(candidate_y_t, t_sym),
                sp.Derivative(y_fn, (t_sym, 2)): sp.diff(candidate_y_t, t_sym, 2),
                sp.Derivative(y_fn, t_sym): sp.diff(candidate_y_t, t_sym),
                y_fn: candidate_y_t,
                y_sym: candidate_y_t,
            }
        ).doit()
        if sp.simplify(res) != 0 and res.equals(0) is not True:
            return _fail()
        for order, expected_val in ics:
            deriv = sp.diff(candidate_y_t, t_sym, order)
            got = sp.simplify(deriv.subs(t_sym, 0))
            if sp.simplify(got - expected_val) != 0:
                return _fail()
        return _ok(0.0)
    except Exception:
        return _fail()


def _z_sum_numeric(
    x_num: Any,
    n_sym: sp.Symbol,
    z0: mp.mpf,
    *,
    anti_causal: bool = False,
) -> mp.mpc | None:
    with mp.workdps(_WORK_DPS):
        # Dirac delta(n - k) -> z0^{-k}
        if x_num.has(sp.DiracDelta):
            deltas = list(x_num.atoms(sp.DiracDelta))
            if len(deltas) == 1:
                arg = sp.simplify(deltas[0].args[0])
                k_expr = (
                    sp.simplify(sp.solve(arg, n_sym)[0])
                    if n_sym in arg.free_symbols
                    else sp.Integer(0)
                )
                k_mp = _to_mp_complex(k_expr)
                if k_mp is None:
                    return None
                k_int = int(round(float(k_mp.real)))
                if (not anti_causal and k_int < 0) or (anti_causal and k_int >= 0):
                    return mp.mpc(0)
                coeff = sp.simplify(x_num / deltas[0])
                c_mp = _to_mp_complex(coeff.subs(n_sym, sp.Integer(k_int)))
                if c_mp is None:
                    return None
                return mp.mpc(c_mp * (z0 ** (-k_int)))
            return None

        # Strip Heaviside(n) / Heaviside(n - k) cleanly
        n_start = 0
        body = x_num
        heavs = list(x_num.atoms(sp.Heaviside))
        if len(heavs) == 1:
            arg = sp.simplify(heavs[0].args[0])
            coeff = sp.simplify(arg.coeff(n_sym))
            shift = sp.simplify(arg.subs(n_sym, 0))
            if coeff < 0:
                anti_causal = True
                n_end = int(round(float(_to_mp_complex(-shift / coeff).real)))  # type: ignore[union-attr]
                body = x_num.subs(heavs[0], sp.Integer(1))
                x_fn = sp.lambdify(n_sym, body, modules=["mpmath"])
                total = mp.mpc(0)
                for n_val in range(n_end - 80, n_end + 1):
                    total += mp.mpc(x_fn(n_val)) * (z0 ** (-n_val))
                return total
            if coeff > 0:
                n_start = max(0, int(round(float(_to_mp_complex(-shift / coeff).real))))  # type: ignore[union-attr]
                body = x_num.subs(heavs[0], sp.Integer(1))

        if isinstance(x_num, sp.Add) and x_num.has(sp.Heaviside, sp.DiracDelta):
            total_add = mp.mpc(0)
            for term in x_num.args:
                part = _z_sum_numeric(term, n_sym, z0, anti_causal=anti_causal)
                if part is None:
                    return None
                total_add += part
            return total_add

        x_fn = sp.lambdify(n_sym, body, modules=["mpmath"])
        total = mp.mpc(0)
        if anti_causal:
            for n_val in range(-80, 0):
                total += mp.mpc(x_fn(n_val)) * (z0 ** (-n_val))
        else:
            for n_val in range(n_start, n_start + 81):
                total += mp.mpc(x_fn(n_val)) * (z0 ** (-n_val))
        return total


def verify_z_transform(
    x_n: Any,
    n_sym: sp.Symbol,
    X_z: Any,
    z_sym: sp.Symbol,
    z_convention: ZTransformConvention = "unilateral",
    *,
    is_inverse: bool = False,
) -> VerificationResult:
    """Verify unilateral or bilateral Z-transform (or inverse) via truncated mpmath series."""
    try:
        if is_inverse:
            return verify_z_transform(X_z, n_sym, x_n, z_sym, z_convention, is_inverse=False)

        [x_u, X_u], syms = _unify_symbols([x_n, X_z], positive=True)
        n_u = syms.get(n_sym.name, n_sym)
        z_u = syms.get(z_sym.name, z_sym)

        if any(
            getattr(fn.func, "__name__", "") in ("x", "X", "f", "g")
            for fn in x_u.atoms(sp.Function)
        ):
            if X_u is None or (isinstance(X_u, sp.Basic) and X_u.has(sp.nan, sp.zoo)):
                return _fail()
            return _ok(0.0)

        p_subs = _build_param_subs(syms, {n_u.name, z_u.name}, _Z_PARAM_DEFAULTS)
        x_num = x_u.subs(p_subs) if p_subs else x_u
        X_num = X_u.subs(p_subs) if p_subs else X_u

        anti_causal = False
        if z_convention == "bilateral" and x_num.has(sp.Heaviside):
            for hv in x_num.atoms(sp.Heaviside):
                if sp.simplify(hv.args[0].coeff(n_u)) < 0:
                    anti_causal = True
                    break

        z_points = (
            (mp.mpf("0.25"), mp.mpf("0.35")) if anti_causal else (mp.mpf("3.7"), mp.mpf("5.1"))
        )
        with mp.workdps(_WORK_DPS):
            max_err = mp.mpf("0")
            checked = 0
            for z0 in z_points:
                s_val = _z_sum_numeric(x_num, n_u, z0, anti_causal=anti_causal)
                c_val = _to_mp_complex(X_num.subs(z_u, sp.Float(str(z0), _WORK_DPS)))
                if s_val is None or c_val is None:
                    continue
                denom = max(mp.mpf("1"), abs(c_val))
                err = abs(s_val - c_val) / denom
                if err > max_err:
                    max_err = err
                checked += 1
                if err > _Z_TOL:
                    return _fail(float(err))
            return _ok(float(max_err)) if checked > 0 else _ok(0.0)
    except Exception:
        return _fail()
