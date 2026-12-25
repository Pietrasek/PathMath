"""Unit and property-based tests for Sprint 02 symbolic algebra rules."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from math_engine import solve_expression
from math_engine.context.assumptions import AssumptionContext
from math_engine.parser import parse_latex
from math_engine.verifier.symbolic_sympy import verify_symbolic_equivalence
from shared_schemas import ConventionProfile, StepNode


def _collect_rules(steps: list[StepNode]) -> set[str]:
    out: set[str] = set()
    for step in steps:
        out.add(step.rule_id)
        if step.substeps:
            out.update(_collect_rules(step.substeps))
    return out


def test_quadratic_equation_detailed_has_discriminant_substeps() -> None:
    doc = solve_expression("x^2 - 5x + 6 = 0", operation="solve", detail_level="detailed")
    assert doc.status == "solved"
    assert doc.verification_summary.all_steps_verified is True
    assert doc.result is not None
    assert doc.result.latex == r"x \in \left\{2, 3\right\}"
    assert [s.rule_id for s in doc.steps[0].substeps] == [
        "algebra.equation.standard_form",
        "algebra.quadratic.discriminant",
        "algebra.quadratic.sqrt_discriminant",
        "algebra.quadratic.roots",
    ]
    rules = _collect_rules(doc.steps)
    assert "algebra.equation.quadratic" in rules
    assert "algebra.quadratic.discriminant" in rules
    assert "algebra.quadratic.sqrt_discriminant" in rules
    assert "algebra.quadratic.roots" in rules


def test_linear_inequality_flips_sign_on_negative_divisor() -> None:
    doc = solve_expression("-2x + 4 > 0", operation="inequality", detail_level="detailed")
    assert doc.status == "solved"
    assert doc.result is not None
    assert doc.result.latex == r"x \in \left(-\infty, 2\right)"
    assert "algebra.inequality.flip_sign" in _collect_rules(doc.steps)


def test_rational_equation_tracks_domain_condition() -> None:
    doc = solve_expression(r"\frac{1}{x - 2} = 1", operation="solve", detail_level="detailed")
    assert doc.status == "solved"
    assert doc.result is not None
    assert doc.result.latex == "x = 3"
    assert any("2" in cond and "\\neq" in cond for cond in doc.result.domain_conditions)


def test_log_convention_ln_vs_log10_in_algebra() -> None:
    doc_log10 = solve_expression(
        r"\log(100)",
        conventions=ConventionProfile(log_base="log10"),
        detail_level="detailed",
    )
    assert doc_log10.status == "solved"
    assert doc_log10.result is not None
    assert doc_log10.result.latex == "2"

    doc_ln = solve_expression(
        r"\log(e^3)",
        conventions=ConventionProfile(log_base="ln"),
        detail_level="detailed",
    )
    assert doc_ln.status == "solved"
    assert doc_ln.result is not None
    assert doc_ln.result.latex == "3"


@settings(max_examples=20, deadline=None)
@given(b=st.integers(min_value=1, max_value=9))
def test_property_binomial_square_expand(b: int) -> None:
    latex = f"(x + {b})^2"
    doc = solve_expression(latex, operation="expand", detail_level="standard")
    assert doc.status == "solved"
    assert doc.result is not None
    assert doc.verification_summary.all_steps_verified is True
    ver = verify_symbolic_equivalence(
        parse_latex(latex),
        parse_latex(doc.result.latex or ""),
        AssumptionContext(),
        ConventionProfile(),
    )
    assert ver.status == "passed"


@settings(max_examples=20, deadline=None)
@given(
    a=st.integers(min_value=1, max_value=9),
    x0=st.integers(min_value=-10, max_value=10),
    c=st.integers(min_value=-10, max_value=10),
)
def test_property_linear_equation_solution(a: int, x0: int, c: int) -> None:
    rhs = a * x0 + c
    sign = "+" if c >= 0 else "-"
    latex = f"{a}x {sign} {abs(c)} = {rhs}"
    doc = solve_expression(latex, operation="solve", detail_level="standard")
    assert doc.status == "solved"
    assert doc.result is not None
    assert doc.result.latex == f"x = {x0}"
    assert doc.verification_summary.all_steps_verified is True
