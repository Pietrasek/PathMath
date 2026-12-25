"""Unit tests for Sprint 04 series convergence, Taylor/Maclaurin, plots, and radius rules."""

from __future__ import annotations

from math_engine import solve_expression
from shared_schemas import StepNode


def _collect_rules(steps: list[StepNode]) -> set[str]:
    out: set[str] = set()
    for s in steps:
        out.add(s.rule_id)
        out.update(_collect_rules(s.substeps))
    return out


def test_divergence_and_geometric_series() -> None:
    div = solve_expression(
        r"\sum_{n=1}^{\infty} \frac{n}{n+1}", module="series", detail_level="detailed"
    )
    assert div.status == "solved"
    assert div.result is not None and div.result.latex == r"S \notin \mathbb{R}"
    assert "calculus.series.diverges_nth_term" in _collect_rules(div.steps)

    geo = solve_expression(
        r"\sum_{n=0}^{\infty} \left(\frac{1}{2}\right)^n", module="series", detail_level="detailed"
    )
    assert geo.status == "solved"
    assert geo.result is not None and geo.result.latex == "S = 2"
    assert "calculus.series.geometric_test" in _collect_rules(geo.steps)


def test_leibniz_cauchy_dalembert_comparison_integral() -> None:
    leib = solve_expression(
        r"\sum_{n=1}^{\infty} \frac{(-1)^n}{n}", module="series", detail_level="detailed"
    )
    assert leib.status == "solved" and leib.result is not None
    assert "calculus.series.nth_term_check" in _collect_rules(leib.steps)
    assert "calculus.series.leibniz_test" in _collect_rules(leib.steps)

    cauchy = solve_expression(
        r"\sum_{n=1}^{\infty} \left(\frac{n}{2n+1}\right)^n",
        module="series",
        detail_level="detailed",
    )
    assert cauchy.status == "solved"
    assert "calculus.series.cauchy_root_test" in _collect_rules(cauchy.steps)

    dal = solve_expression(
        r"\sum_{n=1}^{\infty} \frac{2^n}{n!}", module="series", detail_level="detailed"
    )
    assert dal.status == "solved"
    assert "calculus.series.dalembert_ratio_test" in _collect_rules(dal.steps)

    comp = solve_expression(
        r"\sum_{n=1}^{\infty} \frac{1}{n^2 + 1}", module="series", detail_level="detailed"
    )
    assert comp.status == "solved"
    assert "calculus.series.comparison_test" in _collect_rules(comp.steps)

    integ = solve_expression(
        r"\sum_{n=2}^{\infty} \frac{1}{n \ln(n)}", module="series", detail_level="detailed"
    )
    assert integ.status == "solved"
    assert "calculus.series.integral_test" in _collect_rules(integ.steps)


def test_taylor_and_maclaurin_generate_2d_plot() -> None:
    doc = solve_expression(
        r"\operatorname{taylor}(e^x, x, 0, 4)",
        module="series",
        operation="taylor",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    assert "calculus.series.taylor_deriv_k" in _collect_rules(doc.steps)
    assert len(doc.plots) == 1
    assert doc.plots[0].type == "cartesian_2d"
    assert len(doc.plots[0].series) >= 3


def test_radius_of_convergence_cases() -> None:
    for latex, expected in [
        (r"\sum_{n=0}^{\infty} \frac{x^n}{n!}", r"R = \infty"),
        (r"\sum_{n=0}^{\infty} x^n", "R = 1"),
        (r"\sum_{n=1}^{\infty} \frac{x^n}{2^n}", "R = 2"),
        (r"\sum_{n=1}^{\infty} \frac{(x-2)^n}{3^n}", "R = 3"),
    ]:
        doc = solve_expression(
            latex, module="series", operation="radius_of_convergence", detail_level="detailed"
        )
        assert doc.status == "solved", latex
        assert doc.result is not None and doc.result.latex == expected, (latex, doc.result)
