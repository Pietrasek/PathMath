"""Unit tests for StepEngine skeleton, arithmetic rules, verification, and Decision 3A fallback."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from math_engine import StepEngine, solve_expression
from math_engine.context.assumptions import AssumptionContext
from math_engine.narration.null_adapter import NullNarrationAdapter
from math_engine.parser import parse_latex
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext
from math_engine.rules.registry import RuleRegistry
from math_engine.verifier.fallback import run_verified_fallback
from shared_schemas import ConventionProfile, VerificationResult


def test_solve_fraction_detailed_and_standard_validates_schema() -> None:
    repo_root = Path(__file__).resolve().parents[3]
    schema_path = (
        repo_root
        / "packages"
        / "shared-schemas"
        / "json_schema"
        / "solution_document.v1.schema.json"
    )
    schema: dict[str, Any] = json.loads(schema_path.read_text(encoding="utf-8"))
    validator = Draft202012Validator(schema)

    doc_detailed = solve_expression(r"\frac{2 + 4}{8}", detail_level="detailed")
    assert doc_detailed.status == "solved"
    assert doc_detailed.result is not None
    assert doc_detailed.result.latex == r"\frac{3}{4}"
    assert [s.rule_id for s in doc_detailed.steps] == [
        "algebra.const_eval",
        "algebra.simplify_fraction",
    ]
    assert len(doc_detailed.steps[1].substeps) == 1
    assert doc_detailed.steps[1].substeps[0].rule_id == "algebra.fraction.divide_by_gcd"
    assert doc_detailed.verification_summary.all_steps_verified is True

    errors = list(validator.iter_errors(doc_detailed.model_dump()))
    assert not errors

    doc_standard = solve_expression(r"\frac{2 + 4}{8}", detail_level="standard")
    assert doc_standard.status == "solved"
    assert doc_standard.steps[1].substeps == []


def test_fallback_3a_verifies_and_emits_telemetry(tmp_path: Path) -> None:
    telemetry_file = tmp_path / "missing_rules.jsonl"
    doc = solve_expression(
        r"\sin(x)^2 + \cos(x)^2",
        detail_level="standard",
        telemetry_path=telemetry_file,
    )
    assert doc.status == "solved_with_fallback"
    assert doc.diagnostics.fallback_used is True
    assert doc.diagnostics.fallback_warning_key == "errors.fallback.steps_unavailable_verified"
    assert doc.verification_summary.final_check_status == "passed"
    assert doc.result is not None
    assert doc.result.latex == "1"

    assert telemetry_file.is_file()
    lines = telemetry_file.read_text(encoding="utf-8").strip().splitlines()
    assert len(lines) == 1
    event = json.loads(lines[0])
    assert event["fallback_verified"] is True
    assert event["module"] == "algebra"


def test_fallback_3a_blocks_unverified_result() -> None:
    node = parse_latex("x + x")
    outcome = run_verified_fallback(
        node,
        AssumptionContext(),
        ConventionProfile(),
        verify_override=lambda _b, _a: VerificationResult(
            method="numeric_mpmath",
            status="failed",
            numeric_max_error=1.0,
            dimensional_ok=None,
        ),
    )
    assert outcome.status == "verification_failed"
    assert outcome.result_latex is None


def test_null_narration_adapter_is_noop() -> None:
    doc = solve_expression(r"\frac{2 + 4}{8}", detail_level="standard")
    enriched = NullNarrationAdapter().enrich(doc)
    assert enriched == doc


class _CyclicDummyRule(BaseRule):
    rule_id = "test.cyclic"
    domain = "algebra"
    rule_category = "test"
    phase = "simplify"
    priority = 999

    def matches(self, node: Any, ctx: RuleContext) -> bool:
        return True

    def apply(self, node: Any, ctx: RuleContext) -> RuleApplication:
        return RuleApplication(
            after=node,
            explanation_key="rules.algebra.simplify_fraction",
            explanation_params={},
            equation_line_latex="x = x",
        )

    def verify(self, before: Any, after: Any, ctx: RuleContext) -> VerificationResult:
        return VerificationResult(
            method="symbolic_sympy",
            status="passed",
            numeric_max_error=None,
            dimensional_ok=None,
        )


def test_step_engine_stops_on_cycle() -> None:
    engine = StepEngine(registry=RuleRegistry(rules=[_CyclicDummyRule()]), max_steps=10)
    doc = engine.solve("x + x")
    assert doc.status in ("solved_with_fallback", "unsupported")
    assert doc.diagnostics.step_count == 0
