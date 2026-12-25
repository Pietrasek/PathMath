"""Static AST guard forbidding unsafe calls (eval, exec, sympify, pickle)."""

from __future__ import annotations

import ast
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
SCAN_DIRS = ("apps", "packages")
SKIP_PARTS = {".venv", "__pycache__", "node_modules", ".next", "dist", "build"}
FORBIDDEN_CALLS = {"eval", "exec", "sympify"}


def _check_file(path: Path) -> list[str]:
    source = path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    violations: list[str] = []
    rel = path.relative_to(REPO_ROOT)

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "pickle" or alias.name.startswith("pickle."):
                    violations.append(f"{rel}:{node.lineno}: forbidden import '{alias.name}'")
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ""
            if module == "pickle" or module.startswith("pickle."):
                violations.append(f"{rel}:{node.lineno}: forbidden import from '{module}'")
            for alias in node.names:
                if alias.name in FORBIDDEN_CALLS:
                    violations.append(
                        f"{rel}:{node.lineno}: forbidden import '{alias.name}' from '{module}'"
                    )
        elif isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id in FORBIDDEN_CALLS:
                violations.append(f"{rel}:{node.lineno}: forbidden call '{node.func.id}()'")
            elif isinstance(node.func, ast.Attribute):
                if node.func.attr in FORBIDDEN_CALLS:
                    violations.append(f"{rel}:{node.lineno}: forbidden call '.{node.func.attr}()'")
                if isinstance(node.func.value, ast.Name) and node.func.value.id == "pickle":
                    violations.append(
                        f"{rel}:{node.lineno}: forbidden call 'pickle.{node.func.attr}()'"
                    )
    return violations


def main() -> int:
    scanned = 0
    violations: list[str] = []

    for dirname in SCAN_DIRS:
        base = REPO_ROOT / dirname
        if not base.exists():
            continue
        for py_file in sorted(base.rglob("*.py")):
            if any(part in SKIP_PARTS for part in py_file.parts):
                continue
            scanned += 1
            violations.extend(_check_file(py_file))

    if violations:
        for msg in violations:
            print(f"ERROR: {msg}", file=sys.stderr)
        print(
            f"Scanned {scanned} Python files; found {len(violations)} violation(s).",
            file=sys.stderr,
        )
        return 1

    print(f"OK: scanned {scanned} Python files; 0 forbidden calls found.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
