"""Concurrent sandbox worker stress tests verifying SIGKILL, RLIMIT_AS, and zero zombies."""

from __future__ import annotations

import os
import signal
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from app.sandbox.runner import SandboxResult, run_in_sandbox


def _stress_sleep(_payload_json: str) -> str:
    time.sleep(15.0)
    return "{}"


def _stress_oom(_payload_json: str) -> str:
    buf = bytearray(450 * 1024 * 1024)
    return str(len(buf))


def _count_zombie_children() -> int:
    """Count direct zombie child processes ('Z') of the current PID via /proc."""
    my_pid = str(os.getpid())
    zombies = 0
    proc_root = Path("/proc")
    if not proc_root.is_dir():
        return 0
    for entry in proc_root.iterdir():
        if not entry.name.isdigit():
            continue
        stat_path = entry / "stat"
        try:
            content = stat_path.read_text(encoding="utf-8")
            rparen = content.rfind(")")
            fields = content[rparen + 2 :].split()
            state = fields[0]
            ppid = fields[1]
            if ppid == my_pid and state == "Z":
                zombies += 1
        except (OSError, IndexError):
            continue
    return zombies


def test_parallel_timeout_workers_killed_without_zombies() -> None:
    def _run_one(_idx: int) -> SandboxResult:
        return run_in_sandbox(
            "tests.security.test_worker_stress._stress_sleep",
            "{}",
            timeout_sec=0.8,
            mem_limit_mb=512,
            cpu_limit_sec=5,
        )

    with ThreadPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(_run_one, range(4)))

    assert all(r.status == "timeout" for r in results), results
    assert all(r.signal_killed == signal.SIGKILL for r in results), results
    time.sleep(0.2)
    assert _count_zombie_children() == 0, "Zombie child processes detected after SIGKILL!"


def test_parallel_oom_and_healthy_recovery() -> None:
    res = run_in_sandbox(
        "tests.security.test_worker_stress._stress_oom",
        "{}",
        timeout_sec=5.0,
        mem_limit_mb=256,
        cpu_limit_sec=5,
    )
    assert res.status == "oom_or_error"
    ok = run_in_sandbox(
        "app.sandbox.runner.sandbox_solve_entrypoint",
        '{"latex_input": "x^2 - 5x + 6 = 0", "module": "algebra", "detail_level": "standard"}',
        timeout_sec=5.0,
        mem_limit_mb=512,
        cpu_limit_sec=5,
    )
    assert ok.status == "ok"
    assert ok.payload_json is not None and '"status":"solved"' in ok.payload_json
    time.sleep(0.1)
    assert _count_zombie_children() == 0


def test_cancel_check_kills_worker_cleanly() -> None:
    stop_at = time.monotonic() + 0.25
    res = run_in_sandbox(
        "tests.security.test_worker_stress._stress_sleep",
        "{}",
        timeout_sec=10.0,
        mem_limit_mb=512,
        cpu_limit_sec=5,
        cancel_check=lambda: time.monotonic() >= stop_at,
    )
    assert res.status == "cancelled"
    assert res.signal_killed == signal.SIGKILL
    time.sleep(0.1)
    assert _count_zombie_children() == 0
