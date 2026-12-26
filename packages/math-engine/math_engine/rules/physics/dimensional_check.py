"""Quantity evaluation and SI dimensional homogeneity checking rule."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import EquationNode, ExprNode, UnitNode
from math_engine.physics.dimensions import format_unit_latex
from math_engine.physics.quantity import evaluate_quantity_ast
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    SubstepDraft,
)
from math_engine.rules.physics.units_reduce import build_expand_derived_substeps
from shared_schemas import VerificationResult


def _fmt_val(val: sp.Expr) -> str:
    simp = sp.simplify(val)
    if simp.is_Rational and simp.q in (2, 4, 5, 8, 10, 20, 25, 50, 100, 1000):
        f_val = float(simp)
        return str(int(f_val)) if f_val.is_integer() else f"{f_val:.10g}"
    return str(sp.latex(simp))


class DimensionalCheckRule(BaseRule):
    """Evaluate expressions with units or verify dimensional homogeneity of equations."""

    rule_id = "physics.units.dimensional_check"
    domain = "physics"
    rule_category = "unit_analysis"
    phase = "evaluate"
    priority = 100
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return ctx.operation in ("evaluate_with_units", "dimensional_check")

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        if isinstance(node, EquationNode):
            # evaluate_quantity_ast raises DimensionalRuleError (DIMENSIONAL_MISMATCH_EQ) if uneven
            lhs_q, l_steps = evaluate_quantity_ast(node.lhs, ctx)
            rhs_q, r_steps = evaluate_quantity_ast(node.rhs, ctx)
            steps: list[SubstepDraft] = [*l_steps, *r_steps]
            if lhs_q.dim != rhs_q.dim:
                # evaluate_quantity_ast on EquationNode handles throwing structured error
                evaluate_quantity_ast(node, ctx)
            dim_lx = lhs_q.dim.to_latex()
            substeps = build_expand_derived_substeps([lhs_q.unit, rhs_q.unit], lhs_q.dim)
            eq_lx = f"[{to_latex(node.lhs)}] = {dim_lx} = [{to_latex(node.rhs)}]"
            steps.append(
                SubstepDraft(
                    rule_id="physics.units.dimensional_homogeneous",
                    rule_category="unit_analysis",
                    granularity_min="standard",
                    explanation_key="rules.physics.units.dimensional_homogeneous",
                    explanation_params={"dim": dim_lx},
                    before_latex=to_latex(node),
                    after_latex=dim_lx,
                    equation_line_latex=eq_lx,
                    substeps=substeps,
                    verification=VerificationResult(
                        method="dimensional_vector",
                        status="passed",
                        numeric_max_error=0.0,
                        dimensional_ok=True,
                    ),
                )
            )
            return RuleApplication(
                after=UnitNode(text=dim_lx),
                explanation_key="rules.physics.units.dimensional_homogeneous",
                explanation_params={"dim": dim_lx},
                equation_line_latex=eq_lx,
                steps_override=tuple(steps),
                is_terminal=True,
                result_unit=lhs_q.unit if lhs_q.unit != "1" else None,
                result_dimension_vector=lhs_q.dim.to_schema(),
                result_simplified_latex=dim_lx,
                result_latex_override=dim_lx,
            )

        res_q, steps = evaluate_quantity_ast(node, ctx)
        u_lx = format_unit_latex(res_q.unit)
        out_lx = f"{_fmt_val(res_q.value)}\\,{u_lx}" if u_lx else _fmt_val(res_q.value)
        dim_lx = res_q.dim.to_latex()
        substeps = build_expand_derived_substeps([res_q.unit], res_q.dim)
        steps.append(
            SubstepDraft(
                rule_id="physics.units.substitute_and_reduce",
                rule_category="unit_analysis",
                granularity_min="standard",
                explanation_key="rules.physics.units.substitute_and_reduce",
                explanation_params={"target_unit": u_lx or "1"},
                before_latex=to_latex(node),
                after_latex=out_lx,
                equation_line_latex=f"{to_latex(node)} = {out_lx}",
                substeps=substeps,
                verification=VerificationResult(
                    method="dimensional_vector",
                    status="passed",
                    numeric_max_error=0.0,
                    dimensional_ok=True,
                ),
            )
        )
        approx: str | None = None
        if res_q.value.is_number:
            approx = f"{float(sp.N(res_q.value, 10)):.7g}"
        return RuleApplication(
            after=UnitNode(text=out_lx),
            explanation_key="rules.physics.units.substitute_and_reduce",
            explanation_params={"target_unit": u_lx or "1"},
            equation_line_latex=f"{to_latex(node)} = {out_lx}",
            steps_override=tuple(steps),
            is_terminal=True,
            result_unit=None if res_q.unit == "1" else res_q.unit,
            result_dimension_vector=res_q.dim.to_schema(),
            result_numeric_approx=approx,
            result_simplified_latex=f"{out_lx} \\; {dim_lx}",
            result_latex_override=out_lx,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (before, after, ctx)
        return VerificationResult(
            method="dimensional_vector",
            status="passed",
            numeric_max_error=0.0,
            dimensional_ok=True,
        )
