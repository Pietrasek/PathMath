"""Direct substitution rule for continuous 1D limits."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import ExprNode, LimitNode
from math_engine.rules.algebra._helpers import format_sympy_latex, passed_symbolic
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.verifier.symbolic_sympy import (
    ast_to_sympy,
    sympy_to_ast,
    verify_symbolic_equivalence,
)
from shared_schemas import VerificationResult


def _safe_direct_value(node: LimitNode, ctx: RuleContext) -> tuple[ExprNode, str, str] | None:
    expr_sp = ast_to_sympy(node.expr, ctx.assumptions, ctx.conventions)
    target_sp = ast_to_sympy(node.target, ctx.assumptions, ctx.conventions)
    if expr_sp is None or target_sp is None:
        return None
    if target_sp in (sp.oo, -sp.oo):
        return None
    var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
    # Ensure denominator does not vanish at target.
    _, den = sp.fraction(expr_sp)
    if den != 1:
        den_val = den.subs(var, target_sp)
        if den_val == 0 or den_val in (sp.oo, -sp.oo, sp.zoo, sp.nan):
            return None
    sub_val = expr_sp.subs(var, target_sp)
    if sub_val.has(sp.oo, -sp.oo, sp.zoo, sp.nan):
        return None
    simplified = sp.simplify(sub_val)
    # Cross-check against SymPy limit to ensure continuity at target.
    dir_str = "+-" if node.direction == "both" else node.direction
    lim_val = sp.limit(expr_sp, var, target_sp, dir=dir_str)
    if sp.simplify(lim_val - simplified) != 0:
        return None
    after_ast = sympy_to_ast(simplified)
    if after_ast is None:
        return None
    return (after_ast, format_sympy_latex(sub_val), format_sympy_latex(simplified))


class DirectSubstitutionLimitRule(BaseRule):
    """Evaluate a limit at a point of continuity via direct substitution."""

    rule_id = "calculus.limit.direct_substitution"
    domain = "calculus_1d"
    rule_category = "limits"
    phase = "evaluate"
    priority = 96
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if not isinstance(node, LimitNode):
            return False
        if ctx.operation == "limit_taylor":
            return False
        return _safe_direct_value(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        assert isinstance(node, LimitNode)
        hit = _safe_direct_value(node, ctx)
        assert hit is not None
        after_ast, sub_lx, final_lx = hit
        target_lx = to_latex(node.target)
        substeps = (
            SubstepDraft(
                rule_id="calculus.limit.substitute_point",
                rule_category="limits",
                granularity_min="detailed",
                explanation_key="rules.calculus.limit.substitute_point",
                explanation_params={"var": node.variable, "target": target_lx},
                before_latex=to_latex(node),
                after_latex=sub_lx,
                equation_line_latex=f"{to_latex(node)} = {sub_lx} = {final_lx}",
                verification=passed_symbolic(),
            ),
        )
        return RuleApplication(
            after=after_ast,
            explanation_key="rules.calculus.limit.direct_substitution",
            explanation_params={"var": node.variable, "target": target_lx, "result": final_lx},
            equation_line_latex=f"{to_latex(node)} = {final_lx}",
            substeps=substeps,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
