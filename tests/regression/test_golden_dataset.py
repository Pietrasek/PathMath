"""Golden Dataset regression suite validating all Sprint 02+ CSV rows in standard & detailed."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from tests.datasets.loader import GoldenDatasetRow, load_golden_dataset

from math_engine import solve_expression
from math_engine.cli.audit_steps import parse_assumption_spec, parse_convention_spec
from math_engine.context.assumptions import AssumptionContext
from math_engine.parser import parse_latex
from math_engine.verifier.symbolic_sympy import verify_symbolic_equivalence
from shared_schemas import DetailLevel, StepNode

REPO_ROOT = Path(__file__).resolve().parents[2]
DATASETS_DIR = REPO_ROOT / "tests" / "datasets"
SCHEMA_PATH = (
    REPO_ROOT / "packages" / "shared-schemas" / "json_schema" / "solution_document.v1.schema.json"
)
_SCHEMA: dict[str, Any] = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
_VALIDATOR = Draft202012Validator(_SCHEMA)


def _discover_rows() -> list[tuple[str, GoldenDatasetRow]]:
    discovered: list[tuple[str, GoldenDatasetRow]] = []
    for csv_path in sorted(DATASETS_DIR.glob("*.csv")):
        if csv_path.name == "template_golden_dataset.csv":
            continue
        for row in load_golden_dataset(csv_path):
            discovered.append((f"{csv_path.stem}:{row.id}", row))
    return discovered


_ALL_ROWS = _discover_rows()


def _collect_rule_ids(steps: list[StepNode]) -> set[str]:
    found: set[str] = set()
    for step in steps:
        found.add(step.rule_id)
        if step.substeps:
            found.update(_collect_rule_ids(step.substeps))
    return found


def _normalize_latex(raw: str) -> str:
    return re.sub(r"\s+", "", raw)


@pytest.mark.parametrize("detail_level", ["standard", "detailed"])
@pytest.mark.parametrize(("case_id", "row"), _ALL_ROWS, ids=[item[0] for item in _ALL_ROWS])
def test_golden_dataset_row(
    case_id: str,
    row: GoldenDatasetRow,
    detail_level: DetailLevel,
) -> None:
    assumptions = parse_assumption_spec(";".join(row.assumptions))
    conventions = parse_convention_spec(row.convention)

    doc = solve_expression(
        row.latex_input,
        module=row.module,
        operation=row.operation,
        assumptions=assumptions,
        conventions=conventions,
        detail_level=detail_level,
    )

    schema_errors = list(_VALIDATOR.iter_errors(doc.model_dump()))
    assert not schema_errors, f"{case_id} ({detail_level}) schema errors: {schema_errors}"

    if row.expected_error_code:
        assert doc.diagnostics.error is not None, (
            f"{case_id}: expected error {row.expected_error_code}"
        )
        assert doc.diagnostics.error.code == row.expected_error_code
        return

    assert doc.status == "solved", (
        f"{case_id} ({detail_level}): expected status='solved', got '{doc.status}' "
        f"(error={doc.diagnostics.error})"
    )
    assert doc.result is not None and doc.result.latex is not None, (
        f"{case_id} ({detail_level}): missing result latex"
    )
    assert doc.verification_summary.all_steps_verified is True, (
        f"{case_id} ({detail_level}): not all steps verified"
    )

    if "\\lim_" not in row.expected_latex:
        assert "\\lim_" not in doc.result.latex, (
            f"{case_id} ({detail_level}): unevaluated limit left in result '{doc.result.latex}'"
        )
    if "\\frac{d}{d" not in row.expected_latex:
        assert "\\frac{d}{d" not in doc.result.latex, (
            f"{case_id} ({detail_level}): unevaluated derivative left in result "
            f"'{doc.result.latex}'"
        )

    is_set_or_interval = any(
        tok in row.expected_latex or tok in doc.result.latex for tok in ("\\in", "\\emptyset")
    )
    if is_set_or_interval:
        assert _normalize_latex(doc.result.latex) == _normalize_latex(row.expected_latex), (
            f"{case_id} ({detail_level}): got '{doc.result.latex}', expected '{row.expected_latex}'"
        )
    else:
        actual_ast = parse_latex(doc.result.latex)
        expected_ast = parse_latex(row.expected_latex)
        ver = verify_symbolic_equivalence(
            actual_ast,
            expected_ast,
            AssumptionContext.from_list(assumptions),
            conventions,
        )
        assert ver.status == "passed", (
            f"{case_id} ({detail_level}): got '{doc.result.latex}', "
            f"expected '{row.expected_latex}' (verify={ver})"
        )

    used_rules = _collect_rule_ids(doc.steps)
    missing_rules = [r for r in row.required_rules if r not in used_rules]
    assert not missing_rules, (
        f"{case_id} ({detail_level}): missing required rules {missing_rules}; "
        f"used={sorted(used_rules)}"
    )
