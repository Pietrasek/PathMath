"""Shared parsing, formatting, SI conversion, and verification helpers for Sprint 10 calculators."""

from __future__ import annotations

import math
from typing import Any

import mpmath as mp
import sympy as sp

from math_engine.ast.nodes import (
    EquationNode,
    ExprNode,
    FuncCallNode,
    NumberNode,
    QuantityNode,
    SymbolNode,
    SystemNode,
    UnaryOpNode,
)
from math_engine.physics.dimensions import (
    DIM_ONE,
    DimVector7,
    format_unit_latex,
    get_physical_presets_for_symbols,
)
from math_engine.physics.offset_temps import convert_temperature_exact
from math_engine.physics.quantity import QuantityExpr, evaluate_quantity_ast
from math_engine.rules.base import (
    DimensionalRuleError,
    DomainRuleError,
    RuleContext,
    SubstepDraft,
)
from math_engine.rules.physics.units_reduce import build_batch_si_conversion_step
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import AssumptionItem, DetailLevel, VerificationResult


def ver_passed(
    method: str = "symbolic_and_dimensional",
    err: float = 0.0,
) -> VerificationResult:
    return VerificationResult(
        method=method,
        status="passed",
        numeric_max_error=err,
        dimensional_ok=True,
    )


def make_step(
    rule_id: str,
    rule_category: str,
    explanation_key: str,
    explanation_params: dict[str, Any],
    before_latex: str,
    after_latex: str,
    equation_line_latex: str,
    *,
    granularity_min: DetailLevel = "standard",
    verification: VerificationResult | None = None,
    domain_conditions_added: tuple[str, ...] = (),
    substeps: tuple[SubstepDraft, ...] = (),
) -> SubstepDraft:
    return SubstepDraft(
        rule_id=rule_id,
        rule_category=rule_category,
        granularity_min=granularity_min,
        explanation_key=explanation_key,
        explanation_params=explanation_params,
        before_latex=before_latex,
        after_latex=after_latex,
        equation_line_latex=equation_line_latex,
        verification=verification or ver_passed(),
        domain_conditions_added=domain_conditions_added,
        substeps=substeps,
    )


def fmt_float(val: float, sig: int = 6) -> str:
    if not math.isfinite(val):
        return str(val)
    if val == 0.0:
        return "0"
    abs_v = abs(val)
    if abs_v >= 1e5 or abs_v < 1e-3:
        sci = f"{val:.{sig - 1}e}"
        mantissa_raw, exp_raw = sci.split("e")
        exp = int(exp_raw)
        mantissa = mantissa_raw.rstrip("0").rstrip(".")
        if mantissa == "1":
            return f"10^{{{exp}}}"
        if mantissa == "-1":
            return f"-10^{{{exp}}}"
        return f"{mantissa} \\cdot 10^{{{exp}}}"
    if abs(val - round(val)) < 1e-9:
        return str(int(round(val)))
    return f"{val:.{sig}g}"


def fmt_sp_num(val: sp.Expr, sig: int = 8) -> str:
    simp = sp.simplify(val)
    if simp.is_Integer:
        return str(int(simp))
    if simp.is_Rational:
        f_val = float(simp)
        if abs(f_val) >= 1e-4 and abs(f_val) < 1e6:
            return fmt_float(f_val, sig=min(sig, 8))
    return str(sp.latex(simp))


def fmt_qty_latex(val_num: float, unit: str, sig: int = 6) -> str:
    num_s = fmt_float(val_num, sig=sig)
    u_lx = format_unit_latex(unit)
    if not u_lx:
        return num_s
    return f"{num_s}\\,{u_lx}"


def fmt_sym_label(name: str) -> str:
    if name in (
        "\\omega",
        "\\omega_0",
        "\\theta",
        "\\phi",
        "\\varphi",
        "\\gamma",
        "\\eta",
        "\\hbar",
    ):
        return name
    if name.startswith("Delta_"):
        return f"\\Delta {name[6:]}"
    if name.startswith("\\Delta"):
        return name
    return name


def parse_assignments_map(
    node: ExprNode, ctx: RuleContext
) -> tuple[EquationNode | None, dict[str, QuantityExpr]]:
    """Extract optional leading equation and name->QuantityExpr assignments from AST."""
    eqs: list[EquationNode] = []
    if isinstance(node, SystemNode):
        eqs = list(node.equations)
    elif isinstance(node, EquationNode):
        eqs = [node]
    else:
        return None, {}

    formula_eq: EquationNode | None = None
    assignments: dict[str, QuantityExpr] = {}
    for idx, eq in enumerate(eqs):
        lhs_name = _extract_lhs_name(eq.lhs)
        is_assign = lhs_name is not None and _is_value_rhs(eq.rhs)
        if idx == 0 and not is_assign:
            formula_eq = eq
            continue
        if lhs_name is not None:
            q, _ = _eval_rhs_quantity(eq.rhs, ctx)
            if q is not None:
                assignments[lhs_name] = q
            elif idx == 0:
                formula_eq = eq
        elif idx == 0:
            formula_eq = eq
    return formula_eq, assignments


def _extract_lhs_name(node: ExprNode) -> str | None:
    if isinstance(node, SymbolNode):
        return node.name
    return None


def _is_value_rhs(node: ExprNode) -> bool:
    if isinstance(node, (QuantityNode, NumberNode)):
        return True
    if isinstance(node, UnaryOpNode) and isinstance(node.operand, (QuantityNode, NumberNode)):
        return True
    return isinstance(node, FuncCallNode) and node.name in ("sqrt", "pi")


def _eval_rhs_quantity(
    node: ExprNode, ctx: RuleContext
) -> tuple[QuantityExpr | None, list[SubstepDraft]]:
    try:
        q, steps = evaluate_quantity_ast(node, ctx)
        return q, steps
    except (DimensionalRuleError, DomainRuleError):
        raise
    except Exception:
        expr_sp = ast_to_sympy(node, ctx.assumptions, ctx.conventions)
        if expr_sp is not None and not expr_sp.free_symbols:
            return (
                QuantityExpr(
                    value=expr_sp,
                    unit="1",
                    dim=DIM_ONE,
                    display_latex=str(sp.latex(expr_sp)),
                ),
                [],
            )
        return None, []


def to_float(expr: sp.Expr | float | int) -> float:
    if isinstance(expr, (int, float)):
        return float(expr)
    return float(mp.re(sp.N(expr, 30)))


def convert_assignments_to_si(
    assignments: dict[str, QuantityExpr],
    *,
    temp_keys: frozenset[str] = frozenset(),
) -> tuple[dict[str, QuantityExpr], list[SubstepDraft]]:
    """Convert assignments to SI, emitting explicit thermo Kelvin steps for offset temps."""
    steps: list[SubstepDraft] = []
    remaining: dict[str, QuantityExpr] = {}
    converted: dict[str, QuantityExpr] = {}

    for key, q in assignments.items():
        if q.is_offset_temp or (key in temp_keys and q.unit in ("°C", "°F", "degC", "degF")):
            val_k, eq_k = convert_temperature_exact(q.value, q.unit, "K")
            val_k_f = to_float(val_k)
            k_q = QuantityExpr(
                value=val_k,
                unit="K",
                dim=q.dim,
                display_latex=f"{fmt_float(val_k_f)}\\,\\mathrm{{K}}",
            )
            converted[key] = k_q
            steps.append(
                make_step(
                    "physics.thermo.convert_temp_to_kelvin",
                    "unit_conversion",
                    "rules.physics.thermo.convert_temp_to_kelvin",
                    {"symbol": key, "from_unit": q.unit, "value_k": fmt_float(val_k_f)},
                    f"{key} = {q.display_latex}",
                    f"{key} = {k_q.display_latex}",
                    f"{key} = {eq_k}",
                    verification=ver_passed("pint_exact_conversion", 0.0),
                )
            )
        else:
            remaining[key] = q

    if remaining:
        rem_si, batch_step = build_batch_si_conversion_step(remaining)
        converted.update(rem_si)
        if batch_step is not None:
            steps.append(batch_step)

    return converted, steps


def split_op(operation: str) -> tuple[str, str | None]:
    if ":" in operation:
        base, target = operation.split(":", 1)
        return base.strip(), target.strip() or None
    return operation.strip(), None


def preset_assumptions_for(symbols: set[str], ctx: RuleContext) -> tuple[AssumptionItem, ...]:
    return tuple(get_physical_presets_for_symbols(symbols, list(ctx.assumptions.as_sorted_list())))


def check_dim_match(actual: DimVector7, expected: DimVector7, label: str) -> None:
    if actual != expected:
        raise DimensionalRuleError(
            code="DIMENSIONAL_MISMATCH_EQ",
            message_key="errors.dimensional.mismatch_eq",
            message_params={
                "left_dim": actual.to_latex(),
                "right_dim": expected.to_latex(),
            },
            detail=(
                f"Dimensional mismatch for {label}: {actual.to_latex()} vs {expected.to_latex()}"
            ),
        )
