"""Unit tests verifying Sprint 11 didactic polish fixes and exponent-tower DoS guards."""

from __future__ import annotations

import json
import re
import time
from pathlib import Path

from math_engine import solve_expression

_LOCALES_DIR = Path(__file__).resolve().parents[2] / "locales"


def test_definite_integral_y_range_frames_shaded_area() -> None:
    doc = solve_expression(
        r"\int_{0}^{1} 2x e^{x^2} \, dx",
        operation="definite_integral",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    area_plots = [p for p in doc.plots if p.type == "cartesian_2d_area"]
    assert area_plots, "Expected a cartesian_2d_area plot for definite integral"
    y_range = area_plots[0].axes.get("y_range")
    assert isinstance(y_range, list) and len(y_range) == 2
    y_min, y_max = y_range
    assert y_min <= 0.0
    assert y_max < 10.0, f"y_range upper bound {y_max} should frame [0, 1] shaded area"


def test_thermo_convert_temp_to_kelvin_uses_decimal_format() -> None:
    doc = solve_expression(
        r"T_c = 27^\circ\mathrm{C}; T_h = 327^\circ\mathrm{C}",
        module="physics_thermo",
        operation="thermo_carnot",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    temp_steps = [s for s in doc.steps if s.rule_id == "physics.thermo.convert_temp_to_kelvin"]
    assert temp_steps, "Expected physics.thermo.convert_temp_to_kelvin step"
    for step in temp_steps:
        assert r"\frac{6003}{20}" not in step.equation_line_latex
        assert "300.15" in step.equation_line_latex or "600.15" in step.equation_line_latex


def test_rlc_scientific_notation_uses_clean_latex_powers() -> None:
    doc = solve_expression(
        r"R = 100\,\mathrm{\Omega}; L = 10\,\mathrm{mH}; C = 1\,\mathrm{\mu F}; "
        r"\omega = 10000\,\mathrm{rad/s}",
        module="physics_rlc",
        operation="rlc_impedance_series",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    raw_sci_re = re.compile(r"\d+\.\d+e[+-]\d+")
    for step in doc.steps:
        assert not raw_sci_re.search(step.equation_line_latex), (
            f"Raw computer scientific notation in {step.rule_id}: {step.equation_line_latex}"
        )
    joined_latex = " ".join(s.equation_line_latex for s in doc.steps)
    assert "10^{-6}" in joined_latex


def test_multivar_outer_layer_does_not_emit_emptyset_explanation() -> None:
    doc = solve_expression(
        r"\int_{0}^{1} \int_{0}^{2} (x^2 + y) \, dy \, dx",
        module="multivar",
        operation="double_integral",
        detail_level="detailed",
    )
    assert doc.status == "solved"
    outer_steps = [
        s for s in doc.steps if s.explanation_key == "rules.multivar.integral.layer_eval_outer"
    ]
    assert outer_steps, "Expected rules.multivar.integral.layer_eval_outer on outermost integral"
    for locale in ("pl", "en"):
        catalog = json.loads((_LOCALES_DIR / locale / "rules_multivar.json").read_text("utf-8"))
        for key in (
            "rules.multivar.integral.layer_eval_outer",
            "rules.multivar.integral.antiderivative_outer",
        ):
            assert key in catalog
            assert "∅" not in catalog[key]
            assert "emptyset" not in catalog[key]


def test_power_tower_and_huge_literal_exponent_rejected_fast() -> None:
    hostile = [
        r"x^{2^{2^{2^{2^{2^{2^{2^{2^{2}}}}}}}}}",
        r"2^{999999999}",
    ]
    for raw in hostile:
        t0 = time.monotonic()
        doc = solve_expression(raw, detail_level="standard")
        elapsed = time.monotonic() - t0
        assert doc.status == "parse_error", f"Expected parse_error for {raw!r}, got {doc.status}"
        assert elapsed < 2.0, f"Rejection took too long ({elapsed:.2f}s) for {raw!r}"
