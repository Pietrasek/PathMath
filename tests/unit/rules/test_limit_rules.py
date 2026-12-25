"""Unit tests for Sprint 02 1D limit rules."""

from __future__ import annotations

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


def test_lhopital_detailed_emits_indeterminate_and_diff_substeps() -> None:
    doc = solve_expression(
        r"\lim_{x \to 0} \frac{e^{2x} - 1 - 2x}{x^2}",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    assert doc.verification_summary.all_steps_verified is True
    assert doc.result is not None
    assert doc.result.latex == "2"
    rules = _collect_rules(doc.steps)
    assert "calculus.limit.lhopital" in rules
    assert "calculus.limit.indeterminate_check" in rules
    assert "calculus.limit.lhopital_diff_num" in rules
    assert "calculus.limit.lhopital_diff_den" in rules


def test_conjugate_infinity_limit_evaluates_cleanly() -> None:
    doc = solve_expression(
        r"\lim_{x \to \infty} (\sqrt{x^2 + x} - x)",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    assert doc.result is not None
    assert doc.result.latex == r"\frac{1}{2}"
    rules = _collect_rules(doc.steps)
    assert "calculus.limit.rationalize_conjugate" in rules
    assert "calculus.limit.divide_highest_power" in rules


def test_special_log_limit_respects_log_base_convention() -> None:
    doc_ln = solve_expression(
        r"\lim_{x \to 0} \frac{\log(1 + x)}{x}",
        conventions=ConventionProfile(log_base="ln"),
        detail_level="detailed",
    )
    assert doc_ln.status == "solved"
    assert doc_ln.result is not None
    assert doc_ln.result.latex == "1"

    doc_log10 = solve_expression(
        r"\lim_{x \to 0} \frac{\log(1 + x)}{x}",
        conventions=ConventionProfile(log_base="log10"),
        detail_level="detailed",
    )
    assert doc_log10.status == "solved"
    assert doc_log10.result is not None
    ver = verify_symbolic_equivalence(
        parse_latex(doc_log10.result.latex or ""),
        parse_latex(r"\frac{1}{\ln(10)}"),
        AssumptionContext(),
        ConventionProfile(log_base="log10"),
    )
    assert ver.status == "passed"


def test_special_euler_limit_formats_e_power() -> None:
    doc = solve_expression(
        r"\lim_{x \to \infty} \left(1 + \frac{2}{x}\right)^x",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    assert doc.result is not None
    assert doc.result.latex == "e^{2}"
    assert "calculus.limit.special_euler" in _collect_rules(doc.steps)


def test_one_sided_limits_at_zero() -> None:
    doc_plus = solve_expression(r"\lim_{x \to 0^+} \frac{1}{x}", detail_level="standard")
    doc_minus = solve_expression(r"\lim_{x \to 0^-} \frac{1}{x}", detail_level="standard")
    assert doc_plus.status == "solved" and doc_plus.result is not None
    assert doc_minus.status == "solved" and doc_minus.result is not None
    assert doc_plus.result.latex == r"\infty"
    assert doc_minus.result.latex == r"-\infty"
