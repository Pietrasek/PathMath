"""Architecture boundary tests verifying v2 readiness and Golden Dataset consolidation."""

from __future__ import annotations

import ast
import csv
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
ENGINE_ROOT = REPO_ROOT / "packages" / "math-engine" / "math_engine"
DATASETS_DIR = REPO_ROOT / "tests" / "datasets"

_FORBIDDEN_ENGINE_IMPORTS = {
    "fastapi",
    "starlette",
    "httpx",
    "requests",
    "redis",
    "arq",
    "sqlalchemy",
    "psycopg",
    "psycopg2",
    "stripe",
    "jwt",
    "authlib",
    "app",
}


def test_math_engine_has_zero_http_auth_db_imports() -> None:
    violations: list[str] = []
    for py_file in sorted(ENGINE_ROOT.rglob("*.py")):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    top = alias.name.split(".", 1)[0]
                    if top in _FORBIDDEN_ENGINE_IMPORTS:
                        violations.append(f"{py_file.relative_to(REPO_ROOT)}: import {alias.name}")
            elif isinstance(node, ast.ImportFrom) and node.module:
                top = node.module.split(".", 1)[0]
                if top in _FORBIDDEN_ENGINE_IMPORTS:
                    violations.append(f"{py_file.relative_to(REPO_ROOT)}: from {node.module}")
    assert not violations, "math-engine boundary violation(s):\n" + "\n".join(violations)


def test_v2_middleware_and_narration_ports_exist() -> None:
    from app.middleware.feature_gate import FeatureGate
    from app.middleware.identity import IdentityProvider
    from app.middleware.rate_limit import RateLimitPolicy
    from math_engine.narration import NullNarrationAdapter, OptionalNarrationPort

    assert IdentityProvider is not None
    assert RateLimitPolicy is not None
    assert FeatureGate is not None
    assert OptionalNarrationPort is not None
    assert NullNarrationAdapter is not None


def test_golden_dataset_consolidated_and_unique() -> None:
    seen_ids: dict[str, str] = {}
    modules: set[str] = set()
    total_rows = 0
    for csv_path in sorted(DATASETS_DIR.glob("*.csv")):
        if csv_path.name == "template_golden_dataset.csv":
            continue
        with csv_path.open(encoding="utf-8", newline="") as fh:
            reader = csv.DictReader(fh)
            for row in reader:
                rid = (row.get("id") or "").strip()
                mod = (row.get("module") or "").strip()
                if not rid:
                    continue
                total_rows += 1
                assert rid not in seen_ids, (
                    f"Duplicate Golden Dataset ID '{rid}' in {csv_path.name} and {seen_ids[rid]}"
                )
                seen_ids[rid] = csv_path.name
                if mod:
                    modules.add(mod)

    assert total_rows > 390, f"Expected >390 Golden Dataset rows, got {total_rows}"
    expected_modules = {
        "algebra",
        "calculus_1d",
        "ode",
        "matrices",
        "series",
        "multivar",
        "special_functions",
        "transforms",
        "physics_mechanics",
        "physics_thermo",
        "physics_rlc",
        "physics_qm_1d",
    }
    missing = expected_modules - modules
    assert not missing, f"Missing modules in Golden Dataset: {sorted(missing)}"
