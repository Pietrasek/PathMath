"""Definite integral Newton-Leibniz evaluation rule: [F(x)]_a^b = F(b) - F(a)."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    EvalBoundsNode,
    ExprNode,
    FracNode,
    FuncCallNode,
    SqrtNode,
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


def _subst_ast(expr: ExprNode, var_name: str, val: ExprNode) -> ExprNode:
    """Substitute var_name -> val structurally in the AST without simplifying."""
    if isinstance(expr, SymbolNode) and expr.name == var_name:
        return val
    if isinstance(expr, UnaryOpNode):
        return UnaryOpNode(op=expr.op, operand=_subst_ast(expr.operand, var_name, val))
    if isinstance(expr, BinaryOpNode):
        return BinaryOpNode(
            op=expr.op,
            left=_subst_ast(expr.left, var_name, val),
            right=_subst_ast(expr.right, var_name, val),
        )
    if isinstance(expr, FracNode):
        return FracNode(
            numerator=_subst_ast(expr.numerator, var_name, val),
            denominator=_subst_ast(expr.denominator, var_name, val),
        )
    if isinstance(expr, SqrtNode):
        return SqrtNode(radicand=_subst_ast(expr.radicand, var_name, val), index=expr.index)
    if isinstance(expr, FuncCallNode):
        return FuncCallNode(
            name=expr.name,
            args=tuple(_subst_ast(arg, var_name, val) for arg in expr.args),
            subscript=expr.subscript,
        )
    return expr


def _match_newton_leibniz(ctx: RuleContext):  # type: ignore[no-untyped-def]
    def _inner(node: ExprNode) -> tuple[ExprNode, tuple[list[SubstepDraft], dict[str, str]]] | None:
        if not isinstance(node, EvalBoundsNode):
            return None
        if "IntegralNode(" in repr(node.expr) or "EvalBoundsNode(" in repr(node.expr):
            return None
        f_sp = ast_to_sympy(node.expr, ctx.assumptions, ctx.conventions)
        lo_sp = ast_to_sympy(node.lower, ctx.assumptions, ctx.conventions)
        hi_sp = ast_to_sympy(node.upper, ctx.assumptions, ctx.conventions)
        if f_sp is None or lo_sp is None or hi_sp is None:
            return None
        var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
        f_sp = f_sp.subs({s: var for s in f_sp.free_symbols if s.name == node.variable})
        hi_raw = f_sp.subs(var, hi_sp)
        lo_raw = f_sp.subs(var, lo_sp)
        if hi_raw.has(sp.oo, -sp.oo, sp.zoo, sp.nan) or lo_raw.has(sp.oo, -sp.oo, sp.zoo, sp.nan):
            return None
        hi_val = sp.simplify(hi_raw)
        lo_val = sp.simplify(lo_raw)
        diff_val = sp.simplify(hi_val - lo_val)
        after_ast = sympy_to_ast(diff_val)
        if after_ast is None:
            return None

        hi_sub_lx = to_latex(_subst_ast(node.expr, node.variable, node.upper))
        lo_sub_lx = to_latex(_subst_ast(node.expr, node.variable, node.lower))
        hi_v_lx = format_sympy_latex(hi_val)
        lo_v_lx = format_sympy_latex(lo_val)
        diff_lx = to_latex(after_ast)
        lo_bound_lx = to_latex(node.lower)
        hi_bound_lx = to_latex(node.upper)
        sub_pair_lx = f"\\left({hi_sub_lx}\\right) - \\left({lo_sub_lx}\\right)"
        if hi_v_lx != hi_sub_lx or lo_v_lx != lo_sub_lx:
            eval_line = (
                f"{sub_pair_lx} = \\left({hi_v_lx}\\right) - \\left({lo_v_lx}\\right) = {diff_lx}"
            )
        else:
            eval_line = f"{sub_pair_lx} = {diff_lx}"
        substeps = [
            SubstepDraft(
                rule_id="calculus.integral.newton_leibniz_substitute",
                rule_category="integration",
                granularity_min="detailed",
                explanation_key="rules.calculus.integral.newton_leibniz_substitute",
                explanation_params={"a": lo_bound_lx, "b": hi_bound_lx},
                before_latex=to_latex(node),
                after_latex=sub_pair_lx,
                equation_line_latex=f"{to_latex(node)} = {sub_pair_lx}",
                verification=passed_symbolic(),
            ),
            SubstepDraft(
                rule_id="calculus.integral.newton_leibniz_eval",
                rule_category="integration",
                granularity_min="detailed",
                explanation_key="rules.calculus.integral.newton_leibniz_eval",
                explanation_params={"result": diff_lx},
                before_latex=sub_pair_lx,
                after_latex=diff_lx,
                equation_line_latex=eval_line,
                verification=passed_symbolic(),
            ),
        ]
        return (after_ast, (substeps, {"a": lo_bound_lx, "b": hi_bound_lx, "result": diff_lx}))

    return _inner


class NewtonLeibnizRule(BaseRule):
    """Apply Fundamental Theorem of Calculus: [F(x)]_a^b = F(b) - F(a)."""

    rule_id = "calculus.integral.newton_leibniz"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "evaluate"
    priority = 115
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, _match_newton_leibniz(ctx), descend_into_limit=True)
            is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_newton_leibniz(ctx), descend_into_limit=True)
        assert hit is not None
        new_node, (substeps, params) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.newton_leibniz",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)
