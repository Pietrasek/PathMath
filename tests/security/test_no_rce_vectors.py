"""Security tests confirming RCE payloads are blocked and zero forbidden calls exist."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

from math_engine import solve_expression

REPO_ROOT = Path(__file__).resolve().parents[2]

_RCE_PAYLOADS = [
    r"\write18{id}",
    r"\input{/etc/passwd}",
    r"\openout\file=/tmp/pwn",
    r"\eval{1+1}",
    r"\def\a{\a}\a",
    r"\catcode`@=11",
    r"__import__('os').system('id')",
    r"exec('import os')",
    r"eval('1+1')",
    r"\usepackage{shellesc}",
]


@pytest.mark.parametrize("payload", _RCE_PAYLOADS)
def test_rce_payload_rejected_as_parse_error(payload: str) -> None:
    doc = solve_expression(payload, detail_level="standard")
    assert doc.status == "parse_error", f"Payload {payload!r} returned {doc.status}"
    assert doc.diagnostics.error is not None


def test_static_forbidden_calls_guard_passes() -> None:
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "infra" / "check_forbidden_calls.py")],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"{proc.stdout}\n{proc.stderr}"
    assert "0 forbidden calls" in proc.stdout
