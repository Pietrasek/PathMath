"""Unit and property-based tests for Sprint 03 integrals, verifier, fallback 3A, and plots."""

from __future__ import annotations

import json
import math
from pathlib import Path

from hypothesis import given, settings
from hypothesis import strategies as st

from math_engine import solve_expression
from math_engine.ast.nodes import IntegralNode
from math_engine.context.assumptions import AssumptionContext
from math_engine.parser import parse_latex
from math_engine.plots.plot_spec_builder import MAX_PLOT_POINTS, build_plots_for_solution
from math_engine.rules.engine import StepEngine
from math_engine.verifier.integral_verifier import (
    verify_definite_integral,
    verify_indefinite_integral,
)
from shared_schemas import AssumptionItem, ConventionProfile, StepNode


def _all_rule_ids(steps: list[StepNode]) -> set[str]:
    out: set[str] = set()
    for s in steps:
        out.add(s.rule_id)
        if s.substeps:
            out.update(_all_rule_ids(s.substeps))
    return out


class TestIntegrationTechniques:
    def test_u_substitution_indefinite_substeps(self) -> None:
        doc = solve_expression(r"\int 2x e^{x^2} \, dx", detail_level="detailed")
        assert doc.status == "solved"
        assert doc.result is not None and "+ C" in (doc.result.latex or "")
        assert doc.verification_summary.all_steps_verified is True
        rules = _all_rule_ids(doc.steps)
        assert "calculus.integral.u_substitution" in rules
        assert "calculus.integral.u_sub_diff" in rules
        assert "calculus.integral.u_sub_backsub" in rules
        assert len(doc.plots) == 1
        assert doc.plots[0].type == "cartesian_2d"

    def test_u_substitution_definite_transforms_limits_and_plots_area(self) -> None:
        doc = solve_expression(r"\int_{0}^{1} 2x e^{x^2} \, dx", detail_level="detailed")
        assert doc.status == "solved"
        assert doc.verification_summary.all_steps_verified is True
        rules = _all_rule_ids(doc.steps)
        assert "calculus.integral.u_substitution" in rules
        assert "calculus.integral.transform_limits" in rules
        assert "calculus.integral.newton_leibniz" in rules
        assert len(doc.plots) == 1
        assert doc.plots[0].type == "cartesian_2d_area"
        assert any(s.get("fill") == "tozeroy" for s in doc.plots[0].series)

    def test_ibp_liate_and_definite(self) -> None:
        doc = solve_expression(r"\int_{0}^{1} x e^x \, dx", detail_level="detailed")
        assert doc.status == "solved"
        assert doc.result is not None and doc.result.latex == "1"
        assert doc.verification_summary.all_steps_verified is True
        rules = _all_rule_ids(doc.steps)
        assert "calculus.integral.by_parts" in rules
        assert "calculus.integral.ibp_choose" in rules
        assert "calculus.integral.ibp_formula" in rules

    def test_cyclic_ibp(self) -> None:
        doc = solve_expression(r"\int e^x \sin(x) \, dx", detail_level="detailed")
        assert doc.status == "solved"
        assert doc.verification_summary.all_steps_verified is True
        rules = _all_rule_ids(doc.steps)
        assert "calculus.integral.by_parts_cyclic" in rules
        assert "calculus.integral.ibp_cycle_detected" in rules
        assert "calculus.integral.ibp_solve_cyclic" in rules

    def test_partial_fractions_distinct_roots(self) -> None:
        doc = solve_expression(
            r"\int \frac{1}{x^2 - 1} \, dx",
            assumptions=[AssumptionItem(symbol="x", predicate="gt", value="1")],
            detail_level="detailed",
        )
        assert doc.status == "solved"
        assert doc.verification_summary.all_steps_verified is True
        assert "calculus.integral.partial_fractions" in _all_rule_ids(doc.steps)

    def test_trig_identity_sin_squared(self) -> None:
        doc = solve_expression(r"\int \sin^2(x) \, dx", detail_level="detailed")
        assert doc.status == "solved"
        assert doc.verification_summary.all_steps_verified is True
        assert "calculus.integral.trig_identity" in _all_rule_ids(doc.steps)

    def test_trig_substitution_sqrt(self) -> None:
        doc = solve_expression(r"\int \sqrt{1 - x^2} \, dx", detail_level="detailed")
        assert doc.status == "solved"
        assert doc.verification_summary.all_steps_verified is True
        assert "calculus.integral.trig_substitution" in _all_rule_ids(doc.steps)

    def test_weierstrass_substitution(self) -> None:
        doc = solve_expression(r"\int \frac{1}{2 + \cos(x)} \, dx", detail_level="detailed")
        assert doc.status in ("solved", "solved_with_fallback")
        assert doc.verification_summary.all_steps_verified is True

    def test_improper_convergent_and_divergent(self) -> None:
        conv = solve_expression(r"\int_{0}^{\infty} e^{-x} \, dx", detail_level="detailed")
        assert conv.status == "solved"
        assert conv.result is not None and conv.result.latex == "1"
        assert conv.verification_summary.all_steps_verified is True
        assert "calculus.integral.improper_limit" in _all_rule_ids(conv.steps)

        div = solve_expression(r"\int_{1}^{\infty} \frac{1}{x} \, dx", detail_level="detailed")
        assert div.status == "solved"
        assert div.result is not None and div.result.latex == r"\infty"
        assert div.verification_summary.all_steps_verified is True


class TestFallback3AAndTelemetry:
    def test_non_elementary_indefinite_emits_telemetry_and_verifies(self, tmp_path: Path) -> None:
        telemetry = tmp_path / "missing_rules.jsonl"
        engine = StepEngine(telemetry_path=telemetry)
        doc = engine.solve(r"\int e^{-x^2} \, dx", detail_level="detailed")
        assert doc.status == "solved_with_fallback"
        assert doc.diagnostics.fallback_used is True
        assert doc.diagnostics.fallback_warning_key == "errors.fallback.steps_unavailable_verified"
        assert doc.verification_summary.all_steps_verified is True
        assert doc.result is not None and "erf" in (doc.result.latex or "")
        assert "+ C" in (doc.result.latex or "")
        assert len(doc.plots) == 1
        assert telemetry.exists()
        entry = json.loads(telemetry.read_text(encoding="utf-8").strip())
        assert entry["fallback_verified"] is True

    def test_non_elementary_definite_uses_mpmath_quad(self, tmp_path: Path) -> None:
        telemetry = tmp_path / "missing_rules.jsonl"
        engine = StepEngine(telemetry_path=telemetry)
        doc = engine.solve(r"\int_{0}^{1} e^{-x^2} \, dx", detail_level="detailed")
        assert doc.status == "solved_with_fallback"
        assert doc.verification_summary.all_steps_verified is True
        assert "numeric_mpmath_quad" in doc.verification_summary.methods_used
        assert len(doc.plots) == 1
        assert doc.plots[0].type == "cartesian_2d_area"
        assert telemetry.exists()


class TestIntegralVerifier:
    def test_verify_indefinite_rejects_wrong_antiderivative(self) -> None:
        f_node = parse_latex("x^2")
        bad_anti = parse_latex("x^3 / 2 + C")
        ver = verify_indefinite_integral(
            f_node, bad_anti, "x", AssumptionContext.from_list([]), ConventionProfile()
        )
        assert ver.status == "failed"

    def test_verify_definite_rejects_wrong_value(self) -> None:
        f_node = parse_latex("x^2")
        lo = parse_latex("0")
        hi = parse_latex("1")
        bad = parse_latex("2")
        ver = verify_definite_integral(
            f_node, bad, "x", lo, hi, AssumptionContext.from_list([]), ConventionProfile()
        )
        assert ver.status == "failed"


class TestPlotSpecBuilder:
    def test_asymptotes_break_line_and_cap_points(self) -> None:
        node = parse_latex(r"\int_{-2}^{2} \frac{1}{x} \, dx")
        assert isinstance(node, IntegralNode)
        plots = build_plots_for_solution(
            node,
            None,
            "calculus_1d",
            "definite_integral",
            AssumptionContext.from_list([]),
            ConventionProfile(),
        )
        assert len(plots) == 1
        plot = plots[0]
        assert plot.type == "cartesian_2d_area"
        assert any(
            a.get("kind") == "vertical_asymptote" and abs(a["x"]) < 1e-3 for a in plot.annotations
        )
        for series in plot.series:
            xs = series["x"]
            ys = series["y"]
            assert len(xs) <= MAX_PLOT_POINTS
            assert len(ys) <= MAX_PLOT_POINTS
            assert None in ys
            for y in ys:
                if y is not None:
                    assert math.isfinite(y)

    def test_skips_plot_for_parametric_integral(self) -> None:
        node = parse_latex(r"\int_{0}^{\infty} e^{-a x} \, dx")
        assert isinstance(node, IntegralNode)
        plots = build_plots_for_solution(
            node,
            None,
            "calculus_1d",
            "definite_integral",
            AssumptionContext.from_list([AssumptionItem(symbol="a", predicate="gt", value="0")]),
            ConventionProfile(),
        )
        assert plots == []


@settings(max_examples=12, deadline=None)
@given(
    coeff=st.integers(min_value=1, max_value=5),
    exp=st.integers(min_value=1, max_value=4),
)
def test_property_power_integrals_differentiate_back(coeff: int, exp: int) -> None:
    expr = rf"\int {coeff}x^{exp} \, dx"
    doc = solve_expression(expr, detail_level="standard")
    assert doc.status == "solved"
    assert doc.verification_summary.all_steps_verified is True
    assert doc.result is not None and "+ C" in (doc.result.latex or "")
    parsed_in = parse_latex(expr)
    parsed_out = parse_latex(doc.result.latex or "")
    assert isinstance(parsed_in, IntegralNode)
    ver = verify_indefinite_integral(
        parsed_in.integrand,
        parsed_out,
        "x",
        AssumptionContext.from_list([]),
        ConventionProfile(),
    )
    assert ver.status == "passed"
