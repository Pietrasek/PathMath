"""Hard OS-level CAS sandbox using spawn + setsid + setrlimit + SIGKILL watchdog."""

from __future__ import annotations

import importlib
import json
import multiprocessing
import os
import resource
import signal
import time
from collections.abc import Callable
from dataclasses import dataclass
from multiprocessing.connection import Connection
from pathlib import Path
from typing import Literal

from math_engine import solve_expression
from math_engine.parser.security_guard import SecurityLimits
from shared_schemas import AssumptionItem, ConventionProfile, DetailLevel

SandboxStatus = Literal["ok", "timeout", "cancelled", "oom_or_error"]


@dataclass(frozen=True, slots=True)
class SandboxResult:
    status: SandboxStatus
    payload_json: str | None = None
    error: str | None = None
    exitcode: int | None = None
    signal_killed: int | None = None
    elapsed_ms: int = 0


def sandbox_solve_entrypoint(payload_json: str) -> str:
    """Default sandboxed target running deterministic math_engine.solve_expression."""
    data = json.loads(payload_json)
    assumptions = [AssumptionItem.model_validate(item) for item in data.get("assumptions", [])]
    conventions = ConventionProfile.model_validate(data.get("conventions", {}))
    detail_level: DetailLevel = data.get("detail_level", "standard")
    limits_raw = data.get("security_limits")
    limits = SecurityLimits(**limits_raw) if isinstance(limits_raw, dict) else None
    telemetry_raw = data.get("telemetry_log_path")
    telemetry_path = Path(telemetry_raw) if telemetry_raw else None

    doc = solve_expression(
        data["latex_input"],
        module=data.get("module", "auto"),
        operation=data.get("operation"),
        assumptions=assumptions,
        conventions=conventions,
        detail_level=detail_level,
        worker_pool=data.get("worker_pool", "fast"),
        telemetry_path=telemetry_path,
        security_limits=limits,
    )
    return doc.model_dump_json()


def _child_bootstrap(
    conn: Connection,
    target_module: str,
    target_func: str,
    payload_json: str,
    mem_limit_mb: int,
    cpu_limit_sec: int,
) -> None:
    """Execute inside a fresh spawned process group with strict OS resource limits."""
    try:
        os.setsid()
        if cpu_limit_sec > 0:
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_limit_sec, cpu_limit_sec))
        if mem_limit_mb > 0:
            mem_bytes = mem_limit_mb * 1024 * 1024
            resource.setrlimit(resource.RLIMIT_AS, (mem_bytes, mem_bytes))

        mod = importlib.import_module(target_module)
        fn = getattr(mod, target_func)
        result_json: str = fn(payload_json)
        conn.send({"status": "ok", "payload_json": result_json})
    except MemoryError as exc:
        conn.send({"status": "oom_or_error", "error": f"MemoryError: {exc}"})
    except BaseException as exc:
        conn.send({"status": "oom_or_error", "error": f"{type(exc).__name__}: {exc}"})
    finally:
        conn.close()


def _kill_process_group(pid: int) -> None:
    try:
        os.killpg(pid, signal.SIGKILL)
    except ProcessLookupError:
        return
    except PermissionError:
        try:
            os.kill(pid, signal.SIGKILL)
        except ProcessLookupError:
            return


def run_in_sandbox(
    target_fn_path: str,
    payload_json: str,
    *,
    timeout_sec: float = 10.0,
    mem_limit_mb: int = 512,
    cpu_limit_sec: int = 8,
    cancel_check: Callable[[], bool] | None = None,
    poll_interval_sec: float = 0.05,
) -> SandboxResult:
    """Run a JSON-in/JSON-out callable inside an isolated spawned process group."""
    target_module, target_func = target_fn_path.rsplit(".", maxsplit=1)
    ctx = multiprocessing.get_context("spawn")
    parent_conn, child_conn = ctx.Pipe(duplex=False)
    proc = ctx.Process(
        target=_child_bootstrap,
        args=(child_conn, target_module, target_func, payload_json, mem_limit_mb, cpu_limit_sec),
        daemon=True,
    )

    started = time.monotonic()
    deadline = started + timeout_sec
    proc.start()
    child_conn.close()

    try:
        while proc.is_alive():
            if cancel_check is not None and cancel_check():
                if proc.pid is not None:
                    _kill_process_group(proc.pid)
                proc.join(timeout=2.0)
                return SandboxResult(
                    status="cancelled",
                    error="Job cancelled by user request",
                    exitcode=proc.exitcode,
                    signal_killed=signal.SIGKILL,
                    elapsed_ms=int((time.monotonic() - started) * 1000),
                )

            if time.monotonic() >= deadline:
                if proc.pid is not None:
                    _kill_process_group(proc.pid)
                proc.join(timeout=2.0)
                return SandboxResult(
                    status="timeout",
                    error=f"Exceeded wall-clock timeout ({timeout_sec}s)",
                    exitcode=proc.exitcode,
                    signal_killed=signal.SIGKILL,
                    elapsed_ms=int((time.monotonic() - started) * 1000),
                )

            if parent_conn.poll(poll_interval_sec):
                break

        elapsed_ms = int((time.monotonic() - started) * 1000)
        if parent_conn.poll(0.1):
            message = parent_conn.recv()
            proc.join(timeout=2.0)
            if message.get("status") == "ok":
                return SandboxResult(
                    status="ok",
                    payload_json=message.get("payload_json"),
                    exitcode=proc.exitcode,
                    elapsed_ms=elapsed_ms,
                )
            return SandboxResult(
                status="oom_or_error",
                error=message.get("error", "Sandbox execution failed"),
                exitcode=proc.exitcode,
                elapsed_ms=elapsed_ms,
            )

        proc.join(timeout=2.0)
        killed_sig = -proc.exitcode if proc.exitcode is not None and proc.exitcode < 0 else None
        return SandboxResult(
            status="oom_or_error",
            error=f"Sandbox process terminated unexpectedly (exitcode={proc.exitcode})",
            exitcode=proc.exitcode,
            signal_killed=killed_sig,
            elapsed_ms=elapsed_ms,
        )
    finally:
        if proc.is_alive() and proc.pid is not None:
            _kill_process_group(proc.pid)
            proc.join(timeout=1.0)
        parent_conn.close()
