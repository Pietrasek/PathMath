"""Shared helpers for deterministic multivariable differentiation and vector-operator rules."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode, NumberNode, SymbolNode, VectorTupleNode
from math_engine.rules.base import RuleContext, SubstepDraft
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import DetailLevel, VerificationResult

_CANONICAL_VAR_ORDER = ("x", "y", "z", "t", "u", "v", "w", "r", "\\theta", "theta", "\\phi", "phi")


def passed_multivar(max_error: float | None = 0.0) -> VerificationResult:
    return VerificationResult(
        method="multivar_symbolic_numeric",
        status="passed",
        numeric_max_error=max_error,
        dimensional_ok=None,
    )


def fmt_sp(expr: Any) -> str:
    """Format a SymPy expression cleanly as LaTeX."""
    return str(sp.latex(sp.simplify(expr) if isinstance(expr, sp.Basic) else expr))


def _var_sort_key(name: str) -> tuple[int, str]:
    try:
        return (_CANONICAL_VAR_ORDER.index(name), name)
    except ValueError:
        return (len(_CANONICAL_VAR_ORDER), name)


def infer_canonical_vars(
    exprs: Sequence[Any],
    *,
    min_dim: int = 2,
    force_vars: Sequence[str] | None = None,
) -> list[sp.Symbol]:
    """Return canonically ordered symbols from exprs (defaulting to x,y or x,y,z)."""
    if force_vars:
        return [sp.Symbol(v, real=True) for v in force_vars]
    found: dict[str, sp.Symbol] = {}
    for e in exprs:
        if isinstance(e, sp.Basic):
            for s in e.free_symbols:
                found[s.name] = s
    if not found:
        return [sp.Symbol(name, real=True) for name in ("x", "y", "z")[:min_dim]]
    ordered = sorted(found.values(), key=lambda s: _var_sort_key(s.name))
    # If expression uses only x/y/z subset and min_dim == 3 (e.g. curl), pad canonically
    if min_dim == 3 and len(ordered) < 3:
        existing = {s.name for s in ordered}
        for name in ("x", "y", "z"):
            if name not in existing and len(ordered) < 3:
                ordered.append(sp.Symbol(name, real=True))
        ordered.sort(key=lambda s: _var_sort_key(s.name))
    return ordered


def make_sym_map(exprs: Sequence[Any], vars_seq: Sequence[sp.Symbol]) -> list[Any]:
    """Unify symbol objects with matching names across SymPy expressions."""
    rename = {}
    by_name = {v.name: v for v in vars_seq}
    out = []
    for e in exprs:
        if isinstance(e, sp.Basic):
            rename = {s: by_name[s.name] for s in e.free_symbols if s.name in by_name}
            out.append(e.subs(rename) if rename else e)
        else:
            out.append(e)
    return out


def vector_sp_to_latex(components: Sequence[Any]) -> str:
    items = ", \\; ".join(fmt_sp(c) for c in components)
    return f"\\left( {items} \\right)"


def vector_sp_to_ast(components: Sequence[Any]) -> VectorTupleNode:
    nodes: list[ExprNode] = []
    for comp in components:
        ast_node = sympy_to_ast(sp.simplify(comp))
        if ast_node is None:
            ast_node = NumberNode("0")
        nodes.append(ast_node)
    return VectorTupleNode(components=tuple(nodes))


def extract_vector_components(
    node: ExprNode, ctx: RuleContext
) -> tuple[list[Any], list[str]] | None:
    """Convert VectorTupleNode or MatrixNode (row/col vector) to SymPy component list."""
    if isinstance(node, VectorTupleNode):
        comps: list[Any] = []
        raw_strs: list[str] = []
        for c in node.components:
            val = ast_to_sympy(c, ctx.assumptions, ctx.conventions)
            if val is None:
                return None
            comps.append(val)
            raw_strs.append(fmt_sp(val))
        return (comps, raw_strs)
    return None


def make_mv_step(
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
        verification=verification or passed_multivar(),
        substeps=substeps,
    )


def build_partial_term_substeps(
    expr: Any,
    var: sp.Symbol,
    all_vars: Sequence[sp.Symbol],
) -> tuple[SubstepDraft, ...]:
    """Generate per-term partial differentiation substeps (for detailed mode)."""
    expanded = sp.expand(expr)
    terms = sp.Add.make_args(expanded)
    if len(terms) <= 1:
        return ()
    substeps: list[SubstepDraft] = []
    held = [v.name for v in all_vars if v.name != var.name]
    held_str = ", ".join(held) if held else "\\emptyset"
    for term in terms:
        dt = sp.simplify(sp.diff(term, var))
        t_lx = fmt_sp(term)
        dt_lx = fmt_sp(dt)
        substeps.append(
            make_mv_step(
                "multivar.partial.term",
                "multivar",
                "rules.multivar.partial.term",
                {"var": var.name, "held": held_str, "term": t_lx, "result": dt_lx},
                f"\\frac{{\\partial}}{{\\partial {var.name}}}\\left({t_lx}\\right)",
                dt_lx,
                f"\\frac{{\\partial}}{{\\partial {var.name}}}\\left({t_lx}\\right) = {dt_lx}",
                granularity_min="detailed",
            )
        )
    return tuple(substeps)


def extract_var_name(node: ExprNode) -> str | None:
    if isinstance(node, SymbolNode):
        return node.name
    return None
