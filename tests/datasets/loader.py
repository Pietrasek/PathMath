"""Strict loader and validator for Golden Dataset CSV files (Decision 8A)."""

from __future__ import annotations

import csv
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator

from shared_schemas import DetailLevel

REQUIRED_COLUMNS: tuple[str, ...] = (
    "id",
    "module",
    "latex_input",
    "assumptions",
    "expected_latex",
    "required_rules",
    "convention",
)

OPTIONAL_COLUMNS: tuple[str, ...] = (
    "operation",
    "detail_level",
    "expected_unit",
    "expected_error_code",
    "tags",
)

ALL_ALLOWED_COLUMNS: frozenset[str] = frozenset(REQUIRED_COLUMNS + OPTIONAL_COLUMNS)


class DatasetValidationError(ValueError):
    """Raised when a Golden Dataset CSV violates schema or row invariants."""


def _split_semicolon(raw: str) -> list[str]:
    stripped = raw.strip()
    if not stripped:
        return []
    return [item.strip() for item in stripped.split(";") if item.strip()]


class GoldenDatasetRow(BaseModel):
    """Validated representation of a single Google Sheets Golden Dataset row."""

    model_config = ConfigDict(extra="forbid")

    id: str = Field(min_length=1)
    module: str = Field(min_length=1)
    latex_input: str = Field(min_length=1, max_length=4000)
    assumptions: list[str] = Field(default_factory=list)
    expected_latex: str = ""
    required_rules: list[str] = Field(default_factory=list)
    convention: str = Field(min_length=1)
    operation: str | None = None
    detail_level: DetailLevel = "standard"
    expected_unit: str | None = None
    expected_error_code: str | None = None
    tags: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _ensure_expectation(self) -> GoldenDatasetRow:
        if not self.expected_latex and not self.expected_error_code:
            raise ValueError(
                f"Row '{self.id}' must specify either expected_latex or expected_error_code."
            )
        return self


def load_golden_dataset(csv_path: Path) -> list[GoldenDatasetRow]:
    """Read, strictly validate, and parse a Golden Dataset CSV file (12-column schema 8A)."""
    if not csv_path.is_file():
        raise DatasetValidationError(f"Dataset file not found: {csv_path}")

    with csv_path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle, restkey="__extra__", restval=None)
        if reader.fieldnames is None:
            raise DatasetValidationError(f"Dataset '{csv_path}' is empty or missing a header row.")

        headers = list(reader.fieldnames)
        missing = [col for col in REQUIRED_COLUMNS if col not in headers]
        if missing:
            raise DatasetValidationError(
                f"Dataset '{csv_path}' is missing required column(s): {', '.join(missing)}"
            )

        unknown = [col for col in headers if col not in ALL_ALLOWED_COLUMNS]
        if unknown:
            raise DatasetValidationError(
                f"Dataset '{csv_path}' contains unknown column(s): {', '.join(unknown)}"
            )

        rows: list[GoldenDatasetRow] = []
        seen_ids: set[str] = set()

        for line_no, raw_row in enumerate(reader, start=2):
            if "__extra__" in raw_row:
                raise DatasetValidationError(
                    f"Dataset '{csv_path}' line {line_no} has extra column values."
                )
            if any(value is None for value in raw_row.values()):
                raise DatasetValidationError(
                    f"Dataset '{csv_path}' line {line_no} is missing column values (shifted row)."
                )

            cleaned = {k: (v or "").strip() for k, v in raw_row.items()}
            detail_raw = cleaned.get("detail_level", "") or "standard"
            if detail_raw not in ("standard", "detailed"):
                raise DatasetValidationError(
                    f"Dataset '{csv_path}' line {line_no}: invalid detail_level '{detail_raw}'."
                )

            row = GoldenDatasetRow(
                id=cleaned["id"],
                module=cleaned["module"],
                latex_input=cleaned["latex_input"],
                assumptions=_split_semicolon(cleaned["assumptions"]),
                expected_latex=cleaned["expected_latex"],
                required_rules=_split_semicolon(cleaned["required_rules"]),
                convention=cleaned["convention"] or "default",
                operation=cleaned.get("operation") or None,
                detail_level=detail_raw,
                expected_unit=cleaned.get("expected_unit") or None,
                expected_error_code=cleaned.get("expected_error_code") or None,
                tags=_split_semicolon(cleaned.get("tags", "")),
            )

            if row.id in seen_ids:
                raise DatasetValidationError(
                    f"Dataset '{csv_path}' line {line_no}: duplicate row id '{row.id}'."
                )
            seen_ids.add(row.id)
            rows.append(row)

    return rows
