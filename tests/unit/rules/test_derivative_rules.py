"""Unit and property-based tests for Sprint 02 1D derivative rules."""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from math_engine import solve_expression
from math_engine.context.assumptions import AssumptionContext
from math_engine.parser import parse_latex
from math_engine.verifier.symbolic_sympy import verify_symbolic_equivalence
from shared_schemas import AssumptionItem, ConventionProfile, StepNode


def _collect_rules(steps: list[StepNode]) -> set[str]:
    out: set[str] = set()
    for step in steps:
        out.add(step.rule_id)
        if step.substeps:
            out.update(_collect_rules(step.substeps))
    return out


def test_derivative_log_respects_ln_vs_log10_convention() -> None:
    x_pos = [AssumptionItem(symbol="x", predicate="gt", value="0")]

    doc_ln = solve_expression(
        r"\frac{d}{dx} \log(x)",
        assumptions=x_pos,
        conventions=ConventionProfile(log_base="ln"),
        detail_level="detailed",
    )
    assert doc_ln.status == "solved"
    assert doc_ln.result is not None
    assert doc_ln.result.latex == r"\frac{1}{x}"
    assert "calculus.derivative.ln" in _collect_rules(doc_ln.steps)

    doc_log10 = solve_expression(
        r"\frac{d}{dx} \log(x)",
        assumptions=x_pos,
        conventions=ConventionProfile(log_base="log10"),
        detail_level="detailed",
    )
    assert doc_log10.status == "solved"
    assert doc_log10.result is not None
    assert "calculus.derivative.log_base" in _collect_rules(doc_log10.steps)
    ver = verify_symbolic_equivalence(
        parse_latex(doc_log10.result.latex or ""),
        parse_latex(r"\frac{1}{x \ln(10)}"),
        AssumptionContext.from_list(x_pos),
        ConventionProfile(log_base="log10"),
    )
    assert ver.status == "passed"


def test_derivative_log10_chain_rule_has_substeps_and_domain() -> None:
    doc = solve_expression(r"\frac{d}{dx} \log_{10}(x^2 + 1)", detail_level="detailed")
    assert doc.status == "solved"
    assert doc.verification_summary.all_steps_verified is True
    assert doc.result is not None
    assert any("x^{2} + 1 > 0" in cond for cond in doc.result.domain_conditions)
    step_ids = [step.rule_id for step in doc.steps]
    assert step_ids.index("calculus.derivative.power_rule") < step_ids.index(
        "calculus.derivative.constant"
    )
    assert step_ids[-1] == "algebra.fraction_multiply"
    rules = _collect_rules(doc.steps)
    assert "calculus.derivative.chain_rule" in rules
    assert "calculus.derivative.chain_identify" in rules
    assert "calculus.derivative.chain_outer" in rules
    ver = verify_symbolic_equivalence(
        parse_latex(doc.result.latex or ""),
        parse_latex(r"\frac{2x}{(x^2 + 1)\ln(10)}"),
        AssumptionContext(),
        ConventionProfile(),
    )
    assert ver.status == "passed"


def test_logarithmic_and_implicit_derivatives() -> None:
    doc_logdiff = solve_expression(
        r"\frac{d}{dx} x^x",
        assumptions=[AssumptionItem(symbol="x", predicate="gt", value="0")],
        detail_level="detailed",
    )
    assert doc_logdiff.status == "solved"
    assert "calculus.derivative.logarithmic_diff" in _collect_rules(doc_logdiff.steps)

    doc_imp = solve_expression(
        "x^2 + y^2 = 1",
        operation="implicit_derivative",
        detail_level="detailed",
    )
    assert doc_imp.status == "solved"
    assert doc_imp.result is not None
    assert doc_imp.result.latex == r"-\frac{x}{y}"
    assert "calculus.derivative.implicit" in _collect_rules(doc_imp.steps)


@settings(max_examples=20, deadline=None)
@given(
    n=st.integers(min_value=2, max_value=7),
    k=st.integers(min_value=1, max_value=6),
)
def test_property_power_and_constant_multiple_derivative(n: int, k: int) -> None:
    expr = rf"\frac{{d}}{{dx}} ({k} x^{{{n}}})"
    expected = rf"{k * n} x^{{{n - 1}}}"
    doc = solve_expression(expr, detail_level="standard")
    assert doc.status == "solved"
    assert doc.result is not None
    assert doc.verification_summary.all_steps_verified is True
    ver = verify_symbolic_equivalence(
        parse_latex(doc.result.latex or ""),
        parse_latex(expected),
        AssumptionContext(),
        ConventionProfile(),
    )
    assert ver.status == "passed"


@settings(max_examples=20, deadline=None)
@given(k=st.integers(min_value=1, max_value=9))
def test_property_chain_rule_sin(k: int) -> None:
    expr = rf"\frac{{d}}{{dx}} \sin({k}x)"
    expected = rf"{k} \cos({k}x)"
    doc = solve_expression(expr, detail_level="standard")
    assert doc.status == "solved"
    assert doc.result is not None
    ver = verify_symbolic_equivalence(
        parse_latex(doc.result.latex or ""),
        parse_latex(expected),
        AssumptionContext(),
        ConventionProfile(),
    )
    assert ver.status == "passed"
