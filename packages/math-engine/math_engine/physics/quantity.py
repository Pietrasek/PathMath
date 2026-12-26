"""Dimensional QuantityExpr evaluator enforcing SI homogeneity and safety checks."""

from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction
from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    ConstantNode,
    EquationNode,
    ExprNode,
    FracNode,
    FuncCallNode,
    NumberNode,
    QuantityNode,
    SqrtNode,
    SymbolNode,
    UnaryOpNode,
    UnitNode,
)
from math_engine.physics.dimensions import (
    DIM_ONE,
    SYMBOL_DEFAULT_DIMENSIONS,
    DimVector7,
    format_unit_latex,
    preferred_si_unit,
)
from math_engine.physics.offset_temps import (
    convert_temperature_exact,
    validate_offset_temp_op,
)
from math_engine.physics.pint_bridge import (
    is_base_si_unit_str,
    parse_unit_info,
)
from math_engine.rules.base import DimensionalRuleError, RuleContext, SubstepDraft
from shared_schemas import DimensionalOperand, VerificationResult


def _dim_ok() -> VerificationResult:
    return VerificationResult(
        method="dimensional_vector",
        status="passed",
        numeric_max_error=0.0,
        dimensional_ok=True,
    )


@dataclass(frozen=True, slots=True)
class QuantityExpr:
    value: sp.Expr
    unit: str
    dim: DimVector7
    display_latex: str
    is_offset_temp: bool = False
    is_delta_temp: bool = False
    is_angle: bool = False

    def to_operand(self) -> DimensionalOperand:
        return DimensionalOperand(
            latex=self.display_latex,
            unit=self.unit,
            dimension_vector=self.dim.to_schema(),
        )


def _format_qty_latex(value: sp.Expr, unit: str) -> str:
    val_lx = str(sp.latex(sp.simplify(value)))
    u_lx = format_unit_latex(unit)
    if not u_lx:
        return val_lx
    return f"{val_lx}\\,{u_lx}"


def _number_to_exact(raw: str) -> sp.Expr:
    if "." in raw:
        return sp.Rational(raw)
    return sp.Integer(int(raw))


def _ensure_si_non_offset(q: QuantityExpr, steps: list[SubstepDraft]) -> QuantityExpr:
    """Convert a non-offset quantity into canonical SI unit if needed."""
    if q.is_offset_temp:
        val_k, eq_lx = convert_temperature_exact(q.value, q.unit, "K")
        out_lx = _format_qty_latex(val_k, "K")
        steps.append(
            SubstepDraft(
                rule_id="physics.units.convert_offset_temp",
                rule_category="unit_conversion",
                granularity_min="standard",
                explanation_key="rules.physics.units.convert_offset_temp",
                explanation_params={"src_unit": q.unit, "dst_unit": "K"},
                before_latex=q.display_latex,
                after_latex=out_lx,
                equation_line_latex=eq_lx,
                verification=VerificationResult(
                    method="pint_exact_conversion",
                    status="passed",
                    numeric_max_error=0.0,
                    dimensional_ok=True,
                ),
            )
        )
        return QuantityExpr(value=val_k, unit="K", dim=q.dim, display_latex=out_lx)
    if q.dim.is_dimensionless() and not q.is_angle:
        return q
    if is_base_si_unit_str(q.unit):
        return q
    u_info = parse_unit_info(q.unit)
    if u_info.to_si_factor == 1 and u_info.si_unit == q.unit:
        return q
    si_val = sp.simplify(q.value * u_info.to_si_factor)
    si_u = u_info.si_unit
    out_lx = _format_qty_latex(si_val, si_u)
    factor_lx = sp.latex(u_info.to_si_factor)
    if (
        u_info.to_si_factor.is_Rational
        and u_info.to_si_factor.q != 1
        and u_info.to_si_factor.p == 1
    ):
        frac_lx = (
            f"\\frac{{1\\,{format_unit_latex(si_u)}}}"
            f"{{{u_info.to_si_factor.q}\\,{format_unit_latex(q.unit)}}}"
        )
    else:
        frac_lx = (
            f"\\frac{{{factor_lx}\\,{format_unit_latex(si_u)}}}{{1\\,{format_unit_latex(q.unit)}}}"
        )
    steps.append(
        SubstepDraft(
            rule_id="physics.units.convert_to_si_base",
            rule_category="unit_conversion",
            granularity_min="standard",
            explanation_key="rules.physics.units.convert_to_si_base",
            explanation_params={"quantity_count": "1"},
            before_latex=q.display_latex,
            after_latex=out_lx,
            equation_line_latex=f"{q.display_latex} \\cdot {frac_lx} = {out_lx}",
            verification=VerificationResult(
                method="pint_exact_conversion",
                status="passed",
                numeric_max_error=0.0,
                dimensional_ok=True,
            ),
        )
    )
    return QuantityExpr(
        value=si_val,
        unit=si_u,
        dim=q.dim,
        display_latex=out_lx,
        is_delta_temp=q.is_delta_temp,
        is_angle=(si_u == "rad"),
    )


def _eval_scalar_expr(node: ExprNode) -> sp.Expr | None:
    if isinstance(node, NumberNode):
        return _number_to_exact(node.value)
    if isinstance(node, ConstantNode):
        return {"pi": sp.pi, "e": sp.E, "i": sp.I, "j": sp.I, "infty": sp.oo}[node.name]
    if isinstance(node, UnaryOpNode):
        op = _eval_scalar_expr(node.operand)
        if op is None:
            return None
        return -op if node.op == "-" else op
    if isinstance(node, BinaryOpNode):
        lft = _eval_scalar_expr(node.left)
        rgt = _eval_scalar_expr(node.right)
        if lft is None or rgt is None:
            return None
        if node.op == "+":
            return lft + rgt
        if node.op == "-":
            return lft - rgt
        if node.op == "*":
            return lft * rgt
        if node.op == "/":
            return lft / rgt
        return lft**rgt
    if isinstance(node, FracNode):
        n = _eval_scalar_expr(node.numerator)
        d = _eval_scalar_expr(node.denominator)
        return n / d if n is not None and d is not None else None
    if isinstance(node, SqrtNode):
        rad = _eval_scalar_expr(node.radicand)
        if rad is None:
            return None
        if node.index is None:
            return sp.sqrt(rad)
        idx = _eval_scalar_expr(node.index)
        return rad ** (sp.Integer(1) / idx) if idx is not None else None
    return None


def evaluate_quantity_ast(
    node: ExprNode,
    ctx: RuleContext,
    env: dict[str, QuantityExpr] | None = None,
) -> tuple[QuantityExpr, list[SubstepDraft]]:
    """Recursively evaluate an AST containing quantities while enforcing dimensional rules."""
    _ = ctx
    steps: list[SubstepDraft] = []
    local_env = env or {}

    if isinstance(node, NumberNode):
        val = _number_to_exact(node.value)
        return QuantityExpr(value=val, unit="1", dim=DIM_ONE, display_latex=node.value), steps

    if isinstance(node, ConstantNode):
        val = {"pi": sp.pi, "e": sp.E, "i": sp.I, "j": sp.I, "infty": sp.oo}[node.name]
        return QuantityExpr(value=val, unit="1", dim=DIM_ONE, display_latex=to_latex(node)), steps

    if isinstance(node, SymbolNode):
        if node.name in local_env:
            return local_env[node.name], steps
        sym_dim = SYMBOL_DEFAULT_DIMENSIONS.get(node.name)
        if sym_dim is None:
            return QuantityExpr(
                value=sp.Symbol(node.name),
                unit="1",
                dim=DIM_ONE,
                display_latex=to_latex(node),
            ), steps
        return QuantityExpr(
            value=sp.Symbol(node.name),
            unit=preferred_si_unit(sym_dim),
            dim=sym_dim,
            display_latex=to_latex(node),
        ), steps

    if isinstance(node, UnitNode):
        u_info = parse_unit_info(node.text)
        return QuantityExpr(
            value=sp.Integer(1),
            unit=u_info.display_unit,
            dim=u_info.dim,
            display_latex=format_unit_latex(u_info.display_unit),
            is_offset_temp=u_info.is_offset_temp,
            is_delta_temp=u_info.is_delta_temp,
            is_angle=u_info.is_angle,
        ), steps

    # CRITICAL: Fold UnaryOpNode("-", QuantityNode(num, unit)) BEFORE offset-temp conversion
    if isinstance(node, UnaryOpNode):
        if isinstance(node.operand, QuantityNode):
            mag = _eval_scalar_expr(node.operand.expr)
            if mag is not None:
                signed_mag = -mag if node.op == "-" else mag
                u_info = parse_unit_info(node.operand.unit.text)
                disp = _format_qty_latex(signed_mag, u_info.display_unit)
                return (
                    QuantityExpr(
                        value=signed_mag,
                        unit=u_info.display_unit,
                        dim=u_info.dim,
                        display_latex=disp,
                        is_offset_temp=u_info.is_offset_temp,
                        is_delta_temp=u_info.is_delta_temp,
                        is_angle=u_info.is_angle,
                    ),
                    steps,
                )
        inner_q, inner_steps = evaluate_quantity_ast(node.operand, ctx, local_env)
        steps.extend(inner_steps)
        val = -inner_q.value if node.op == "-" else inner_q.value
        disp = _format_qty_latex(val, inner_q.unit)
        return (
            QuantityExpr(
                value=val,
                unit=inner_q.unit,
                dim=inner_q.dim,
                display_latex=disp,
                is_offset_temp=inner_q.is_offset_temp,
                is_delta_temp=inner_q.is_delta_temp,
                is_angle=inner_q.is_angle,
            ),
            steps,
        )

    if isinstance(node, QuantityNode):
        inner_q, inner_steps = evaluate_quantity_ast(node.expr, ctx, local_env)
        steps.extend(inner_steps)
        u_info = parse_unit_info(node.unit.text)
        # If inner expression already carries a unit, multiply them (e.g. 2 m · 3 s edge case)
        if not inner_q.dim.is_dimensionless():
            validate_offset_temp_op(
                "*",
                inner_q.display_latex,
                inner_q.unit,
                inner_q.is_offset_temp,
                format_unit_latex(u_info.display_unit),
                u_info.display_unit,
                u_info.is_offset_temp,
            )
            new_dim = inner_q.dim * u_info.dim
            new_u = preferred_si_unit(new_dim)
            return (
                QuantityExpr(
                    value=inner_q.value,
                    unit=new_u,
                    dim=new_dim,
                    display_latex=_format_qty_latex(inner_q.value, new_u),
                ),
                steps,
            )
        disp = _format_qty_latex(inner_q.value, u_info.display_unit)
        return (
            QuantityExpr(
                value=inner_q.value,
                unit=u_info.display_unit,
                dim=u_info.dim,
                display_latex=disp,
                is_offset_temp=u_info.is_offset_temp,
                is_delta_temp=u_info.is_delta_temp,
                is_angle=u_info.is_angle,
            ),
            steps,
        )

    if isinstance(node, BinaryOpNode):
        lhs_q, l_steps = evaluate_quantity_ast(node.left, ctx, local_env)
        rhs_q, r_steps = evaluate_quantity_ast(node.right, ctx, local_env)
        steps.extend(l_steps)
        steps.extend(r_steps)

        if node.op in ("+", "-"):
            validate_offset_temp_op(
                node.op,
                lhs_q.display_latex,
                lhs_q.unit,
                lhs_q.is_offset_temp,
                rhs_q.display_latex,
                rhs_q.unit,
                rhs_q.is_offset_temp,
            )
            if lhs_q.dim != rhs_q.dim:
                raise DimensionalRuleError(
                    code="DIMENSIONAL_MISMATCH_ADD",
                    message_key="errors.dimensional.mismatch_add",
                    message_params={
                        "lhs_expr": lhs_q.display_latex,
                        "lhs_dim": lhs_q.dim.to_latex(),
                        "lhs_unit": lhs_q.unit,
                        "rhs_expr": rhs_q.display_latex,
                        "rhs_dim": rhs_q.dim.to_latex(),
                        "rhs_unit": rhs_q.unit,
                        "suggestion_latex": "v + a \\cdot t",
                    },
                    detail=(
                        f"Dimensional mismatch in '{node.op}': "
                        f"{lhs_q.dim.to_latex()} vs {rhs_q.dim.to_latex()}."
                    ),
                    operands=[lhs_q.to_operand(), rhs_q.to_operand()],
                )
            # Offset temperature difference -> ΔK
            if lhs_q.is_offset_temp and rhs_q.is_offset_temp and node.op == "-":
                lk, _ = convert_temperature_exact(lhs_q.value, lhs_q.unit, "K")
                rk, _ = convert_temperature_exact(rhs_q.value, rhs_q.unit, "K")
                val = sp.simplify(lk - rk)
                out_lx = _format_qty_latex(val, "ΔK")
                return QuantityExpr(
                    value=val,
                    unit="ΔK",
                    dim=lhs_q.dim,
                    display_latex=out_lx,
                    is_delta_temp=True,
                ), steps
            # Offset ± delta
            if lhs_q.is_offset_temp and rhs_q.is_delta_temp:
                rk_delta, _ = convert_temperature_exact(rhs_q.value, rhs_q.unit, "delta_K")
                l_c, _ = convert_temperature_exact(lhs_q.value, lhs_q.unit, "K")
                val_k = sp.simplify(l_c + rk_delta if node.op == "+" else l_c - rk_delta)
                val_out, _ = convert_temperature_exact(val_k, "K", lhs_q.unit)
                return QuantityExpr(
                    value=val_out,
                    unit=lhs_q.unit,
                    dim=lhs_q.dim,
                    display_latex=_format_qty_latex(val_out, lhs_q.unit),
                    is_offset_temp=True,
                ), steps
            if rhs_q.is_offset_temp and lhs_q.is_delta_temp and node.op == "+":
                lk_delta, _ = convert_temperature_exact(lhs_q.value, lhs_q.unit, "delta_K")
                r_k, _ = convert_temperature_exact(rhs_q.value, rhs_q.unit, "K")
                val_k = sp.simplify(r_k + lk_delta)
                val_out, _ = convert_temperature_exact(val_k, "K", rhs_q.unit)
                return QuantityExpr(
                    value=val_out,
                    unit=rhs_q.unit,
                    dim=rhs_q.dim,
                    display_latex=_format_qty_latex(val_out, rhs_q.unit),
                    is_offset_temp=True,
                ), steps

            lhs_si = _ensure_si_non_offset(lhs_q, steps)
            rhs_si = _ensure_si_non_offset(rhs_q, steps)
            val = sp.simplify(
                lhs_si.value + rhs_si.value if node.op == "+" else lhs_si.value - rhs_si.value
            )
            out_u = preferred_si_unit(lhs_si.dim)
            return QuantityExpr(
                value=val,
                unit=out_u,
                dim=lhs_si.dim,
                display_latex=_format_qty_latex(val, out_u),
            ), steps

        if node.op in ("*", "/"):
            validate_offset_temp_op(
                node.op,
                lhs_q.display_latex,
                lhs_q.unit,
                lhs_q.is_offset_temp,
                rhs_q.display_latex,
                rhs_q.unit,
                rhs_q.is_offset_temp,
            )
            lhs_si = _ensure_si_non_offset(lhs_q, steps)
            rhs_si = _ensure_si_non_offset(rhs_q, steps)
            if node.op == "*":
                new_dim = lhs_si.dim * rhs_si.dim
                val = sp.simplify(lhs_si.value * rhs_si.value)
            else:
                new_dim = lhs_si.dim / rhs_si.dim
                val = sp.simplify(lhs_si.value / rhs_si.value)
            out_u = preferred_si_unit(new_dim)
            return QuantityExpr(
                value=val,
                unit=out_u,
                dim=new_dim,
                display_latex=_format_qty_latex(val, out_u),
            ), steps

        # Power node.op == "^"
        if not rhs_q.dim.is_dimensionless():
            raise DimensionalRuleError(
                code="DIMENSIONLESS_ARG_REQUIRED",
                message_key="errors.dimensional.dimensionless_arg_required",
                message_params={
                    "func": "^",
                    "arg_expr": rhs_q.display_latex,
                    "arg_dim": rhs_q.dim.to_latex(),
                },
                detail=f"Exponent must be dimensionless, got {rhs_q.dim.to_latex()}.",
                operands=[rhs_q.to_operand()],
            )
        validate_offset_temp_op(
            "^",
            lhs_q.display_latex,
            lhs_q.unit,
            lhs_q.is_offset_temp,
            rhs_q.display_latex,
            rhs_q.unit,
            rhs_q.is_offset_temp,
            rhs_exponent=rhs_q.value,
        )
        lhs_si = _ensure_si_non_offset(lhs_q, steps)
        if rhs_q.value.is_number:
            exp_frac = Fraction(str(sp.nsimplify(rhs_q.value))).limit_denominator(100)
        else:
            exp_frac = Fraction(1)
        new_dim = lhs_si.dim**exp_frac
        val = sp.simplify(lhs_si.value**rhs_q.value)
        out_u = preferred_si_unit(new_dim)
        return QuantityExpr(
            value=val,
            unit=out_u,
            dim=new_dim,
            display_latex=_format_qty_latex(val, out_u),
        ), steps

    if isinstance(node, FracNode):
        num_q, n_steps = evaluate_quantity_ast(node.numerator, ctx, local_env)
        den_q, d_steps = evaluate_quantity_ast(node.denominator, ctx, local_env)
        steps.extend(n_steps)
        steps.extend(d_steps)
        validate_offset_temp_op(
            "/",
            num_q.display_latex,
            num_q.unit,
            num_q.is_offset_temp,
            den_q.display_latex,
            den_q.unit,
            den_q.is_offset_temp,
        )
        num_si = _ensure_si_non_offset(num_q, steps)
        den_si = _ensure_si_non_offset(den_q, steps)
        new_dim = num_si.dim / den_si.dim
        val = sp.simplify(num_si.value / den_si.value)
        out_u = preferred_si_unit(new_dim)
        return QuantityExpr(
            value=val,
            unit=out_u,
            dim=new_dim,
            display_latex=_format_qty_latex(val, out_u),
        ), steps

    if isinstance(node, SqrtNode):
        rad_q, r_steps = evaluate_quantity_ast(node.radicand, ctx, local_env)
        steps.extend(r_steps)
        rad_si = _ensure_si_non_offset(rad_q, steps)
        idx_frac = Fraction(1, 2)
        if node.index is not None:
            idx_q, i_steps = evaluate_quantity_ast(node.index, ctx, local_env)
            steps.extend(i_steps)
            if not idx_q.dim.is_dimensionless():
                raise DimensionalRuleError(
                    code="DIMENSIONLESS_ARG_REQUIRED",
                    message_key="errors.dimensional.dimensionless_arg_required",
                    message_params={
                        "func": "sqrt",
                        "arg_expr": idx_q.display_latex,
                        "arg_dim": idx_q.dim.to_latex(),
                    },
                    detail="Root index must be dimensionless.",
                    operands=[idx_q.to_operand()],
                )
            idx_frac = Fraction(1) / Fraction(str(sp.nsimplify(idx_q.value))).limit_denominator(100)
        new_dim = rad_si.dim**idx_frac
        val = sp.simplify(rad_si.value ** sp.Rational(idx_frac.numerator, idx_frac.denominator))
        out_u = preferred_si_unit(new_dim)
        return QuantityExpr(
            value=val,
            unit=out_u,
            dim=new_dim,
            display_latex=_format_qty_latex(val, out_u),
        ), steps

    if isinstance(node, FuncCallNode) and len(node.args) == 1:
        arg_q, a_steps = evaluate_quantity_ast(node.args[0], ctx, local_env)
        steps.extend(a_steps)
        trig_fns = {"sin", "cos", "tan", "cot", "sec", "csc"}
        dimless_fns = {"exp", "ln", "log", "sinh", "cosh", "tanh", "arcsin", "arccos", "arctan"}
        if node.name in trig_fns:
            if not arg_q.dim.is_dimensionless():
                raise DimensionalRuleError(
                    code="DIMENSIONLESS_ARG_REQUIRED",
                    message_key="errors.dimensional.dimensionless_arg_required",
                    message_params={
                        "func": node.name,
                        "arg_expr": arg_q.display_latex,
                        "arg_dim": arg_q.dim.to_latex(),
                    },
                    detail=f"Trig function '{node.name}' requires dimensionless/angle argument.",
                    operands=[arg_q.to_operand()],
                )
            arg_val = arg_q.value
            if arg_q.unit in ("deg", "degree"):
                arg_val = sp.simplify(arg_q.value * sp.pi / 180)
                steps.append(
                    SubstepDraft(
                        rule_id="physics.units.convert_to_si_base",
                        rule_category="unit_conversion",
                        granularity_min="standard",
                        explanation_key="rules.physics.units.convert_to_si_base",
                        explanation_params={"quantity_count": "1"},
                        before_latex=arg_q.display_latex,
                        after_latex=f"{sp.latex(arg_val)}\\,\\mathrm{{rad}}",
                        equation_line_latex=(
                            f"{arg_q.display_latex} \\cdot \\frac{{\\pi\\,\\mathrm{{rad}}}}"
                            f"{{180\\,\\mathrm{{deg}}}} = {sp.latex(arg_val)}\\,\\mathrm{{rad}}"
                        ),
                        verification=_dim_ok(),
                    )
                )
            fn_map: dict[str, Any] = {
                "sin": sp.sin,
                "cos": sp.cos,
                "tan": sp.tan,
                "cot": sp.cot,
                "sec": sp.sec,
                "csc": sp.csc,
            }
            res_val = sp.simplify(fn_map[node.name](arg_val))
            return QuantityExpr(
                value=res_val, unit="1", dim=DIM_ONE, display_latex=sp.latex(res_val)
            ), steps

        if node.name in dimless_fns:
            if not arg_q.dim.is_dimensionless() or arg_q.is_angle:
                raise DimensionalRuleError(
                    code="DIMENSIONLESS_ARG_REQUIRED",
                    message_key="errors.dimensional.dimensionless_arg_required",
                    message_params={
                        "func": node.name,
                        "arg_expr": arg_q.display_latex,
                        "arg_dim": arg_q.dim.to_latex(),
                    },
                    detail=(
                        f"Function '{node.name}' requires dimensionless argument, "
                        f"got {arg_q.dim.to_latex()}."
                    ),
                    operands=[arg_q.to_operand()],
                )
            dfn_map: dict[str, Any] = {
                "exp": sp.exp,
                "ln": sp.log,
                "log": (lambda x: sp.log(x, 10)) if ctx.conventions.log_base == "log10" else sp.log,
                "sinh": sp.sinh,
                "cosh": sp.cosh,
                "tanh": sp.tanh,
                "arcsin": sp.asin,
                "arccos": sp.acos,
                "arctan": sp.atan,
            }
            res_val = sp.simplify(dfn_map[node.name](arg_q.value))
            return QuantityExpr(
                value=res_val, unit="1", dim=DIM_ONE, display_latex=sp.latex(res_val)
            ), steps

    if isinstance(node, EquationNode):
        lhs_q, l_steps = evaluate_quantity_ast(node.lhs, ctx, local_env)
        rhs_q, r_steps = evaluate_quantity_ast(node.rhs, ctx, local_env)
        steps.extend(l_steps)
        steps.extend(r_steps)
        if lhs_q.dim != rhs_q.dim:
            raise DimensionalRuleError(
                code="DIMENSIONAL_MISMATCH_EQ",
                message_key="errors.dimensional.mismatch_eq",
                message_params={
                    "lhs_expr": lhs_q.display_latex,
                    "lhs_dim": lhs_q.dim.to_latex(),
                    "lhs_unit": lhs_q.unit,
                    "rhs_expr": rhs_q.display_latex,
                    "rhs_dim": rhs_q.dim.to_latex(),
                    "rhs_unit": rhs_q.unit,
                },
                detail=(
                    f"Dimensional mismatch in equation: "
                    f"{lhs_q.dim.to_latex()} != {rhs_q.dim.to_latex()}."
                ),
                operands=[lhs_q.to_operand(), rhs_q.to_operand()],
            )
        return lhs_q, steps

    raise DimensionalRuleError(
        code="UNSUPPORTED_QUANTITY_EXPR",
        message_key="errors.unsupported.expression",
        message_params={"module": ctx.module},
        detail=f"Unsupported expression in dimensional evaluator: {type(node).__name__}",
    )
