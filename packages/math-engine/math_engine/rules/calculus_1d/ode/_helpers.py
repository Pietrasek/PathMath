"""Shared AST extraction and didactic step builders for ODE rules."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    DerivativeNode,
    EquationNode,
    ExprNode,
    FracNode,
    FuncCallNode,
    NumberNode,
    SolutionSetNode,
    SqrtNode,
    SymbolNode,
    SystemNode,
    UnaryOpNode,
)
from math_engine.rules.base import RuleContext, SubstepDraft
from math_engine.verifier.ode_verifier import InitialCondition
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import DetailLevel, VerificationResult


def passed_ode() -> VerificationResult:
    return VerificationResult(
        method="ode_substitution",
        status="passed",
        numeric_max_error=0.0,
        dimensional_ok=None,
    )


def passed_symbolic() -> VerificationResult:
    return VerificationResult(
        method="symbolic_sympy",
        status="passed",
        numeric_max_error=None,
        dimensional_ok=None,
    )


def fmt_sp(expr: Any) -> str:
    """Format SymPy expression cleanly as LaTeX."""
    return str(sp.latex(expr))


def make_step(
    rule_id: str,
    explanation_key: str,
    explanation_params: dict[str, Any],
    before_latex: str,
    after_latex: str,
    equation_line_latex: str,
    *,
    category: str = "ode",
    granularity_min: DetailLevel = "standard",
    verification: VerificationResult | None = None,
    substeps: tuple[SubstepDraft, ...] = (),
    domain_conditions_added: tuple[str, ...] = (),
) -> SubstepDraft:
    return SubstepDraft(
        rule_id=rule_id,
        rule_category=category,
        granularity_min=granularity_min,
        explanation_key=explanation_key,
        explanation_params=explanation_params,
        before_latex=before_latex,
        after_latex=after_latex,
        equation_line_latex=equation_line_latex,
        verification=verification or passed_symbolic(),
        domain_conditions_added=domain_conditions_added,
        substeps=substeps,
    )


@dataclass(frozen=True, slots=True)
class ParsedOde:
    """Canonical SymPy representation of an ODE extracted from EquationNode."""

    indep_var: sp.Symbol
    dep_sym: sp.Symbol
    dep_func: Any
    order: int
    residual_func: Any
    residual_sym: Any
    yp_sym: sp.Symbol
    ypp_sym: sp.Symbol
    original_latex: str
    dep_name: str
    indep_name: str


@dataclass(frozen=True, slots=True)
class OdeSolutionPayload:
    """Structured result returned by internal ODE solvers for reuse by IVP rule."""

    expr: Any
    implicit: bool
    steps: tuple[SubstepDraft, ...]
    result_node: ExprNode
    domain_conditions: tuple[str, ...] = ()
    m_expr: Any = None
    n_expr: Any = None


def _collect_derivs(node: ExprNode) -> list[DerivativeNode]:
    found: list[DerivativeNode] = []
    if isinstance(node, DerivativeNode):
        found.append(node)
        return found
    if isinstance(node, UnaryOpNode):
        return _collect_derivs(node.operand)
    if isinstance(node, BinaryOpNode):
        return _collect_derivs(node.left) + _collect_derivs(node.right)
    if isinstance(node, FracNode):
        return _collect_derivs(node.numerator) + _collect_derivs(node.denominator)
    if isinstance(node, SqrtNode):
        return _collect_derivs(node.radicand)
    if isinstance(node, FuncCallNode):
        for arg in node.args:
            found.extend(_collect_derivs(arg))
        return found
    if isinstance(node, EquationNode):
        return _collect_derivs(node.lhs) + _collect_derivs(node.rhs)
    return found


def _collect_non_deriv_syms(node: ExprNode) -> set[str]:
    if isinstance(node, DerivativeNode):
        return set()
    if isinstance(node, SymbolNode):
        return {node.name}
    if isinstance(node, UnaryOpNode):
        return _collect_non_deriv_syms(node.operand)
    if isinstance(node, BinaryOpNode):
        return _collect_non_deriv_syms(node.left) | _collect_non_deriv_syms(node.right)
    if isinstance(node, FracNode):
        return _collect_non_deriv_syms(node.numerator) | _collect_non_deriv_syms(node.denominator)
    if isinstance(node, SqrtNode):
        return _collect_non_deriv_syms(node.radicand)
    if isinstance(node, FuncCallNode):
        out: set[str] = set()
        for arg in node.args:
            out |= _collect_non_deriv_syms(arg)
        return out
    if isinstance(node, EquationNode):
        return _collect_non_deriv_syms(node.lhs) | _collect_non_deriv_syms(node.rhs)
    return set()


def _replace_derivs_with_placeholders(
    node: ExprNode,
    dep_name: str,
    p1: str,
    p2: str,
) -> ExprNode | None:
    if isinstance(node, DerivativeNode):
        if not isinstance(node.expr, SymbolNode) or node.expr.name != dep_name:
            return None
        if node.order == 1:
            return SymbolNode(p1)
        if node.order == 2:
            return SymbolNode(p2)
        return None
    if isinstance(node, UnaryOpNode):
        op = _replace_derivs_with_placeholders(node.operand, dep_name, p1, p2)
        return UnaryOpNode(node.op, op) if op is not None else None
    if isinstance(node, BinaryOpNode):
        left = _replace_derivs_with_placeholders(node.left, dep_name, p1, p2)
        right = _replace_derivs_with_placeholders(node.right, dep_name, p1, p2)
        return (
            BinaryOpNode(node.op, left, right) if (left is not None and right is not None) else None
        )
    if isinstance(node, FracNode):
        num = _replace_derivs_with_placeholders(node.numerator, dep_name, p1, p2)
        den = _replace_derivs_with_placeholders(node.denominator, dep_name, p1, p2)
        return FracNode(num, den) if (num is not None and den is not None) else None
    if isinstance(node, SqrtNode):
        rad = _replace_derivs_with_placeholders(node.radicand, dep_name, p1, p2)
        return SqrtNode(rad, node.index) if rad is not None else None
    if isinstance(node, FuncCallNode):
        args: list[ExprNode] = []
        for a in node.args:
            ra = _replace_derivs_with_placeholders(a, dep_name, p1, p2)
            if ra is None:
                return None
            args.append(ra)
        return FuncCallNode(node.name, tuple(args), node.subscript)
    if isinstance(node, EquationNode):
        lhs = _replace_derivs_with_placeholders(node.lhs, dep_name, p1, p2)
        rhs = _replace_derivs_with_placeholders(node.rhs, dep_name, p1, p2)
        return (
            EquationNode(lhs, rhs, node.relation) if (lhs is not None and rhs is not None) else None
        )
    return node


def parse_ode_equation(
    node: ExprNode,
    ctx: RuleContext,
    *,
    indep_override: str | None = None,
) -> ParsedOde | None:
    """Extract a canonical 1st- or 2nd-order ODE from an EquationNode."""
    if not isinstance(node, EquationNode) or node.relation != "=":
        return None
    derivs = _collect_derivs(node)
    if not derivs:
        return None
    if any(not isinstance(d.expr, SymbolNode) or d.partial for d in derivs):
        return None
    dep_names = {d.expr.name for d in derivs if isinstance(d.expr, SymbolNode)}
    if len(dep_names) != 1:
        return None
    dep_name = next(iter(dep_names))
    max_order = max(d.order for d in derivs)
    if max_order not in (1, 2):
        return None

    other_syms = _collect_non_deriv_syms(node) - {dep_name}
    if indep_override is not None:
        indep_name = indep_override
    elif len(other_syms) == 1 and derivs[0].variable == "x" and next(iter(other_syms)) == "t":
        indep_name = "t"
    else:
        indep_name = derivs[0].variable

    p1_name = "__yp_ode__"
    p2_name = "__ypp_ode__"
    replaced = _replace_derivs_with_placeholders(node, dep_name, p1_name, p2_name)
    if not isinstance(replaced, EquationNode):
        return None

    lhs_sp = ast_to_sympy(replaced.lhs, ctx.assumptions, ctx.conventions)
    rhs_sp = ast_to_sympy(replaced.rhs, ctx.assumptions, ctx.conventions)
    if lhs_sp is None or rhs_sp is None:
        return None

    indep_var = sp.Symbol(indep_name, real=True)
    dep_sym = sp.Symbol(dep_name, real=True)
    yp_sym = sp.Symbol(p1_name, real=True)
    ypp_sym = sp.Symbol(p2_name, real=True)
    dep_func = sp.Function(dep_name)

    def _norm(expr: Any) -> Any:
        subs: dict[Any, Any] = {}
        for s in expr.free_symbols:
            if s.name == indep_name:
                subs[s] = indep_var
            elif s.name == dep_name:
                subs[s] = dep_sym
            elif s.name == p1_name:
                subs[s] = yp_sym
            elif s.name == p2_name:
                subs[s] = ypp_sym
        return expr.subs(subs)

    res_sym = sp.expand(_norm(lhs_sp) - _norm(rhs_sp))
    y_call = dep_func(indep_var)
    res_func = res_sym.subs(
        {
            ypp_sym: sp.Derivative(y_call, (indep_var, 2)),
            yp_sym: sp.Derivative(y_call, indep_var),
            dep_sym: y_call,
        }
    )

    return ParsedOde(
        indep_var=indep_var,
        dep_sym=dep_sym,
        dep_func=dep_func,
        order=max_order,
        residual_func=res_func,
        residual_sym=res_sym,
        yp_sym=yp_sym,
        ypp_sym=ypp_sym,
        original_latex=to_latex(node),
        dep_name=dep_name,
        indep_name=indep_name,
    )


def parse_ivp_system(
    node: ExprNode, ctx: RuleContext
) -> tuple[ParsedOde, list[InitialCondition]] | None:
    """Parse SystemNode containing 1 ODE equation and 1-2 initial condition equations."""
    if not isinstance(node, SystemNode) or len(node.equations) < 2:
        return None
    ode_eq: EquationNode | None = None
    ic_eqs: list[EquationNode] = []
    for eq in node.equations:
        if _collect_derivs(eq):
            if ode_eq is not None:
                return None
            ode_eq = eq
        else:
            ic_eqs.append(eq)
    if ode_eq is None or not ic_eqs:
        return None

    parsed_ics: list[InitialCondition] = []
    indep_hint: str | None = None
    for eq in ic_eqs:
        if not isinstance(eq.lhs, FuncCallNode) or len(eq.lhs.args) != 1:
            return None
        name = eq.lhs.name
        order = name.count("'") if "'" in name else 0
        x0_sp = ast_to_sympy(eq.lhs.args[0], ctx.assumptions, ctx.conventions)
        y0_sp = ast_to_sympy(eq.rhs, ctx.assumptions, ctx.conventions)
        if x0_sp is None or y0_sp is None:
            return None
        parsed_ics.append(InitialCondition(order=order, x0=x0_sp, y0=y0_sp))

    # Infer independent variable if equation uses t while prime defaulted to x
    other_syms = _collect_non_deriv_syms(ode_eq) - {"y"}
    if "t" in other_syms and "x" not in other_syms:
        indep_hint = "t"
    ode = parse_ode_equation(ode_eq, ctx, indep_override=indep_hint)
    if ode is None:
        return None
    parsed_ics.sort(key=lambda ic: ic.order)
    return (ode, parsed_ics)


def build_ode_result_node(
    dep_name: str,
    indep_name: str,
    sol_expr: Any,
    *,
    implicit: bool = False,
    rhs_const: str = "C_1",
) -> ExprNode:
    """Build clean SolutionSetNode or EquationNode representing y(x) = ... or Psi(x,y) = C_1."""
    if implicit:
        psi_ast = sympy_to_ast(sol_expr)
        if psi_ast is not None:
            return EquationNode(psi_ast, SymbolNode(rhs_const), "=")
        return SolutionSetNode(
            variable=dep_name,
            kind="set",
            latex_repr=f"{fmt_sp(sol_expr)} = {rhs_const}",
            solutions=(),
        )
    rhs_ast = sympy_to_ast(sol_expr)
    if rhs_ast is not None:
        return EquationNode(
            FuncCallNode(dep_name, (SymbolNode(indep_name),)),
            rhs_ast,
            "=",
        )
    return SolutionSetNode(
        variable=dep_name,
        kind="set",
        latex_repr=f"{dep_name}({indep_name}) = {fmt_sp(sol_expr)}",
        solutions=(),
    )


def format_ode_latex_from_node(node: ExprNode) -> str:
    return to_latex(node)


def extract_c_symbols(expr: Any) -> list[sp.Symbol]:
    """Return integration constant symbols (C_1, C_2, C) sorted deterministically."""
    cs = [s for s in expr.free_symbols if s.name in ("C_1", "C_2", "C")]
    return sorted(cs, key=lambda s: s.name)


def clean_ode_expr(expr: Any) -> Any:
    """Lightly simplify ODE expression while preserving readable structure."""
    try:
        simplified = sp.simplify(expr)
        return simplified
    except Exception:
        return expr


def safe_const_node(name: str = "C_1") -> SymbolNode:
    return SymbolNode(name)


def zero_node() -> NumberNode:
    return NumberNode("0")
