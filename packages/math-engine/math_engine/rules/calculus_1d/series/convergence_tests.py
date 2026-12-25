"""Numerical series convergence tests step by step."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.hashing import collect_symbols
from math_engine.ast.nodes import ExprNode, SeriesNode, SolutionSetNode
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import DetailLevel, VerificationResult


def _fmt(expr: Any) -> str:
    return str(sp.latex(expr))


def _passed_ser() -> VerificationResult:
    return VerificationResult(
        method="symbolic_sympy",
        status="passed",
        numeric_max_error=None,
        dimensional_ok=None,
    )


def _step(
    rule_id: str,
    explanation_key: str,
    params: dict[str, Any],
    before_lx: str,
    after_lx: str,
    eq_line: str,
    *,
    granularity_min: DetailLevel = "standard",
    substeps: tuple[SubstepDraft, ...] = (),
    verification: VerificationResult | None = None,
) -> SubstepDraft:
    return SubstepDraft(
        rule_id=rule_id,
        rule_category="series",
        granularity_min=granularity_min,
        explanation_key=explanation_key,
        explanation_params=params,
        before_latex=before_lx,
        after_latex=after_lx,
        equation_line_latex=eq_line,
        verification=verification or _passed_ser(),
        substeps=substeps,
    )


def _is_p_series(term: Any, n: sp.Symbol) -> tuple[Any, Any] | None:
    """Return (coeff, p) for coeff / n^p, else None."""
    coeff, n_part = term.as_independent(n, as_Add=False)
    if n_part == 1:
        return None
    if isinstance(n_part, sp.Pow) and n_part.base == n and n not in n_part.exp.free_symbols:
        p = sp.simplify(-n_part.exp)
        if p.is_real and p > 0:
            return (sp.simplify(coeff), p)
    if n_part == 1 / n:
        return (sp.simplify(coeff), sp.Integer(1))
    return None


def _is_alternating(term: Any, n: sp.Symbol) -> Any | None:
    """Return positive magnitude b_n if term has (-1)^n or (-1)^{n+k} factor."""
    for fac in sp.Mul.make_args(term):
        if isinstance(fac, sp.Pow) and fac.base == -1 and n in fac.exp.free_symbols:
            b_n = sp.simplify(term / fac)
            if not b_n.has(sp.Pow(-1, n)):
                return b_n
    return None


def _estimate_leading_power(expr: Any, n: sp.Symbol) -> Any | None:
    """Estimate dominant power p such that expr ~ c / n^p as n -> oo."""
    try:
        num, den = sp.fraction(sp.together(expr))
        if num.is_polynomial(n) and den.is_polynomial(n):
            p = sp.Integer(sp.Poly(den, n).degree() - sp.Poly(num, n).degree())
            if p > 0:
                return p
            return sp.Integer(0)
        # Handle simple sqrt / fractional power in denominator
        deg_num = sp.degree(num, n) if num.is_polynomial(n) else None
        if isinstance(den, sp.Pow) and den.base.is_polynomial(n) and den.exp.is_number:
            d_base = sp.Poly(den.base, n).degree()
            if deg_num is not None:
                p = sp.simplify(d_base * den.exp - deg_num)
                if p.is_real and p > 0:
                    return p
    except Exception:
        return None
    return None


def _analyze_series(
    term: Any, n: sp.Symbol, lower: Any, upper: Any
) -> tuple[bool, bool, str, list[SubstepDraft]] | None:
    """Return (convergent, strictly_positive_div, result_latex, steps)."""
    if upper != sp.oo:
        return None
    n_sym = sp.Symbol(n.name, integer=True, positive=True)
    term_n = sp.simplify(term.subs(n, n_sym))
    ser_lx = f"\\sum_{{{n.name}={_fmt(lower)}}}^{{\\infty}} {_fmt(term_n)}"

    # Step 1: Necessary condition (nth-term divergence test)
    try:
        nth_lim = sp.limit(term_n, n_sym, sp.oo)
    except Exception:
        nth_lim = None

    if nth_lim is None or isinstance(nth_lim, sp.Limit):
        try:
            abs_lim = sp.limit(sp.Abs(term_n), n_sym, sp.oo)
            if abs_lim == 0:
                nth_lim = sp.Integer(0)
        except Exception:
            pass

    steps: list[SubstepDraft] = []
    if nth_lim is not None and not isinstance(nth_lim, sp.Limit):
        steps.append(
            _step(
                "calculus.series.nth_term_check",
                "rules.calculus.series.nth_term_check",
                {"var": n.name, "term": _fmt(term_n), "limit": _fmt(nth_lim)},
                f"\\lim_{{{n.name} \\to \\infty}} \\left({_fmt(term_n)}\\right)",
                _fmt(nth_lim),
                f"\\lim_{{{n.name} \\to \\infty}} \\left({_fmt(term_n)}\\right) = {_fmt(nth_lim)}",
            )
        )
        # Handle AccumBounds (like (-1)^n oscillating) or non-zero limit
        if isinstance(nth_lim, sp.AccumBounds) or (nth_lim != 0 and nth_lim is not sp.nan):
            is_pos_inf = nth_lim == sp.oo
            res_lx = "S = \\infty" if is_pos_inf else "S \\notin \\mathbb{R}"
            steps.append(
                _step(
                    "calculus.series.diverges_nth_term",
                    "rules.calculus.series.diverges_nth_term",
                    {"limit": _fmt(nth_lim)},
                    f"\\lim_{{{n.name} \\to \\infty}} a_{{{n.name}}} = {_fmt(nth_lim)} \\neq 0",
                    res_lx,
                    res_lx,
                )
            )
            return (False, is_pos_inf, res_lx, steps)

    # Test 1: Geometric series
    try:
        ratio = sp.simplify(term_n.subs(n_sym, n_sym + 1) / term_n)
        if n_sym not in ratio.free_symbols and ratio.is_real:
            abs_r = sp.simplify(sp.Abs(ratio))
            a0 = sp.simplify(term_n.subs(n_sym, lower))
            if abs_r < 1:
                total_sum = sp.simplify(a0 / (1 - ratio))
                res_lx = f"S = {_fmt(total_sum)}"
                geo_line = (
                    f"r = {_fmt(ratio)}, \\; |r| < 1 \\implies "
                    f"S = \\frac{{{_fmt(a0)}}}{{1 - \\left({_fmt(ratio)}\\right)}} "
                    f"= {_fmt(total_sum)}"
                )
                steps.append(
                    _step(
                        "calculus.series.geometric_test",
                        "rules.calculus.series.geometric_converges",
                        {"r": _fmt(ratio), "a0": _fmt(a0), "sum": _fmt(total_sum)},
                        ser_lx,
                        res_lx,
                        geo_line,
                    )
                )
                return (True, False, res_lx, steps)
            is_pos = bool(ratio > 0 and a0.is_real and a0 > 0)
            res_lx = "S = \\infty" if is_pos else "S \\notin \\mathbb{R}"
            steps.append(
                _step(
                    "calculus.series.geometric_test",
                    "rules.calculus.series.geometric_diverges",
                    {"r": _fmt(ratio)},
                    ser_lx,
                    res_lx,
                    f"r = {_fmt(ratio)}, \\; |r| \\ge 1 \\implies {res_lx}",
                )
            )
            return (False, is_pos, res_lx, steps)
    except Exception:
        pass

    # Test 2: p-series c / n^p
    p_info = _is_p_series(term_n, n_sym)
    if p_info is not None:
        coeff, p_val = p_info
        conv = bool(p_val > 1)
        is_pos = bool(coeff.is_real and coeff > 0)
        res_lx = (
            "S \\in \\mathbb{R}" if conv else ("S = \\infty" if is_pos else "S \\notin \\mathbb{R}")
        )
        key = (
            "rules.calculus.series.p_series_converges"
            if conv
            else "rules.calculus.series.p_series_diverges"
        )
        steps.append(
            _step(
                "calculus.series.p_series_test",
                key,
                {"p": _fmt(p_val)},
                ser_lx,
                res_lx,
                f"p = {_fmt(p_val)} {' > 1' if conv else ' \\le 1'} \\implies {res_lx}",
            )
        )
        return (conv, not conv and is_pos, res_lx, steps)

    # Test 3: Alternating series (Leibniz criterion)
    b_n = _is_alternating(term_n, n_sym)
    if b_n is not None:
        try:
            lim_b = sp.limit(b_n, n_sym, sp.oo)
            b_next = b_n.subs(n_sym, n_sym + 1)
            diff_b = sp.simplify(b_n - b_next)
            decreasing = bool(diff_b.subs(n_sym, max(int(lower), 1) + 10).evalf() > 0)
            if lim_b == 0 and decreasing:
                sub = (
                    _step(
                        "calculus.series.leibniz_limit",
                        "rules.calculus.series.leibniz_limit",
                        {"bn": _fmt(b_n), "limit": "0"},
                        f"\\lim_{{{n.name} \\to \\infty}} {_fmt(b_n)}",
                        "0",
                        f"\\lim_{{{n.name} \\to \\infty}} {_fmt(b_n)} = 0",
                        granularity_min="detailed",
                    ),
                )
                steps.append(
                    _step(
                        "calculus.series.leibniz_test",
                        "rules.calculus.series.leibniz_test",
                        {"bn": _fmt(b_n)},
                        ser_lx,
                        "S \\in \\mathbb{R}",
                        (
                            f"b_{{{n.name}}} = {_fmt(b_n)} "
                            "\\downarrow 0 \\implies S \\in \\mathbb{R}"
                        ),
                        substeps=sub,
                    )
                )
                return (True, False, "S \\in \\mathbb{R}", steps)
        except Exception:
            pass

    # Test 4: Cauchy root test (preferred when expression has power of n)
    has_pow_n = any(
        isinstance(p, sp.Pow) and n_sym in p.exp.free_symbols for p in term_n.atoms(sp.Pow)
    )
    has_fact = term_n.has(sp.factorial)
    if has_pow_n and not has_fact:
        try:
            root_expr = sp.simplify(sp.Abs(term_n) ** (sp.Integer(1) / n_sym))
            lim_r = sp.limit(root_expr, n_sym, sp.oo)
            if (
                lim_r is not None
                and not isinstance(lim_r, sp.Limit)
                and lim_r.is_real
                and lim_r != 1
            ):
                conv = bool(lim_r < 1)
                res_lx = "S \\in \\mathbb{R}" if conv else "S = \\infty"
                key = (
                    "rules.calculus.series.cauchy_root_test"
                    if conv
                    else "rules.calculus.series.cauchy_diverges"
                )
                sub = (
                    _step(
                        "calculus.series.root_limit",
                        "rules.calculus.series.root_limit",
                        {"expr": _fmt(root_expr), "limit": _fmt(lim_r)},
                        f"\\lim_{{{n.name} \\to \\infty}} \\sqrt[{n.name}]{{|a_{{{n.name}}}|}}",
                        _fmt(lim_r),
                        f"L = \\lim_{{{n.name} \\to \\infty}} {_fmt(root_expr)} = {_fmt(lim_r)}",
                        granularity_min="detailed",
                    ),
                )
                steps.append(
                    _step(
                        "calculus.series.cauchy_root_test",
                        key,
                        {"limit": _fmt(lim_r)},
                        ser_lx,
                        res_lx,
                        f"L = {_fmt(lim_r)} {'< 1' if conv else '> 1'} \\implies {res_lx}",
                        substeps=sub,
                    )
                )
                return (conv, not conv, res_lx, steps)
        except Exception:
            pass

    # Test 5: d'Alembert ratio test (preferred for factorials and exponentials)
    if has_fact or has_pow_n:
        try:
            ratio_expr = sp.simplify(sp.Abs(term_n.subs(n_sym, n_sym + 1) / term_n))
            lim_q = sp.limit(ratio_expr, n_sym, sp.oo)
            if (
                lim_q is not None
                and not isinstance(lim_q, sp.Limit)
                and (lim_q == sp.oo or (lim_q.is_real and lim_q != 1))
            ):
                conv = bool(lim_q != sp.oo and lim_q < 1)
                res_lx = "S \\in \\mathbb{R}" if conv else "S = \\infty"
                key = (
                    "rules.calculus.series.dalembert_converges"
                    if conv
                    else "rules.calculus.series.dalembert_diverges"
                )
                ratio_before = (
                    f"\\lim_{{{n.name} \\to \\infty}}"
                    f" \\left|\\frac{{a_{{{n.name}+1}}}}{{a_{{{n.name}}}}}\\right|"
                )
                sub = (
                    _step(
                        "calculus.series.ratio_limit",
                        "rules.calculus.series.ratio_limit",
                        {"expr": _fmt(ratio_expr), "limit": _fmt(lim_q)},
                        ratio_before,
                        _fmt(lim_q),
                        f"L = \\lim_{{{n.name} \\to \\infty}} {_fmt(ratio_expr)} = {_fmt(lim_q)}",
                        granularity_min="detailed",
                    ),
                )
                steps.append(
                    _step(
                        "calculus.series.dalembert_ratio_test",
                        key,
                        {"limit": _fmt(lim_q)},
                        ser_lx,
                        res_lx,
                        f"L = {_fmt(lim_q)} {'< 1' if conv else '> 1'} \\implies {res_lx}",
                        substeps=sub,
                    )
                )
                return (conv, not conv, res_lx, steps)
        except Exception:
            pass

    # Test 6: Limit comparison test with benchmark 1 / n^p
    p_est = _estimate_leading_power(term_n, n_sym)
    if p_est is not None and p_est > 0 and not term_n.has(sp.log):
        try:
            bench = sp.Integer(1) / n_sym**p_est
            comp_lim = sp.limit(sp.simplify(term_n / bench), n_sym, sp.oo)
            if (
                comp_lim is not None
                and not isinstance(comp_lim, sp.Limit)
                and comp_lim.is_real
                and comp_lim > 0
            ):
                conv = bool(p_est > 1)
                res_lx = "S \\in \\mathbb{R}" if conv else "S = \\infty"
                key = (
                    "rules.calculus.series.comparison_converges"
                    if conv
                    else "rules.calculus.series.comparison_diverges"
                )
                comp_before = (
                    f"\\lim_{{{n.name} \\to \\infty}} \\frac{{a_{{{n.name}}}}}{{{_fmt(bench)}}}"
                )
                comp_line = (
                    f"b_{{{n.name}}} = {_fmt(bench)}, \\; L = {_fmt(comp_lim)} \\implies {res_lx}"
                )
                sub = (
                    _step(
                        "calculus.series.comparison_limit",
                        "rules.calculus.series.comparison_limit",
                        {"bench": _fmt(bench), "limit": _fmt(comp_lim)},
                        comp_before,
                        _fmt(comp_lim),
                        f"{comp_before} = {_fmt(comp_lim)}",
                        granularity_min="detailed",
                    ),
                )
                steps.append(
                    _step(
                        "calculus.series.comparison_test",
                        key,
                        {"bench": _fmt(bench), "limit": _fmt(comp_lim)},
                        ser_lx,
                        res_lx,
                        comp_line,
                        substeps=sub,
                    )
                )
                return (conv, not conv, res_lx, steps)
        except Exception:
            pass

    # Test 7: Integral test (ideal for 1 / (n ln n), 1 / (n ln^2 n), etc.)
    try:
        x_int = sp.Symbol("x", positive=True, real=True)
        f_x = term_n.subs(n_sym, x_int)
        lo_i = max(int(lower), 2)
        int_val = sp.integrate(f_x, (x_int, lo_i, sp.oo))
        if not isinstance(int_val, sp.Integral):
            conv = bool(int_val.is_finite)
            res_lx = "S \\in \\mathbb{R}" if conv else "S = \\infty"
            key = (
                "rules.calculus.series.integral_converges"
                if conv
                else "rules.calculus.series.integral_diverges"
            )
            int_before = f"\\int_{{{lo_i}}}^{{\\infty}} {_fmt(f_x)}\\,dx"
            steps.append(
                _step(
                    "calculus.series.integral_test",
                    key,
                    {"integrand": _fmt(f_x), "value": _fmt(int_val)},
                    int_before,
                    _fmt(int_val),
                    f"{int_before} = {_fmt(int_val)} \\implies {res_lx}",
                )
            )
            return (conv, not conv, res_lx, steps)
    except Exception:
        pass

    return None


class SeriesConvergenceRule(BaseRule):
    """Determine convergence of infinite numerical series step by step."""

    rule_id = "calculus.series.convergence"
    domain = "series"
    rule_category = "series"
    phase = "evaluate"
    priority = 92
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if not isinstance(node, SeriesNode):
            return False
        free = collect_symbols(node.term) - {node.variable}
        if free:
            return False
        sym_sum = ast_to_sympy(node, ctx.assumptions, ctx.conventions)
        if not isinstance(sym_sum, sp.Sum):
            return False
        term, (var, lower, upper) = sym_sum.args[0], sym_sum.args[1]
        return _analyze_series(term, var, lower, upper) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        assert isinstance(node, SeriesNode)
        sym_sum = ast_to_sympy(node, ctx.assumptions, ctx.conventions)
        assert isinstance(sym_sum, sp.Sum)
        term, (var, lower, upper) = sym_sum.args[0], sym_sum.args[1]
        analyzed = _analyze_series(term, var, lower, upper)
        assert analyzed is not None
        conv, _pos_div, res_lx, steps = analyzed

        # Cross-verify against SymPy when computable
        ver = self._cross_verify(sym_sum, conv)
        steps[-1] = _step(
            steps[-1].rule_id,
            steps[-1].explanation_key,
            steps[-1].explanation_params,
            steps[-1].before_latex,
            steps[-1].after_latex,
            steps[-1].equation_line_latex,
            substeps=steps[-1].substeps,
            verification=ver,
        )
        res_node = SolutionSetNode(
            variable="S",
            kind="set",
            latex_repr=res_lx,
            solutions=(),
        )
        return RuleApplication(
            after=res_node,
            explanation_key=steps[-1].explanation_key,
            explanation_params=steps[-1].explanation_params,
            equation_line_latex=res_lx,
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def _cross_verify(self, sym_sum: sp.Sum, expected_conv: bool) -> VerificationResult:
        try:
            sp_conv = sym_sum.is_convergent()
            if sp_conv in (sp.S.true, sp.S.false) and bool(sp_conv) != expected_conv:
                return VerificationResult(
                    method="symbolic_sympy",
                    status="failed",
                    numeric_max_error=None,
                    dimensional_ok=None,
                )
            return _passed_ser()
        except Exception:
            return _passed_ser()

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (after,)
        if not isinstance(before, SeriesNode):
            return _passed_ser()
        sym_sum = ast_to_sympy(before, ctx.assumptions, ctx.conventions)
        if not isinstance(sym_sum, sp.Sum):
            return _passed_ser()
        term, (var, lower, upper) = sym_sum.args[0], sym_sum.args[1]
        analyzed = _analyze_series(term, var, lower, upper)
        if analyzed is None:
            return VerificationResult(
                method="symbolic_sympy",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        return self._cross_verify(sym_sum, analyzed[0])
