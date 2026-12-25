"""One-sided limits at poles and boundary points (e.g. 1/x at 0+/-, ln(x) at 0+)."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import ExprNode, LimitNode
from math_engine.rules.algebra._helpers import format_sympy_latex
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext
from math_engine.verifier.symbolic_sympy import (
    ast_to_sympy,
    sympy_to_ast,
    verify_symbolic_equivalence,
)
from shared_schemas import VerificationResult


class OneSidedLimitRule(BaseRule):
    """Evaluate explicit one-sided limits including +/- infinity at poles and log boundaries."""

    rule_id = "calculus.limit.one_sided"
    domain = "calculus_1d"
    rule_category = "limits"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def _analyze(self, node: ExprNode, ctx: RuleContext) -> tuple[ExprNode, dict[str, str]] | None:
        if not isinstance(node, LimitNode):
            return None
        if node.direction not in ("+", "-"):
            return None
        expr_sp = ast_to_sympy(node.expr, ctx.assumptions, ctx.conventions)
        target_sp = ast_to_sympy(node.target, ctx.assumptions, ctx.conventions)
        if expr_sp is None or target_sp is None:
            return None
        var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
        lim_val = sp.limit(expr_sp, var, target_sp, dir=node.direction)
        if lim_val in (sp.zoo, sp.nan):
            return None
        after_ast = sympy_to_ast(lim_val)
        if after_ast is None:
            return None
        return (
            after_ast,
            {
                "var": var.name,
                "target": to_latex(node.target),
                "dir": node.direction,
                "result": format_sympy_latex(lim_val),
            },
        )

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        after_ast, params = hit
        return RuleApplication(
            after=after_ast,
            explanation_key="rules.calculus.limit.one_sided",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(after_ast)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
