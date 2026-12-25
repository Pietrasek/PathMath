"""Unit tests for safe Lark LaTeX parser, AST preservation, hashing, and SecurityGuard."""

from __future__ import annotations

import pytest

from math_engine.ast import (
    DerivativeNode,
    EquationNode,
    FracNode,
    FuncCallNode,
    IntegralNode,
    LimitNode,
    MatrixNode,
    QuantityNode,
    TransformNode,
    VectorOpNode,
    ast_hash,
    to_latex,
)
from math_engine.parser import (
    LatexParseError,
    SecurityGuardError,
    SecurityLimits,
    parse_latex,
)


def test_preserves_unevaluated_fraction_and_deterministic_hash() -> None:
    node_a = parse_latex(r"\frac{2 + 4}{8}")
    node_b = parse_latex(r"\frac{2+4}{8}")
    assert isinstance(node_a, FracNode)
    assert to_latex(node_a) == r"\frac{2 + 4}{8}"
    assert ast_hash(node_a) == ast_hash(node_b)


@pytest.mark.parametrize(
    ("latex", "expected_type"),
    [
        (r"\int_{0}^{\infty} x^3 e^{-ax}\,dx", IntegralNode),
        (r"\frac{\partial}{\partial x} x^2", DerivativeNode),
        (r"\lim_{x \to 0^+} \frac{\sin(x)}{x}", LimitNode),
        (r"\mathcal{F}\{e^{-t}\}", TransformNode),
        (r"\mathcal{L}^{-1}\{\frac{1}{s}\}", TransformNode),
        (r"\mathcal{Z}\{x\}", TransformNode),
        (r"\nabla \times \vec{F}", VectorOpNode),
        (r"\begin{bmatrix} 1 & 2 \\ 3 & 4 \end{bmatrix}", MatrixNode),
        (r"\Gamma(4)", FuncCallNode),
        (r"J_0(x)", FuncCallNode),
        (r"\operatorname{erf}(x)", FuncCallNode),
        (r"B(x, y)", FuncCallNode),
        (r"2\,\mathrm{kJ}", QuantityNode),
        (r"E_k = \frac{1}{2} m v^2", EquationNode),
    ],
)
def test_parses_math_and_physics_constructs(latex: str, expected_type: type[object]) -> None:
    node = parse_latex(latex)
    assert isinstance(node, expected_type)


def test_security_guard_rejects_length_limit() -> None:
    with pytest.raises(SecurityGuardError) as exc_info:
        parse_latex("x" * 4001)
    assert exc_info.value.code == "MAX_LATEX_LENGTH_EXCEEDED"


def test_security_guard_rejects_forbidden_commands() -> None:
    for payload in (r"\write18{id}", r"\input{/etc/passwd}", r"\include{secret}"):
        with pytest.raises(SecurityGuardError) as exc_info:
            parse_latex(payload)
        assert exc_info.value.code == "FORBIDDEN_LATEX_COMMAND"


def test_security_guard_rejects_deep_ast() -> None:
    deep = "(" * 40 + "x" + ")" * 40
    # Parentheses collapse in Transformer, so build nested fractions for real AST depth > 32.
    nested_frac = "x"
    for _ in range(35):
        nested_frac = rf"\frac{{1}}{{{nested_frac}}}"
    with pytest.raises(SecurityGuardError) as exc_info:
        parse_latex(nested_frac, limits=SecurityLimits(max_ast_depth=32))
    assert exc_info.value.code == "MAX_AST_DEPTH_EXCEEDED"
    assert parse_latex(deep) is not None


def test_security_guard_rejects_too_many_symbols() -> None:
    expr = " + ".join(
        chr(ord("a") + i) for i in range(18) if chr(ord("a") + i) not in ("e", "i", "j")
    )
    # Add subscripted symbols so we exceed 16 distinct symbols deterministically.
    expr = " + ".join(f"x_{i}" for i in range(17))
    with pytest.raises(SecurityGuardError) as exc_info:
        parse_latex(expr)
    assert exc_info.value.code == "MAX_SYMBOLS_EXCEEDED"


def test_security_guard_rejects_oversized_matrix() -> None:
    row = " & ".join(["1"] * 9)
    mat = r"\begin{bmatrix} " + r" \\ ".join([row] * 9) + r" \end{bmatrix}"
    with pytest.raises(SecurityGuardError) as exc_info:
        parse_latex(mat)
    assert exc_info.value.code == "MAX_MATRIX_SIZE_EXCEEDED"


def test_invalid_syntax_raises_structured_parse_error() -> None:
    with pytest.raises(LatexParseError) as exc_info:
        parse_latex(r"\frac{1}{")
    assert exc_info.value.position >= 0
