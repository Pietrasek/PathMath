"""Independent symbolic and high-precision mpmath verifier for multivariable calculus."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import mpmath as mp
import sympy as sp

from shared_schemas import VerificationResult

_METHOD = "multivar_symbolic_numeric"
_TEST_POINT_SETS: tuple[dict[str, float], ...] = (
    {"default": 0.37, "0": 0.37, "1": 0.73, "2": 1.13, "3": 0.53, "4": 0.83},
    {"default": 0.61, "0": 0.61, "1": -0.43, "2": 0.89, "3": 0.71, "4": -0.29},
)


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


def _point_map(vars_seq: Sequence[sp.Symbol], idx: int) -> dict[sp.Symbol, mp.mpf]:
    cfg = _TEST_POINT_SETS[idx % len(_TEST_POINT_SETS)]
    res: dict[sp.Symbol, mp.mpf] = {}
    for i, sym in enumerate(vars_seq):
        raw = cfg.get(str(i), cfg["default"] + 0.17 * i)
        res[sym] = mp.mpf(str(raw))
    return res


def _extra_sym_map(
    exprs: Sequence[Any], bound: set[sp.Symbol], idx: int
) -> dict[sp.Symbol, mp.mpf]:
    extras: set[sp.Symbol] = set()
    for expr in exprs:
        if isinstance(expr, sp.Basic):
            extras.update(expr.free_symbols)
    free = sorted(extras - bound, key=lambda s: s.name)
    res: dict[sp.Symbol, mp.mpf] = {}
    for i, sym in enumerate(free):
        res[sym] = mp.mpf(str(0.41 + 0.19 * (i + idx)))
    return res


def _eval_mp(expr: Any, subs_map: dict[sp.Symbol, mp.mpf]) -> mp.mpc | mp.mpf | None:
    try:
        sp_subs = {k: sp.Float(str(v), 50) for k, v in subs_map.items()}
        val = expr.subs(sp_subs).evalf(50)
        if val.has(sp.oo, -sp.oo, sp.zoo, sp.nan):
            return None
        re_p, im_p = val.as_real_imag()
        re_f = mp.mpf(str(re_p))
        im_f = mp.mpf(str(im_p))
        if not (mp.isfinite(re_f) and mp.isfinite(im_f)):
            return None
        return re_f if abs(im_f) < mp.mpf("1e-35") else mp.mpc(re_f, im_f)
    except Exception:
        return None


def _fd_partial_first(
    expr: Any,
    var: sp.Symbol,
    subs_map: dict[sp.Symbol, mp.mpf],
    h: mp.mpf,
) -> mp.mpc | mp.mpf | None:
    """4th-order central finite difference: (-f(x+2h)+8f(x+h)-8f(x-h)+f(x-2h)) / (12h)."""
    x0 = subs_map[var]
    vals = []
    for k in (2, 1, -1, -2):
        pt = dict(subs_map)
        pt[var] = x0 + k * h
        v = _eval_mp(expr, pt)
        if v is None:
            return None
        vals.append(v)
    return (-vals[0] + 8 * vals[1] - 8 * vals[2] + vals[3]) / (12 * h)


def _fd_partial(
    expr: Any,
    vars_seq: Sequence[sp.Symbol],
    subs_map: dict[sp.Symbol, mp.mpf],
    h: mp.mpf,
) -> mp.mpc | mp.mpf | None:
    """Compute arbitrary-order finite difference recursively with step h."""
    if not vars_seq:
        return _eval_mp(expr, subs_map)
    if len(vars_seq) == 1:
        return _fd_partial_first(expr, vars_seq[0], subs_map, h)
    var = vars_seq[-1]
    rest = vars_seq[:-1]
    x0 = subs_map[var]
    vals = []
    for k in (2, 1, -1, -2):
        pt = dict(subs_map)
        pt[var] = x0 + k * h
        v = _fd_partial(expr, rest, pt, h)
        if v is None:
            return None
        vals.append(v)
    return (-vals[0] + 8 * vals[1] - 8 * vals[2] + vals[3]) / (12 * h)


def _exprs_symbolically_equal(lhs: Any, rhs: Any) -> bool:
    try:
        if lhs == rhs:
            return True
        if sp.simplify(lhs - rhs) == 0:
            return True
        if sp.simplify(sp.trigsimp(lhs - rhs)) == 0:
            return True
        eq = (lhs - rhs).equals(0)
        return eq is True
    except Exception:
        return False


def _numeric_check_partial(
    expr: Any,
    diff_vars: Sequence[sp.Symbol],
    candidate: Any,
    all_vars: Sequence[sp.Symbol],
) -> tuple[bool, float]:
    """Compare high-precision finite difference against candidate at deterministic points."""
    order = len(diff_vars)
    if order == 0:
        return (True, 0.0)
    with mp.workdps(50):
        h = mp.mpf("1e-5") if order == 1 else mp.mpf("1e-3") if order == 2 else mp.mpf("1e-2")
        tol = mp.mpf("1e-12") if order == 1 else mp.mpf("1e-7") if order == 2 else mp.mpf("1e-4")
        max_err = mp.mpf("0")
        checked = 0
        for idx in range(len(_TEST_POINT_SETS)):
            pt = _point_map(all_vars, idx)
            pt.update(_extra_sym_map([expr, candidate], set(all_vars), idx))
            # Avoid singularities near 0 for logs/reciprocals by shifting if needed
            fd_val = _fd_partial(expr, diff_vars, pt, h)
            cand_val = _eval_mp(candidate, pt)
            if fd_val is None or cand_val is None:
                continue
            err = abs(fd_val - cand_val)
            scale = max(mp.mpf("1"), abs(cand_val))
            rel_err = err / scale
            if rel_err > max_err:
                max_err = rel_err
            checked += 1
            if rel_err > tol:
                return (False, float(rel_err))
        return (True, float(max_err) if checked > 0 else 0.0)


def verify_partial_derivative(
    expr: Any,
    diff_vars: Sequence[sp.Symbol],
    candidate: Any,
    all_vars: Sequence[sp.Symbol] | None = None,
) -> VerificationResult:
    """Verify d^k expr / (d v_1 ... d v_k) == candidate symbolically and numerically."""
    try:
        expected = sp.diff(expr, *diff_vars)
        if not _exprs_symbolically_equal(expected, candidate):
            return _fail()
        vars_pool = list(
            all_vars if all_vars is not None else sorted(set(diff_vars), key=lambda s: s.name)
        )
        ok, max_err = _numeric_check_partial(expr, list(diff_vars), candidate, vars_pool)
        return _ok(max_err) if ok else _fail(max_err)
    except Exception:
        return _fail()


def verify_gradient(
    expr: Any,
    vars_seq: Sequence[sp.Symbol],
    grad_components: Sequence[Any],
) -> VerificationResult:
    """Verify each component of grad(f) symbolically and numerically."""
    try:
        if len(vars_seq) != len(grad_components):
            return _fail()
        max_err = 0.0
        for v, comp in zip(vars_seq, grad_components, strict=True):
            res = verify_partial_derivative(expr, [v], comp, all_vars=vars_seq)
            if res.status != "passed":
                return res
            if res.numeric_max_error is not None and res.numeric_max_error > max_err:
                max_err = res.numeric_max_error
        return _ok(max_err)
    except Exception:
        return _fail()


def verify_divergence(
    field_components: Sequence[Any],
    vars_seq: Sequence[sp.Symbol],
    div_candidate: Any,
) -> VerificationResult:
    """Verify div(F) = sum dF_i/dx_i symbolically and numerically."""
    try:
        if len(field_components) != len(vars_seq):
            return _fail()
        expected = sum(
            sp.diff(f_i, v_i) for f_i, v_i in zip(field_components, vars_seq, strict=True)
        )
        if not _exprs_symbolically_equal(expected, div_candidate):
            return _fail()
        with mp.workdps(50):
            h = mp.mpf("1e-5")
            tol = mp.mpf("1e-12")
            max_err = mp.mpf("0")
            for idx in range(len(_TEST_POINT_SETS)):
                pt = _point_map(vars_seq, idx)
                pt.update(_extra_sym_map([*field_components, div_candidate], set(vars_seq), idx))
                fd_sum: mp.mpc | mp.mpf = mp.mpf("0")
                valid = True
                for f_i, v_i in zip(field_components, vars_seq, strict=True):
                    d_i = _fd_partial_first(f_i, v_i, pt, h)
                    if d_i is None:
                        valid = False
                        break
                    fd_sum = fd_sum + d_i
                cand_val = _eval_mp(div_candidate, pt)
                if not valid or cand_val is None:
                    continue
                rel_err = abs(fd_sum - cand_val) / max(mp.mpf("1"), abs(cand_val))
                if rel_err > max_err:
                    max_err = rel_err
                if rel_err > tol:
                    return _fail(float(rel_err))
            return _ok(float(max_err))
    except Exception:
        return _fail()


def verify_curl(
    field_components: Sequence[Any],
    vars_seq: Sequence[sp.Symbol],
    curl_components: Sequence[Any],
) -> VerificationResult:
    """Verify curl(F) in 3D symbolically and numerically."""
    try:
        if len(field_components) != 3 or len(vars_seq) != 3 or len(curl_components) != 3:
            return _fail()
        fx, fy, fz = field_components
        x, y, z = vars_seq
        expected = [
            sp.diff(fz, y) - sp.diff(fy, z),
            sp.diff(fx, z) - sp.diff(fz, x),
            sp.diff(fy, x) - sp.diff(fx, y),
        ]
        for exp_c, act_c in zip(expected, curl_components, strict=True):
            if not _exprs_symbolically_equal(exp_c, act_c):
                return _fail()
        pairs = [(fz, y, fy, z), (fx, z, fz, x), (fy, x, fx, y)]
        with mp.workdps(50):
            h = mp.mpf("1e-5")
            tol = mp.mpf("1e-12")
            max_err = mp.mpf("0")
            for idx in range(len(_TEST_POINT_SETS)):
                pt = _point_map(vars_seq, idx)
                pt.update(_extra_sym_map([*field_components, *curl_components], set(vars_seq), idx))
                for (p1, v1, p2, v2), act_c in zip(pairs, curl_components, strict=True):
                    d1 = _fd_partial_first(p1, v1, pt, h)
                    d2 = _fd_partial_first(p2, v2, pt, h)
                    cand = _eval_mp(act_c, pt)
                    if d1 is None or d2 is None or cand is None:
                        continue
                    rel_err = abs((d1 - d2) - cand) / max(mp.mpf("1"), abs(cand))
                    if rel_err > max_err:
                        max_err = rel_err
                    if rel_err > tol:
                        return _fail(float(rel_err))
            return _ok(float(max_err))
    except Exception:
        return _fail()


def verify_jacobian(
    funcs: Sequence[Any],
    vars_seq: Sequence[sp.Symbol],
    jac_matrix: sp.MatrixBase,
    det_candidate: Any | None = None,
) -> VerificationResult:
    """Verify every Jacobian entry J[i, j] = df_i/dx_j and optional determinant."""
    try:
        if jac_matrix.rows != len(funcs) or jac_matrix.cols != len(vars_seq):
            return _fail()
        max_err = 0.0
        for i, f_i in enumerate(funcs):
            for j, v_j in enumerate(vars_seq):
                res = verify_partial_derivative(f_i, [v_j], jac_matrix[i, j], all_vars=vars_seq)
                if res.status != "passed":
                    return res
                if res.numeric_max_error is not None and res.numeric_max_error > max_err:
                    max_err = res.numeric_max_error
        if det_candidate is not None:
            if jac_matrix.rows != jac_matrix.cols:
                return _fail()
            if not _exprs_symbolically_equal(jac_matrix.det(), det_candidate):
                return _fail()
        return _ok(max_err)
    except Exception:
        return _fail()


def classify_sylvester(hessian_at_pt: sp.MatrixBase) -> tuple[list[Any], str]:
    """Compute leading principal minors Delta_1..Delta_n and classify via Sylvester's criterion."""
    n = hessian_at_pt.rows
    minors = [sp.simplify(hessian_at_pt[:k, :k].det()) for k in range(1, n + 1)]
    if all(m.is_real is True for m in minors):
        if all(m > 0 for m in minors):
            return (minors, "min")
        if all(((-1) ** k) * m > 0 for k, m in enumerate(minors, start=1)):
            return (minors, "max")
    # Fall back to exact real eigenvalues for indefinite/semi-definite discrimination
    try:
        eigs = [sp.re(ev) for ev in hessian_at_pt.eigenvals()]
        has_pos = any(sp.simplify(ev) > 0 for ev in eigs if ev.is_real)
        has_neg = any(sp.simplify(ev) < 0 for ev in eigs if ev.is_real)
        if has_pos and has_neg:
            return (minors, "saddle")
        if n == 2 and minors[1].is_real is True and minors[1] < 0:
            return (minors, "saddle")
    except Exception:
        pass
    return (minors, "inconclusive")


def verify_hessian_extrema(
    expr: Any,
    vars_seq: Sequence[sp.Symbol],
    hessian_mat: sp.MatrixBase,
    stationary_results: Sequence[tuple[dict[sp.Symbol, Any], Sequence[Any], str]] | None = None,
) -> VerificationResult:
    """Verify Hessian entries, grad(f)(P_0)=0, leading principal minors, and classification."""
    try:
        n = len(vars_seq)
        if hessian_mat.shape != (n, n):
            return _fail()
        max_err = 0.0
        for i in range(n):
            for j in range(n):
                res = verify_partial_derivative(
                    expr, [vars_seq[i], vars_seq[j]], hessian_mat[i, j], all_vars=vars_seq
                )
                if res.status != "passed":
                    return res
                if res.numeric_max_error is not None and res.numeric_max_error > max_err:
                    max_err = res.numeric_max_error
        if stationary_results is not None:
            grad = [sp.diff(expr, v) for v in vars_seq]
            for pt_map, claimed_minors, claimed_label in stationary_results:
                for g_i in grad:
                    if sp.simplify(g_i.subs(pt_map)) != 0:
                        return _fail()
                h_at = hessian_mat.subs(pt_map)
                true_minors, true_label = classify_sylvester(h_at)
                if len(claimed_minors) != len(true_minors):
                    return _fail()
                for cm, tm in zip(claimed_minors, true_minors, strict=True):
                    if not _exprs_symbolically_equal(cm, tm):
                        return _fail()
                if claimed_label != true_label:
                    return _fail()
        return _ok(max_err)
    except Exception:
        return _fail()


def verify_multivar_taylor(
    expr: Any,
    vars_seq: Sequence[sp.Symbol],
    center: Sequence[Any],
    order: int,
    poly_candidate: Any,
) -> VerificationResult:
    """Verify every mixed partial derivative up to `order` matches at center + numeric check."""
    try:
        center_map = dict(zip(vars_seq, center, strict=True))
        n = len(vars_seq)

        def _check_multi_index(idx_list: list[int], total: int) -> bool:
            if len(idx_list) == n:
                diff_args: list[sp.Symbol] = []
                for sym, cnt in zip(vars_seq, idx_list, strict=True):
                    diff_args.extend([sym] * cnt)
                if not diff_args:
                    v_exp = sp.simplify(expr.subs(center_map))
                    v_act = sp.simplify(poly_candidate.subs(center_map))
                else:
                    v_exp = sp.simplify(sp.diff(expr, *diff_args).subs(center_map))
                    v_act = sp.simplify(sp.diff(poly_candidate, *diff_args).subs(center_map))
                return _exprs_symbolically_equal(v_exp, v_act)
            for k in range(order - total + 1):
                if not _check_multi_index([*idx_list, k], total + k):
                    return False
            return True

        if not _check_multi_index([], 0):
            return _fail()

        # Numeric proximity check at center + small displacement
        with mp.workdps(50):
            eps = mp.mpf("1e-4")
            pt = {
                v: (
                    mp.mpf(str(float(c.evalf(50))))
                    if isinstance(c, sp.Basic)
                    else mp.mpf(str(float(c)))
                )
                + eps * mp.mpf(str(0.7 + 0.3 * i))
                for i, (v, c) in enumerate(zip(vars_seq, center, strict=True))
            }
            v_f = _eval_mp(expr, pt)
            v_p = _eval_mp(poly_candidate, pt)
            if v_f is not None and v_p is not None:
                err = abs(v_f - v_p) / max(mp.mpf("1"), abs(v_f))
                # Error for order N Taylor at distance eps should be O(eps^{N+1})
                bound = (eps ** (order + 1)) * mp.mpf("1e3")
                if err > max(bound, mp.mpf("1e-12")):
                    return _fail(float(err))
                return _ok(float(err))
        return _ok(0.0)
    except Exception:
        return _fail()
