"""Security tests verifying OS sandbox timeout SIGKILL, RLIMIT_AS OOM, and cancellation."""

from __future__ import annotations

import os
import signal
import time

from app.sandbox.runner import run_in_sandbox


def _test_infinite_cpu_loop(_payload_json: str) -> str:
    """Deliberately spins CPU forever to prove external SIGKILL watchdog terminates it."""
    counter = 0
    while True:
        counter += 1


def _test_memory_hog(_payload_json: str) -> str:
    """Deliberately allocates beyond RLIMIT_AS to prove worker containment."""
    blob = bytearray(400 * 1024 * 1024)
    return str(len(blob))


def _test_sleepy_job(_payload_json: str) -> str:
    time.sleep(10.0)
    return "{}"


def test_sandbox_kills_infinite_cpu_loop_with_sigkill() -> None:
    started = time.monotonic()
    result = run_in_sandbox(
        "tests.security.test_sandbox_limits._test_infinite_cpu_loop",
        "{}",
        timeout_sec=1.5,
        mem_limit_mb=512,
        cpu_limit_sec=10,
    )
    elapsed = time.monotonic() - started
    assert result.status == "timeout"
    assert result.signal_killed == signal.SIGKILL
    assert elapsed < 4.5, f"Sandbox took too long to kill runaway CPU loop: {elapsed:.2f}s"


def test_sandbox_contains_memory_limit_violation() -> None:
    result = run_in_sandbox(
        "tests.security.test_sandbox_limits._test_memory_hog",
        "{}",
        timeout_sec=5.0,
        mem_limit_mb=256,
        cpu_limit_sec=5,
    )
    assert result.status == "oom_or_error"
    assert result.error is not None
    # Parent process remains healthy and can still execute a clean computation.
    ok_result = run_in_sandbox(
        "app.sandbox.runner.sandbox_solve_entrypoint",
        '{"latex_input": "\\\\frac{2 + 4}{8}", "detail_level": "standard"}',
        timeout_sec=5.0,
        mem_limit_mb=512,
        cpu_limit_sec=5,
    )
    assert ok_result.status == "ok"
    assert ok_result.payload_json is not None
    assert '"status":"solved"' in ok_result.payload_json


def test_sandbox_cancels_running_job_with_sigkill() -> None:
    cancel_at = time.monotonic() + 0.3

    def _should_cancel() -> bool:
        return time.monotonic() >= cancel_at

    result = run_in_sandbox(
        "tests.security.test_sandbox_limits._test_sleepy_job",
        "{}",
        timeout_sec=10.0,
        mem_limit_mb=512,
        cpu_limit_sec=10,
        cancel_check=_should_cancel,
    )
    assert result.status == "cancelled"
    assert result.signal_killed == signal.SIGKILL
    assert result.elapsed_ms < 3000
    assert os.getpid() > 0
