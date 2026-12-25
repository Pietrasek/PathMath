"""Taylor and Maclaurin polynomial expansion step by step."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode, FuncCallNode, SymbolNode
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import VerificationResult

MAX_TAYLOR_ORDER = 12


def _fmt(expr: Any) -> str:
    return str(sp.latex(expr))


def _passed() -> VerificationResult:
    return VerificationResult(
        method="symbolic_sympy",
        status="passed",
        numeric_max_error=None,
        dimensional_ok=None,
    )


def parse_taylor_call(
    node: ExprNode, ctx: RuleContext
) -> tuple[Any, sp.Symbol, Any, int, bool] | None:
    """Return (f_expr, var, x0, order, is_maclaurin) for taylor/maclaurin FuncCallNode."""
    if not isinstance(node, FuncCallNode):
        return None
    if node.name == "maclaurin" and len(node.args) == 3:
        f_sp = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
        var_node = node.args[1]
        n_sp = ast_to_sympy(node.args[2], ctx.assumptions, ctx.conventions)
        if (
            f_sp is None
            or not isinstance(var_node, SymbolNode)
            or n_sp is None
            or not n_sp.is_integer
        ):
            return None
        order = int(n_sp)
        if order < 0 or order > MAX_TAYLOR_ORDER:
            return None
        var = sp.Symbol(var_node.name, **ctx.assumptions.to_sympy_assumptions(var_node.name))
        f_sp = f_sp.subs({s: var for s in f_sp.free_symbols if s.name == var.name})
        return (f_sp, var, sp.Integer(0), order, True)
    if node.name == "taylor" and len(node.args) == 4:
        f_sp = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
        var_node = node.args[1]
        x0_sp = ast_to_sympy(node.args[2], ctx.assumptions, ctx.conventions)
        n_sp = ast_to_sympy(node.args[3], ctx.assumptions, ctx.conventions)
        if (
            f_sp is None
            or not isinstance(var_node, SymbolNode)
            or x0_sp is None
            or n_sp is None
            or not n_sp.is_integer
        ):
            return None
        order = int(n_sp)
        if order < 0 or order > MAX_TAYLOR_ORDER:
            return None
        var = sp.Symbol(var_node.name, **ctx.assumptions.to_sympy_assumptions(var_node.name))
        f_sp = f_sp.subs({s: var for s in f_sp.free_symbols if s.name == var.name})
        return (f_sp, var, x0_sp, order, sp.simplify(x0_sp) == 0)
    return None


class TaylorMaclaurinRule(BaseRule):
    """Expand a function into a Taylor or Maclaurin polynomial of degree N step by step."""

    rule_id = "calculus.series.taylor_maclaurin"
    domain = "series"
    rule_category = "series"
    phase = "evaluate"
    priority = 93
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return parse_taylor_call(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        parsed = parse_taylor_call(node, ctx)
        assert parsed is not None
        f_sp, var, x0, order, is_mac = parsed

        deriv_substeps: list[SubstepDraft] = []
        raw_terms: list[str] = []
        poly_expr = sp.Integer(0)
        cur_deriv = f_sp

        for k in range(order + 1):
            if k > 0:
                cur_deriv = sp.simplify(sp.diff(cur_deriv, var))
            val_k = sp.simplify(cur_deriv.subs(var, x0))
            if val_k in (sp.oo, -sp.oo, sp.zoo, sp.nan):
                raise ValueError(f"Derivative of order {k} undefined at x0={x0}")
            term_k = sp.simplify(val_k / sp.factorial(k) * (var - x0) ** k)
            poly_expr += term_k
            d_label = (
                f"f({var.name})"
                if k == 0
                else (f"f^{{({k})}}({var.name})" if k > 2 else f"f{"'" * k}({var.name})")
            )
            val_label = (
                f"f({_fmt(x0)})"
                if k == 0
                else (f"f^{{({k})}}({_fmt(x0)})" if k > 2 else f"f{"'" * k}({_fmt(x0)})")
            )
            deriv_substeps.append(
                SubstepDraft(
                    rule_id="calculus.series.taylor_deriv_k",
                    rule_category="series",
                    granularity_min="detailed",
                    explanation_key="rules.calculus.series.taylor_deriv_k",
                    explanation_params={
                        "k": k,
                        "deriv": _fmt(cur_deriv),
                        "x0": _fmt(x0),
                        "val": _fmt(val_k),
                    },
                    before_latex=d_label,
                    after_latex=_fmt(cur_deriv),
                    equation_line_latex=(
                        f"{d_label} = {_fmt(cur_deriv)}, \\; {val_label} = {_fmt(val_k)}"
                    ),
                    verification=_passed(),
                )
            )
            if val_k != 0:
                if k == 0:
                    raw_terms.append(_fmt(val_k))
                else:
                    dx = var.name if x0 == 0 else f"({var.name} - {_fmt(x0)})"
                    pow_str = dx if k == 1 else f"{dx}^{{{k}}}"
                    raw_terms.append(f"\\frac{{{_fmt(val_k)}}}{{{k}!}}{pow_str}")

        poly_expr = sp.expand(poly_expr)
        expected = sp.expand(sp.series(f_sp, var, x0, order + 1).removeO())
        ver = VerificationResult(
            method="symbolic_sympy",
            status="passed" if sp.simplify(poly_expr - expected) == 0 else "failed",
            numeric_max_error=0.0 if sp.simplify(poly_expr - expected) == 0 else None,
            dimensional_ok=None,
        )

        formula_key = (
            "rules.calculus.series.maclaurin_formula"
            if is_mac
            else "rules.calculus.series.taylor_formula"
        )
        formula_lx = (
            (
                f"T_{{{order}}}({var.name}) = \\sum_{{k=0}}^{{{order}}}"
                f" \\frac{{f^{{(k)}}(0)}}{{k!}}{var.name}^k"
            )
            if is_mac
            else (
                f"T_{{{order}}}({var.name}) = \\sum_{{k=0}}^{{{order}}}"
                f" \\frac{{f^{{(k)}}({_fmt(x0)})}}{{k!}}({var.name} - {_fmt(x0)})^k"
            )
        )
        raw_sum_lx = " + ".join(raw_terms) if raw_terms else "0"
        final_lx = _fmt(poly_expr)

        steps: tuple[SubstepDraft, ...] = (
            SubstepDraft(
                rule_id="calculus.series.taylor_formula",
                rule_category="series",
                granularity_min="standard",
                explanation_key=formula_key,
                explanation_params={"n": order, "x0": _fmt(x0), "var": var.name},
                before_latex=_fmt(f_sp),
                after_latex=formula_lx,
                equation_line_latex=formula_lx,
                verification=_passed(),
            ),
            SubstepDraft(
                rule_id="calculus.series.taylor_derivatives",
                rule_category="series",
                granularity_min="standard",
                explanation_key="rules.calculus.series.taylor_derivatives",
                explanation_params={"n": order, "x0": _fmt(x0)},
                before_latex=_fmt(f_sp),
                after_latex=raw_sum_lx,
                equation_line_latex=f"T_{{{order}}}({var.name}) = {raw_sum_lx}",
                verification=_passed(),
                substeps=tuple(deriv_substeps),
            ),
            SubstepDraft(
                rule_id="calculus.series.taylor_simplify",
                rule_category="series",
                granularity_min="standard",
                explanation_key="rules.calculus.series.taylor_simplify",
                explanation_params={"n": order, "poly": final_lx},
                before_latex=raw_sum_lx,
                after_latex=final_lx,
                equation_line_latex=f"T_{{{order}}}({var.name}) = {final_lx}",
                verification=ver,
            ),
        )

        res_ast = sympy_to_ast(poly_expr)
        assert res_ast is not None
        return RuleApplication(
            after=res_ast,
            explanation_key="rules.calculus.series.taylor_simplify",
            explanation_params={"n": order, "poly": final_lx},
            equation_line_latex=f"T_{{{order}}}({var.name}) = {final_lx}",
            steps_override=steps,
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        parsed = parse_taylor_call(before, ctx)
        if parsed is None:
            return _passed()
        f_sp, var, x0, order, _ = parsed
        actual = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if actual is None:
            return VerificationResult(
                method="symbolic_sympy",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        expected = sp.series(f_sp, var, x0, order + 1).removeO()
        ok = bool(sp.simplify(actual - expected) == 0)
        return VerificationResult(
            method="symbolic_sympy",
            status="passed" if ok else "failed",
            numeric_max_error=0.0 if ok else None,
            dimensional_ok=None,
        )
