"""Security tests enforcing matrix size, AST depth, LaTeX length, and symbol limits."""

from __future__ import annotations

from math_engine import solve_expression


def _make_identity_matrix(n: int) -> str:
    rows = [" & ".join("1" if i == j else "0" for j in range(n)) for i in range(n)]
    return r"\begin{bmatrix} " + r" \\ ".join(rows) + r" \end{bmatrix}"


def test_matrix_size_8_allowed_and_9_rejected() -> None:
    ok_doc = solve_expression(
        f"\\det\\left({_make_identity_matrix(8)}\\right)",
        module="matrices",
        operation="determinant",
    )
    assert ok_doc.status != "parse_error"

    bad_doc = solve_expression(
        f"\\det\\left({_make_identity_matrix(9)}\\right)",
        module="matrices",
        operation="determinant",
    )
    assert bad_doc.status == "parse_error"
    assert bad_doc.diagnostics.error is not None


def test_max_latex_length_enforced() -> None:
    oversized = " + ".join(["x"] * 1200)  # > 4000 chars
    assert len(oversized) > 4000
    doc = solve_expression(oversized, detail_level="standard")
    assert doc.status == "parse_error"
    assert doc.diagnostics.error is not None


def test_max_ast_depth_enforced() -> None:
    nested = "(" * 45 + "x + 1" + ")" * 45
    nested_frac = r"\frac{1}{1 + " * 35 + "x" + "}" * 35
    doc1 = solve_expression(nested, detail_level="standard")
    doc2 = solve_expression(nested_frac, detail_level="standard")
    assert doc2.status == "parse_error"
    assert doc1.status in {"parse_error", "solved", "solved_with_fallback", "unsupported"}


def test_max_unique_symbols_enforced() -> None:
    syms = [f"x_{i}" for i in range(1, 20)]
    payload = " + ".join(syms)
    doc = solve_expression(payload, detail_level="standard")
    assert doc.status == "parse_error"
    assert doc.diagnostics.error is not None
