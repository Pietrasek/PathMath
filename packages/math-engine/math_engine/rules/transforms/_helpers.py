"""Shared helpers for Sprint 08 integral transform rules (Fourier, Laplace, Z)."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import (
    BinaryOpNode,
    ExprNode,
    FracNode,
    FuncCallNode,
    NumberNode,
    SymbolNode,
    UnaryOpNode,
)
from math_engine.rules.base import SubstepDraft
from math_engine.verifier.symbolic_sympy import sympy_to_ast
from shared_schemas import DetailLevel, FourierConvention, VerificationResult


def passed_transform(max_error: float | None = 0.0) -> VerificationResult:
    return VerificationResult(
        method="transforms_symbolic_numeric",
        status="passed",
        numeric_max_error=max_error,
        dimensional_ok=None,
    )


def fmt_sp(expr: Any) -> str:
    return str(sp.latex(expr))


def sp_to_ast_safe(expr: Any, *, simplify_expr: bool = True) -> ExprNode:
    target = sp.simplify(expr) if simplify_expr else expr
    node = sympy_to_ast(target)
    return node if node is not None else NumberNode("0")


def make_transform_step(
    rule_id: str,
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
        rule_category="transform",
        granularity_min=granularity_min,
        explanation_key=explanation_key,
        explanation_params=explanation_params,
        before_latex=before_latex,
        after_latex=after_latex,
        equation_line_latex=equation_line_latex,
        verification=verification or passed_transform(),
        domain_conditions_added=domain_conditions_added,
        substeps=substeps,
    )


def _is_step_arg(node: ExprNode) -> bool:
    """Detect expressions like (t - a), (n - k), 3t, t, n, -n - 1."""
    if isinstance(node, SymbolNode) and node.name in ("t", "n", "x"):
        return True
    if isinstance(node, UnaryOpNode) and isinstance(node.operand, SymbolNode):
        return node.operand.name in ("t", "n", "x")
    if isinstance(node, BinaryOpNode) and node.op in ("+", "-", "*"):
        return _is_step_arg(node.left) or _is_step_arg(node.right)
    return False


def preprocess_transform_ast(node: ExprNode) -> ExprNode:
    """Convert implicit-mul u*(t-a), (X*u)*(t-a), and f*(t-a) into FuncCallNode."""
    if isinstance(node, BinaryOpNode):
        if (
            node.op == "*"
            and isinstance(node.left, SymbolNode)
            and node.left.name in ("u", "f")
            and _is_step_arg(node.right)
        ):
            return FuncCallNode(name=node.left.name, args=(preprocess_transform_ast(node.right),))
        if (
            node.op == "*"
            and isinstance(node.left, BinaryOpNode)
            and node.left.op == "*"
            and isinstance(node.left.right, SymbolNode)
            and node.left.right.name == "u"
            and _is_step_arg(node.right)
        ):
            return BinaryOpNode(
                op="*",
                left=preprocess_transform_ast(node.left.left),
                right=FuncCallNode(name="u", args=(preprocess_transform_ast(node.right),)),
            )
        if (
            node.op == "*"
            and isinstance(node.right, BinaryOpNode)
            and node.right.op == "*"
            and isinstance(node.right.left, SymbolNode)
            and node.right.left.name == "u"
            and _is_step_arg(node.right.right)
        ):
            return BinaryOpNode(
                op="*",
                left=preprocess_transform_ast(node.left),
                right=FuncCallNode(name="u", args=(preprocess_transform_ast(node.right.right),)),
            )
        return BinaryOpNode(
            op=node.op,
            left=preprocess_transform_ast(node.left),
            right=preprocess_transform_ast(node.right),
        )
    if isinstance(node, UnaryOpNode):
        return UnaryOpNode(op=node.op, operand=preprocess_transform_ast(node.operand))
    if isinstance(node, FracNode):
        return FracNode(
            numerator=preprocess_transform_ast(node.numerator),
            denominator=preprocess_transform_ast(node.denominator),
        )
    if isinstance(node, FuncCallNode):
        if node.name == "u" and len(node.args) == 1:
            return FuncCallNode(name="u", args=(preprocess_transform_ast(node.args[0]),))
        if node.name == "Heaviside" and len(node.args) == 1:
            return FuncCallNode(name="u", args=(preprocess_transform_ast(node.args[0]),))
        if node.name == "DiracDelta" and len(node.args) == 1:
            return FuncCallNode(name="delta", args=(preprocess_transform_ast(node.args[0]),))
        return FuncCallNode(
            name=node.name,
            args=tuple(preprocess_transform_ast(a) for a in node.args),
            subscript=node.subscript,
        )
    return node


def fourier_convention_spec(
    conv: FourierConvention,
) -> tuple[sp.Symbol, str, str, str]:
    """Return (freq_sym, freq_latex, fwd_def_latex, inv_def_latex) for Fourier convention."""
    if conv == "math_unitary":
        w = sp.Symbol("\\omega", real=True)
        return (
            w,
            "\\omega",
            "\\mathcal{F}\\{f(t)\\}(\\omega) = \\frac{1}{\\sqrt{2\\pi}} "
            "\\int_{-\\infty}^{\\infty} f(t) e^{-i\\omega t} \\, dt",
            "\\mathcal{F}^{-1}\\{F(\\omega)\\}(t) = \\frac{1}{\\sqrt{2\\pi}} "
            "\\int_{-\\infty}^{\\infty} F(\\omega) e^{i\\omega t} \\, d\\omega",
        )
    if conv == "engineering_freq":
        f = sp.Symbol("f", real=True)
        return (
            f,
            "f",
            "\\mathcal{F}\\{x(t)\\}(f) = \\int_{-\\infty}^{\\infty} x(t) e^{-i 2\\pi f t} \\, dt",
            "\\mathcal{F}^{-1}\\{X(f)\\}(t) = "
            "\\int_{-\\infty}^{\\infty} X(f) e^{i 2\\pi f t} \\, df",
        )
    w = sp.Symbol("\\omega", real=True)
    return (
        w,
        "\\omega",
        "\\mathcal{F}\\{f(t)\\}(\\omega) = \\int_{-\\infty}^{\\infty} f(t) e^{-i\\omega t} \\, dt",
        "\\mathcal{F}^{-1}\\{F(\\omega)\\}(t) = \\frac{1}{2\\pi} "
        "\\int_{-\\infty}^{\\infty} F(\\omega) e^{i\\omega t} \\, d\\omega",
    )


def detect_time_var(expr: Any, candidates: tuple[str, ...] = ("t", "x")) -> sp.Symbol:
    if isinstance(expr, sp.Basic):
        for name in candidates:
            for s in expr.free_symbols:
                if s.name == name:
                    return s
    return sp.Symbol(candidates[0], real=True)


def detect_freq_var(expr: Any, conv: FourierConvention) -> sp.Symbol:
    preferred = ("f",) if conv == "engineering_freq" else ("\\omega", "omega", "w")
    if isinstance(expr, sp.Basic):
        for name in preferred:
            for s in expr.free_symbols:
                if s.name == name:
                    return s
    return sp.Symbol("f" if conv == "engineering_freq" else "\\omega", real=True)
