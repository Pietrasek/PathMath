"""Improper 1D integrals (infinite bounds & finite endpoint singularities)."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    ConstantNode,
    ExprNode,
    IntegralNode,
    LimitNode,
    NumberNode,
    SymbolNode,
    UnaryOpNode,
)
from math_engine.rules.algebra._helpers import format_sympy_latex, passed_symbolic
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    SubstepDraft,
    replace_first_matching,
)
from math_engine.verifier.integral_verifier import verify_integral_step
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import VerificationResult


def _is_endpoint_singular(integrand_sp: Any, var: Any, point_sp: Any) -> bool:
    if point_sp in (sp.oo, -sp.oo):
        return True
    try:
        val = integrand_sp.subs(var, point_sp)
        if val in (sp.oo, -sp.oo, sp.zoo, sp.nan) or val.has(sp.oo, -sp.oo, sp.zoo, sp.nan):
            return True
    except Exception:
        return True
    _, den = sp.fraction(integrand_sp)
    if den != 1:
        try:
            if den.subs(var, point_sp) == 0:
                return True
        except Exception:
            return True
    return False


def _contains_unevaluated_integral(node: ExprNode) -> bool:
    r = repr(node)
    return "IntegralNode(" in r or "EvalBoundsNode(" in r


def _match_improper(ctx: RuleContext):  # type: ignore[no-untyped-def]
    def _inner(node: ExprNode) -> tuple[ExprNode, tuple[dict[str, str], str]] | None:
        if not isinstance(node, IntegralNode) or node.lower is None or node.upper is None:
            return None
        lo_sp = ast_to_sympy(node.lower, ctx.assumptions, ctx.conventions)
        hi_sp = ast_to_sympy(node.upper, ctx.assumptions, ctx.conventions)
        f_sp = ast_to_sympy(node.integrand, ctx.assumptions, ctx.conventions)
        if lo_sp is None or hi_sp is None or f_sp is None:
            return None
        var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
        lo_sing = _is_endpoint_singular(f_sp, var, lo_sp)
        hi_sing = _is_endpoint_singular(f_sp, var, hi_sp)
        if not lo_sing and not hi_sing:
            return None

        # Infinite on both ends: split at 0
        if lo_sp == -sp.oo and hi_sp == sp.oo:
            left = IntegralNode(
                node.integrand,
                node.variable,
                UnaryOpNode("-", ConstantNode("infty")),
                NumberNode("0"),
            )
            right = IntegralNode(
                node.integrand, node.variable, NumberNode("0"), ConstantNode("infty")
            )
            new_node: ExprNode = BinaryOpNode("+", left, right)
            return (new_node, ({"bound": "-\\infty, \\infty", "limit_var": "0"}, "split"))

        # Upper bound is +oo
        if hi_sp == sp.oo:
            r_sym = SymbolNode("R")
            inner_int = IntegralNode(node.integrand, node.variable, node.lower, r_sym)
            new_node = LimitNode(expr=inner_int, variable="R", target=ConstantNode("infty"))
            return (new_node, ({"bound": "\\infty", "limit_var": "R"}, "upper_inf"))

        # Lower bound is -oo
        if lo_sp == -sp.oo:
            s_sym = SymbolNode("S")
            inner_int = IntegralNode(node.integrand, node.variable, s_sym, node.upper)
            new_node = LimitNode(
                expr=inner_int, variable="S", target=UnaryOpNode("-", ConstantNode("infty"))
            )
            return (new_node, ({"bound": "-\\infty", "limit_var": "S"}, "lower_inf"))

        # Lower finite endpoint singularity (e.g. int_0^1 1/sqrt(x) dx)
        if lo_sing and not hi_sing:
            t_sym = SymbolNode("t")
            inner_int = IntegralNode(node.integrand, node.variable, t_sym, node.upper)
            new_node = LimitNode(expr=inner_int, variable="t", target=node.lower, direction="+")
            return (new_node, ({"bound": to_latex(node.lower), "limit_var": "t"}, "lower_sing"))

        # Upper finite endpoint singularity
        if hi_sing and not lo_sing:
            t_sym = SymbolNode("t")
            inner_int = IntegralNode(node.integrand, node.variable, node.lower, t_sym)
            new_node = LimitNode(expr=inner_int, variable="t", target=node.upper, direction="-")
            return (new_node, ({"bound": to_latex(node.upper), "limit_var": "t"}, "upper_sing"))

        return None

    return _inner


class ImproperIntegralRule(BaseRule):
    """Rewrite improper integrals into explicit limits over proper integrals."""

    rule_id = "calculus.integral.improper_limit"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "normalize"
    priority = 128
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, _match_improper(ctx), descend_into_limit=False) is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_improper(ctx), descend_into_limit=False)
        assert hit is not None
        new_node, (params, _kind) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.improper_limit",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)


def _match_improper_eval(ctx: RuleContext):  # type: ignore[no-untyped-def]
    def _inner(node: ExprNode) -> tuple[ExprNode, tuple[dict[str, str], str, str]] | None:
        if not isinstance(node, LimitNode):
            return None
        if _contains_unevaluated_integral(node.expr):
            return None
        if node.variable not in ("R", "S", "t"):
            return None
        target_sp = ast_to_sympy(node.target, ctx.assumptions, ctx.conventions)
        expr_sp = ast_to_sympy(node.expr, ctx.assumptions, ctx.conventions)
        if target_sp is None or expr_sp is None:
            return None
        var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
        expr_sp = expr_sp.subs({s: var for s in expr_sp.free_symbols if s.name == node.variable})
        dir_str = "+-" if node.direction == "both" else node.direction
        lim_sp = sp.limit(expr_sp, var, target_sp, dir=dir_str)
        if lim_sp.has(sp.Limit, sp.Integral, sp.nan, sp.zoo):
            return None
        after_ast = sympy_to_ast(lim_sp)
        if after_ast is None:
            return None
        conv_status = "divergent" if lim_sp in (sp.oo, -sp.oo) else "convergent"
        return (
            after_ast,
            (
                {"limit_var": node.variable, "result": format_sympy_latex(lim_sp)},
                conv_status,
                format_sympy_latex(lim_sp),
            ),
        )

    return _inner


class ImproperLimitEvalRule(BaseRule):
    """Evaluate the limit resulting from an improper integral and state convergence."""

    rule_id = "calculus.integral.improper_eval"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "evaluate"
    priority = 110
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, _match_improper_eval(ctx), descend_into_limit=False)
            is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_improper_eval(ctx), descend_into_limit=False)
        assert hit is not None
        new_node, (params, conv_status, res_lx) = hit
        sub = SubstepDraft(
            rule_id="calculus.integral.convergence_check",
            rule_category="integration",
            granularity_min="detailed",
            explanation_key="rules.calculus.integral.convergence_check",
            explanation_params={"status": conv_status, "result": res_lx},
            before_latex=to_latex(node),
            after_latex=res_lx,
            equation_line_latex=f"{to_latex(node)} = {res_lx}",
            verification=passed_symbolic(),
        )
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.improper_eval",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            substeps=(sub,),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)
