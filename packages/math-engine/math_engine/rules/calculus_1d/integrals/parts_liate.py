"""Integration by parts (LIATE priority) and cyclic IBP solver (e^(ax) sin/cos(bx))."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import BinaryOpNode, EvalBoundsNode, ExprNode, IntegralNode
from math_engine.rules.algebra._helpers import format_sympy_latex, passed_symbolic
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    SubstepDraft,
    replace_first_matching,
)
from math_engine.rules.calculus_1d.integrals.table import is_elementary_expr, wrap_bounds
from math_engine.verifier.integral_verifier import verify_integral_step
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import VerificationResult


def _liate_rank(expr: Any, var: Any) -> int:
    """Return LIATE priority rank (lower is preferred choice for u): L=0, I=1, A=2, T=3, E=4."""
    if expr.has(sp.log):
        return 0
    if expr.has(sp.asin, sp.acos, sp.atan, sp.acot):
        return 1
    if (expr.is_polynomial(var) or expr.is_rational_function(var)) and not expr.has(
        sp.sin, sp.cos, sp.tan, sp.cot, sp.exp, sp.sinh, sp.cosh
    ):
        return 2
    if (
        not expr.has(
            sp.sin,
            sp.cos,
            sp.tan,
            sp.cot,
            sp.sec,
            sp.csc,
            sp.exp,
            sp.log,
            sp.sinh,
            sp.cosh,
            sp.asin,
            sp.acos,
            sp.atan,
            sp.acot,
        )
        and var in expr.free_symbols
    ):
        return 2
    if expr.has(sp.sin, sp.cos, sp.tan, sp.cot, sp.sec, sp.csc, sp.sinh, sp.cosh):
        return 3
    if expr.has(sp.exp) or any(
        isinstance(p, sp.Pow) and var in p.exp.free_symbols for p in expr.atoms(sp.Pow)
    ):
        return 4
    return 5


def _match_cyclic_exp_trig(
    node: IntegralNode, ctx: RuleContext
) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
    f_sp = ast_to_sympy(node.integrand, ctx.assumptions, ctx.conventions)
    if f_sp is None or not isinstance(f_sp, sp.Mul):
        return None
    var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
    exp_part = None
    trig_part = None
    coeff = sp.Integer(1)
    for factor in f_sp.args:
        if isinstance(factor, sp.exp) and var in factor.args[0].free_symbols:
            exp_part = factor
        elif isinstance(factor, (sp.sin, sp.cos)) and var in factor.args[0].free_symbols:
            trig_part = factor
        elif var not in factor.free_symbols:
            coeff *= factor
        else:
            return None
    if exp_part is None or trig_part is None:
        return None
    a = sp.simplify(exp_part.args[0] / var)
    b = sp.simplify(trig_part.args[0] / var)
    if var in a.free_symbols or var in b.free_symbols or a == 0 or b == 0:
        return None

    denom = sp.simplify(a**2 + b**2)
    is_sin = isinstance(trig_part, sp.sin)
    anti_sp = sp.simplify(
        coeff
        * exp_part
        * (
            a * sp.sin(b * var) - b * sp.cos(b * var)
            if is_sin
            else a * sp.cos(b * var) + b * sp.sin(b * var)
        )
        / denom
    )
    anti_ast = sympy_to_ast(anti_sp)
    if anti_ast is None:
        return None

    f_lx = format_sympy_latex(f_sp)
    fn_str = "sin" if is_sin else "cos"
    co_str = "cos" if is_sin else "sin"
    sign1 = "-" if is_sin else "+"
    sign2 = "+" if is_sin else "-"
    substeps = [
        SubstepDraft(
            rule_id="calculus.integral.ibp_choose",
            rule_category="integration",
            granularity_min="detailed",
            explanation_key="rules.calculus.integral.ibp_choose",
            explanation_params={
                "u": format_sympy_latex(trig_part),
                "dv": f"{format_sympy_latex(exp_part)}\\,d{node.variable}",
                "du": f"{format_sympy_latex(sp.diff(trig_part, var))}\\,d{node.variable}",
                "v": format_sympy_latex(exp_part / a),
            },
            before_latex=f"I = \\int {f_lx}\\,d{node.variable}",
            after_latex=(
                f"u = \\{fn_str}({format_sympy_latex(b * var)}),\\; "
                f"dv = {format_sympy_latex(exp_part)}\\,d{node.variable}"
            ),
            equation_line_latex=(
                f"u = {format_sympy_latex(trig_part)},\\quad "
                f"dv = {format_sympy_latex(exp_part)}\\,d{node.variable}"
            ),
            verification=passed_symbolic(),
        ),
        SubstepDraft(
            rule_id="calculus.integral.ibp_cycle_detected",
            rule_category="integration",
            granularity_min="detailed",
            explanation_key="rules.calculus.integral.ibp_cycle_detected",
            explanation_params={"factor": format_sympy_latex(b**2 / a**2)},
            before_latex=f"I = \\int {f_lx}\\,d{node.variable}",
            after_latex="\\left(1 + \\frac{b^2}{a^2}\\right) I = \\dots",
            equation_line_latex=(
                f"\\left(1 + \\frac{{{format_sympy_latex(b**2)}}}"
                f"{{{format_sympy_latex(a**2)}}}\\right) I = "
                f"{format_sympy_latex(coeff * exp_part / a)} "
                f"\\left(\\{fn_str}({format_sympy_latex(b * var)}) {sign1} "
                f"\\frac{{{format_sympy_latex(b)}}}{{{format_sympy_latex(a)}}}"
                f"\\{co_str}({format_sympy_latex(b * var)})\\right)"
            ),
            verification=passed_symbolic(),
        ),
        SubstepDraft(
            rule_id="calculus.integral.ibp_solve_cyclic",
            rule_category="integration",
            granularity_min="detailed",
            explanation_key="rules.calculus.integral.ibp_solve_cyclic",
            explanation_params={"denom": format_sympy_latex(denom)},
            before_latex=f"\\frac{{{format_sympy_latex(denom)}}}{{{format_sympy_latex(a**2)}}} I",
            after_latex=format_sympy_latex(anti_sp),
            equation_line_latex=f"I = {format_sympy_latex(anti_sp)}",
            verification=passed_symbolic(),
        ),
    ]
    _ = sign2
    return (
        wrap_bounds(anti_ast, node),
        substeps,
        {"a": format_sympy_latex(a), "b": format_sympy_latex(b)},
    )


class CyclicIntegrationByPartsRule(BaseRule):
    """Solve cyclic integrals int e^(ax) sin(bx) dx and int e^(ax) cos(bx) dx algebraically."""

    rule_id = "calculus.integral.by_parts_cyclic"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "transform"
    priority = 121
    granularity_min = "standard"

    def _rewriter(self, ctx: RuleContext):  # type: ignore[no-untyped-def]
        def _inner(
            node: ExprNode,
        ) -> tuple[ExprNode, tuple[list[SubstepDraft], dict[str, str]]] | None:
            if not isinstance(node, IntegralNode):
                return None
            found = _match_cyclic_exp_trig(node, ctx)
            if found is None:
                return None
            return (found[0], (found[1], found[2]))

        return _inner

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, self._rewriter(ctx), descend_into_limit=True) is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, self._rewriter(ctx), descend_into_limit=True)
        assert hit is not None
        new_node, (substeps, params) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.by_parts_cyclic",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)


def _match_ibp_liate(
    node: IntegralNode, ctx: RuleContext
) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
    f_sp = ast_to_sympy(node.integrand, ctx.assumptions, ctx.conventions)
    if f_sp is None:
        return None
    var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
    f_sp = f_sp.subs({s: var for s in f_sp.free_symbols if s.name == node.variable})

    # Candidate pair (u, dv)
    u_sp: Any = None
    dv_sp: Any = None

    # Special single-factor LIATE cases: ln(x), arcsin(x), arccos(x), arctan(x) with dv = 1
    if isinstance(f_sp, (sp.log, sp.asin, sp.acos, sp.atan)) and var in f_sp.args[0].free_symbols:
        u_sp = f_sp
        dv_sp = sp.Integer(1)
    elif isinstance(f_sp, sp.Mul):
        var_factors = [fac for fac in f_sp.args if var in fac.free_symbols]
        const_factors = [fac for fac in f_sp.args if var not in fac.free_symbols]
        if len(var_factors) == 2 and not const_factors:
            f1, f2 = var_factors
            r1 = _liate_rank(f1, var)
            r2 = _liate_rank(f2, var)
            if r1 == r2 or {r1, r2} == {3, 4}:
                return None
            if r1 < r2:
                u_sp, dv_sp = f1, f2
            else:
                u_sp, dv_sp = f2, f1
        else:
            return None
    else:
        return None

    du_sp = sp.diff(u_sp, var)
    v_sp = sp.integrate(dv_sp, var)
    if not is_elementary_expr(v_sp) or v_sp.has(sp.Integral):
        return None
    new_integrand_sp = sp.simplify(v_sp * du_sp)
    if not is_elementary_expr(new_integrand_sp):
        return None
    uv_sp = sp.simplify(u_sp * v_sp)
    uv_ast = sympy_to_ast(uv_sp)
    new_ig_ast = sympy_to_ast(new_integrand_sp)
    if uv_ast is None or new_ig_ast is None:
        return None

    uv_term: ExprNode = (
        EvalBoundsNode(expr=uv_ast, variable=node.variable, lower=node.lower, upper=node.upper)
        if node.lower is not None and node.upper is not None
        else uv_ast
    )
    rem_int = IntegralNode(
        integrand=new_ig_ast, variable=node.variable, lower=node.lower, upper=node.upper
    )
    result_ast = BinaryOpNode("-", uv_term, rem_int)

    u_lx = format_sympy_latex(u_sp)
    dv_lx = f"{format_sympy_latex(dv_sp)}\\,d{node.variable}"
    du_lx = f"{format_sympy_latex(du_sp)}\\,d{node.variable}"
    v_lx = format_sympy_latex(v_sp)
    substeps = [
        SubstepDraft(
            rule_id="calculus.integral.ibp_choose",
            rule_category="integration",
            granularity_min="detailed",
            explanation_key="rules.calculus.integral.ibp_choose",
            explanation_params={"u": u_lx, "dv": dv_lx, "du": du_lx, "v": v_lx},
            before_latex=to_latex(node),
            after_latex=f"u = {u_lx},\\; dv = {dv_lx}",
            equation_line_latex=(
                f"u = {u_lx},\\quad dv = {dv_lx} \\implies du = {du_lx},\\quad v = {v_lx}"
            ),
            verification=passed_symbolic(),
        ),
        SubstepDraft(
            rule_id="calculus.integral.ibp_formula",
            rule_category="integration",
            granularity_min="detailed",
            explanation_key="rules.calculus.integral.ibp_formula",
            explanation_params={"u": u_lx, "v": v_lx},
            before_latex=r"\int u \, dv = u v - \int v \, du",
            after_latex=to_latex(result_ast),
            equation_line_latex=f"{to_latex(node)} = {to_latex(result_ast)}",
            verification=passed_symbolic(),
        ),
    ]
    return (result_ast, substeps, {"u": u_lx, "dv": dv_lx})


class IntegrationByPartsRule(BaseRule):
    """Apply integration by parts using strict LIATE selection."""

    rule_id = "calculus.integral.by_parts"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "transform"
    priority = 119
    granularity_min = "standard"

    def _rewriter(self, ctx: RuleContext):  # type: ignore[no-untyped-def]
        def _inner(
            node: ExprNode,
        ) -> tuple[ExprNode, tuple[list[SubstepDraft], dict[str, str]]] | None:
            if not isinstance(node, IntegralNode):
                return None
            found = _match_ibp_liate(node, ctx)
            if found is None:
                return None
            return (found[0], (found[1], found[2]))

        return _inner

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, self._rewriter(ctx), descend_into_limit=True) is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, self._rewriter(ctx), descend_into_limit=True)
        assert hit is not None
        new_node, (substeps, params) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.by_parts",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)
