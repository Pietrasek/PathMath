"""Tests validating CSV loader (8A), JSON Schemas, and architecture JSON examples."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from pydantic import ValidationError
from tests.datasets.loader import (
    DatasetValidationError,
    GoldenDatasetRow,
    load_golden_dataset,
)

from shared_schemas import SolutionDocument, SolveRequest


def test_template_golden_dataset_loads_correctly(
    template_dataset_rows: list[GoldenDatasetRow],
) -> None:
    assert [row.id for row in template_dataset_rows] == ["GAM-001", "PHY-001", "DIM-001"]

    gamma = template_dataset_rows[0]
    assert gamma.module == "special_functions"
    assert gamma.assumptions == ["a>0", "x in R"]
    assert "special.gamma.definition_integral" in gamma.required_rules
    assert gamma.detail_level == "detailed"
    assert gamma.expected_error_code is None

    physics = template_dataset_rows[1]
    assert physics.operation == "solve_for_with_units:v"
    assert physics.expected_unit == "m/s"

    dim_err = template_dataset_rows[2]
    assert dim_err.expected_latex == ""
    assert dim_err.expected_error_code == "DIMENSIONAL_MISMATCH_ADD"


def test_loader_rejects_missing_required_column(tmp_path: Path) -> None:
    bad_csv = tmp_path / "missing_col.csv"
    bad_csv.write_text(
        "id,module,latex_input,assumptions,expected_latex,required_rules\nX-1,algebra,x+1,,x+1,\n",
        encoding="utf-8",
    )
    with pytest.raises(DatasetValidationError, match="missing required column"):
        load_golden_dataset(bad_csv)


def test_loader_rejects_duplicate_ids(tmp_path: Path) -> None:
    dup_csv = tmp_path / "dup.csv"
    dup_csv.write_text(
        "id,module,latex_input,assumptions,expected_latex,required_rules,convention\n"
        "DUP-1,algebra,x+1,,x+1,,default\n"
        "DUP-1,algebra,x+2,,x+2,,default\n",
        encoding="utf-8",
    )
    with pytest.raises(DatasetValidationError, match="duplicate row id"):
        load_golden_dataset(dup_csv)


def test_loader_rejects_shifted_row(tmp_path: Path) -> None:
    shifted_csv = tmp_path / "shifted.csv"
    shifted_csv.write_text(
        "id,module,latex_input,assumptions,expected_latex,required_rules,convention\n"
        "SH-1,algebra,x+1\n",
        encoding="utf-8",
    )
    with pytest.raises(DatasetValidationError, match="shifted row"):
        load_golden_dataset(shifted_csv)


def test_architecture_json_examples_validate_against_schema_and_pydantic(
    repo_root: Path,
    solution_schema: dict[str, Any],
) -> None:
    arch_doc = repo_root / "docs" / "planning" / "03_STEP_ENGINE_ARCHITECTURE.md"
    text = arch_doc.read_text(encoding="utf-8")
    blocks = re.findall(r"```json\s*\n(.*?)\n```", text, flags=re.S)
    assert len(blocks) == 3

    validator = Draft202012Validator(solution_schema)
    for idx, block in enumerate(blocks, start=1):
        payload = json.loads(block)
        parsed = SolutionDocument.model_validate(payload)
        # Validate the raw payload directly against JSON Schema Draft 2020-12.
        errors = sorted(validator.iter_errors(payload), key=lambda err: list(err.path))
        assert not errors, f"Example {idx} failed JSON Schema: {[e.message for e in errors]}"
        assert parsed.schema_version == "1.0.0"


def test_solve_request_schema_validates_and_enforces_limits(
    solve_request_schema: dict[str, Any],
) -> None:
    validator = Draft202012Validator(solve_request_schema)
    valid_payload = {
        "latex_input": "\\int_{0}^{\\infty} x^3 e^{-ax}\\,dx",
        "module": "special_functions",
        "operation": "definite_integral",
        "assumptions": [{"symbol": "a", "predicate": "gt", "value": "0", "source": "user"}],
        "conventions": {
            "fourier": "physics_angular",
            "spherical": "iso_physics",
            "imaginary_unit": "i",
            "log_base": "ln",
            "unit_system": "SI",
            "z_transform": "unilateral",
        },
        "detail_level": "detailed",
        "client_locale": "pl",
    }
    parsed = SolveRequest.model_validate(valid_payload)
    assert parsed.conventions.log_base == "ln"
    assert not list(validator.iter_errors(valid_payload))

    with pytest.raises(ValidationError):
        SolveRequest.model_validate({"latex_input": "x" * 4001})
