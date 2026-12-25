"""Shared pytest fixtures for contract and Golden Dataset tests."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pytest
from tests.datasets.loader import GoldenDatasetRow, load_golden_dataset


@pytest.fixture(scope="session")
def repo_root() -> Path:
    return Path(__file__).resolve().parent.parent.parent


@pytest.fixture(scope="session")
def solution_schema(repo_root: Path) -> dict[str, Any]:
    path = (
        repo_root
        / "packages"
        / "shared-schemas"
        / "json_schema"
        / "solution_document.v1.schema.json"
    )
    return dict(json.loads(path.read_text(encoding="utf-8")))


@pytest.fixture(scope="session")
def solve_request_schema(repo_root: Path) -> dict[str, Any]:
    path = (
        repo_root / "packages" / "shared-schemas" / "json_schema" / "solve_request.v1.schema.json"
    )
    return dict(json.loads(path.read_text(encoding="utf-8")))


@pytest.fixture(scope="session")
def template_dataset_path(repo_root: Path) -> Path:
    return repo_root / "tests" / "datasets" / "template_golden_dataset.csv"


@pytest.fixture(scope="session")
def template_dataset_rows(template_dataset_path: Path) -> list[GoldenDatasetRow]:
    return load_golden_dataset(template_dataset_path)
