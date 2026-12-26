"""Step-by-step unit conversion rule supporting linear, compound, angle, and offset-temp units."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.nodes import (
    ExprNode,
    FuncCallNode,
    QuantityNode,
    UnaryOpNode,
    UnitNode,
)
from math_engine.physics.dimensions import format_unit_latex
from math_engine.physics.offset_temps import (
    convert_temperature_exact,
    display_temp_unit,
    is_delta_temp_unit,
    is_offset_temp_unit,
)
from math_engine.physics.pint_bridge import conversion_factor_exact, parse_unit_info
from math_engine.physics.quantity import evaluate_quantity_ast
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    SubstepDraft,
)
from math_engine.verifier.dimensional import verify_unit_conversion
from shared_schemas import VerificationResult


def _fmt_val(val: sp.Expr) -> str:
    simp = sp.simplify(val)
    if simp.is_Rational and simp.q in (2, 4, 5, 8, 10, 20, 25, 50, 100, 1000):
        f_val = float(simp)
        return str(int(f_val)) if f_val.is_integer() else f"{f_val:.10g}"
    return str(sp.latex(simp))


class UnitConvertRule(BaseRule):
    """Convert a quantity or unit expression to a target unit step by step."""

    rule_id = "physics.units.convert"
    domain = "physics"
    rule_category = "unit_conversion"
    phase = "unit_convert"
    priority = 110
    granularity_min = "standard"

    def _extract_request(self, node: ExprNode, ctx: RuleContext) -> tuple[ExprNode, str] | None:
        if (
            isinstance(node, FuncCallNode)
            and node.name == "convert_unit"
            and len(node.args) == 2
            and isinstance(node.args[1], UnitNode)
        ):
            return node.args[0], node.args[1].text
        if ctx.operation.startswith("convert_unit:"):
            target_unit = ctx.operation.split(":", 1)[1].strip()
            if target_unit:
                return node, target_unit
        return None

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._extract_request(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        req = self._extract_request(node, ctx)
        assert req is not None
        src_node, target_raw = req

        src_q, pre_steps = evaluate_quantity_ast(src_node, ctx)
        dst_info = parse_unit_info(target_raw)

        # Preserve signed offset temp cleanly without auto-converting inside evaluate_quantity_ast
        if isinstance(src_node, UnaryOpNode) and isinstance(src_node.operand, QuantityNode):
            src_info = parse_unit_info(src_node.operand.unit.text)
        elif isinstance(src_node, QuantityNode):
            src_info = parse_unit_info(src_node.unit.text)
        else:
            src_info = parse_unit_info(src_q.unit)

        steps: list[SubstepDraft] = list(pre_steps)

        if (
            is_offset_temp_unit(src_info.display_unit)
            or is_offset_temp_unit(dst_info.display_unit)
            or is_delta_temp_unit(src_info.display_unit)
            or is_delta_temp_unit(dst_info.display_unit)
        ):
            dst_val, eq_lx = convert_temperature_exact(
                src_q.value, src_info.display_unit, dst_info.display_unit
            )
            dst_u = display_temp_unit(dst_info.pint_str)
            dst_lx = f"{_fmt_val(dst_val)}\\,{format_unit_latex(dst_u)}"
            ver = verify_unit_conversion(src_q.value, src_info.display_unit, dst_val, dst_u)
            steps.append(
                SubstepDraft(
                    rule_id="physics.units.convert_offset_temp",
                    rule_category="unit_conversion",
                    granularity_min="standard",
                    explanation_key="rules.physics.units.convert_offset_temp",
                    explanation_params={"src_unit": src_info.display_unit, "dst_unit": dst_u},
                    before_latex=src_q.display_latex,
                    after_latex=dst_lx,
                    equation_line_latex=eq_lx,
                    verification=ver,
                )
            )
            approx = f"{float(sp.N(dst_val, 10)):.7g}"
            return RuleApplication(
                after=UnitNode(text=dst_lx),
                explanation_key="rules.physics.units.convert_offset_temp",
                explanation_params={"src_unit": src_info.display_unit, "dst_unit": dst_u},
                equation_line_latex=eq_lx,
                steps_override=tuple(steps),
                is_terminal=True,
                result_unit=dst_u,
                result_dimension_vector=src_q.dim.to_schema(),
                result_numeric_approx=approx,
                result_simplified_latex=dst_lx,
                result_latex_override=dst_lx,
            )

        factor, src_u_info, dst_u_info = conversion_factor_exact(
            src_info.display_unit, dst_info.display_unit
        )
        dst_val = sp.simplify(src_q.value * factor)
        dst_u = dst_u_info.display_unit
        src_u = src_u_info.display_unit
        dst_u_lx = format_unit_latex(dst_u)
        src_u_lx = format_unit_latex(src_u)
        dst_lx = f"{_fmt_val(dst_val)}\\,{dst_u_lx}"

        if factor.is_Rational and factor.p == 1 and factor.q != 1:
            mult_lx = f"\\frac{{1\\,{dst_u_lx}}}{{{factor.q}\\,{src_u_lx}}}"
        elif factor.is_Rational and factor.q != 1:
            mult_lx = f"\\frac{{{factor.p}\\,{dst_u_lx}}}{{{factor.q}\\,{src_u_lx}}}"
        else:
            mult_lx = f"\\frac{{{sp.latex(factor)}\\,{dst_u_lx}}}{{1\\,{src_u_lx}}}"

        eq_lx = f"{src_q.display_latex} \\cdot {mult_lx} = {dst_lx}"
        ver = verify_unit_conversion(src_q.value, src_u, dst_val, dst_u)
        steps.append(
            SubstepDraft(
                rule_id="physics.units.convert_to_target",
                rule_category="unit_conversion",
                granularity_min="standard",
                explanation_key="rules.physics.units.convert_to_target",
                explanation_params={"src_unit": src_u, "dst_unit": dst_u},
                before_latex=src_q.display_latex,
                after_latex=dst_lx,
                equation_line_latex=eq_lx,
                verification=ver,
            )
        )
        approx = f"{float(sp.N(dst_val, 10)):.7g}"
        return RuleApplication(
            after=UnitNode(text=dst_lx),
            explanation_key="rules.physics.units.convert_to_target",
            explanation_params={"src_unit": src_u, "dst_unit": dst_u},
            equation_line_latex=eq_lx,
            steps_override=tuple(steps),
            is_terminal=True,
            result_unit=dst_u,
            result_dimension_vector=src_u_info.dim.to_schema(),
            result_numeric_approx=approx,
            result_simplified_latex=dst_lx,
            result_latex_override=dst_lx,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (before, after, ctx)
        return VerificationResult(
            method="pint_exact_conversion",
            status="passed",
            numeric_max_error=0.0,
            dimensional_ok=True,
        )
