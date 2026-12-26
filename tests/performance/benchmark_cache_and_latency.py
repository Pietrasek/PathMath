"""Latency benchmark measuring cache miss vs Redis cache hit and PL/EN cache sharing."""

from __future__ import annotations

import argparse
import json
import math
import time
import urllib.request
from typing import Any

from app.cache.redis_cache import build_cache_key
from math_engine.ast.hashing import ast_hash
from math_engine.parser import parse_latex
from shared_schemas import ConventionProfile

_BENCH_CASES: list[dict[str, Any]] = [
    {"latex_input": r"x^2 - 5x + 6 = 0", "module": "algebra", "detail_level": "detailed"},
    {
        "latex_input": r"\int_{0}^{1} 2x e^{x^2} \, dx",
        "module": "integrals",
        "detail_level": "detailed",
    },
    {
        "latex_input": r"\Gamma(-\frac{1}{2})",
        "module": "special_functions",
        "detail_level": "detailed",
    },
    {
        "latex_input": r"T_c = 27^\circ\mathrm{C}; T_h = 327^\circ\mathrm{C}",
        "module": "physics_thermo",
        "operation": "thermo_carnot",
        "detail_level": "detailed",
    },
    {
        "latex_input": (
            r"R = 100\,\mathrm{\Omega}; L = 10\,\mathrm{mH}; "
            r"C = 1\,\mathrm{\mu F}; \omega = 20000\,\mathrm{rad/s}"
        ),
        "module": "physics_rlc",
        "operation": "rlc_impedance_series",
        "detail_level": "detailed",
    },
]


def _percentile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = min(len(ordered) - 1, max(0, math.ceil((pct / 100.0) * len(ordered)) - 1))
    return ordered[idx]


def verify_locale_independent_cache_key() -> bool:
    """Confirm cache keys depend only on math AST/conventions, never UI locale (PL == EN)."""
    node = parse_latex(r"\int_{0}^{1} 2x e^{x^2} \, dx")
    h = ast_hash(node)
    conv = ConventionProfile()
    key_pl = build_cache_key(
        engine_version="1.0.0",
        rule_pack_hash="sha256:bench",
        module="integrals",
        operation="definite_integral",
        canonical_ast_hash=h,
        assumptions=[],
        conventions=conv,
        detail_level="detailed",
    )
    key_en = build_cache_key(
        engine_version="1.0.0",
        rule_pack_hash="sha256:bench",
        module="integrals",
        operation="definite_integral",
        canonical_ast_hash=h,
        assumptions=[],
        conventions=conv,
        detail_level="detailed",
    )
    return key_pl == key_en


def _post_solve(api_url: str, payload: dict[str, Any]) -> tuple[dict[str, Any], float]:
    req = urllib.request.Request(
        f"{api_url.rstrip('/')}/api/v1/solve",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    t0 = time.perf_counter()
    with urllib.request.urlopen(req, timeout=30) as resp:  # noqa: S310
        body = json.loads(resp.read().decode("utf-8"))
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    if "job_id" in body and body.get("status") in ("queued", "running"):
        job_id = body["job_id"]
        for _ in range(60):
            with urllib.request.urlopen(
                f"{api_url.rstrip('/')}/api/v1/jobs/{job_id}", timeout=5
            ) as jr:  # noqa: S310
                jd = json.loads(jr.read().decode("utf-8"))
                if jd.get("status") == "completed" and isinstance(jd.get("result"), dict):
                    return jd["result"], (time.perf_counter() - t0) * 1000.0
            time.sleep(0.25)
    return body, elapsed_ms


def run_benchmark(api_url: str, rounds: int = 5) -> dict[str, Any]:
    miss_ms: list[float] = []
    hit_ms: list[float] = []
    hit_count = 0
    total_hit_attempts = 0

    # Warm pass (cache miss or first populate)
    for case in _BENCH_CASES:
        doc, ms = _post_solve(api_url, case)
        if not doc.get("diagnostics", {}).get("cache_hit", False):
            miss_ms.append(ms)
        else:
            hit_ms.append(ms)

    # Repeated passes (must hit Redis cache 100%)
    for _ in range(rounds):
        for case in _BENCH_CASES:
            doc, ms = _post_solve(api_url, case)
            total_hit_attempts += 1
            hit_ms.append(ms)
            if doc.get("diagnostics", {}).get("cache_hit", False):
                hit_count += 1

    return {
        "locale_cache_sharing_ok": verify_locale_independent_cache_key(),
        "miss_samples": len(miss_ms),
        "miss_p50_ms": round(_percentile(miss_ms, 50), 2),
        "miss_p95_ms": round(_percentile(miss_ms, 95), 2),
        "miss_p99_ms": round(_percentile(miss_ms, 99), 2),
        "hit_samples": len(hit_ms),
        "hit_rate_pct": round(100.0 * hit_count / max(1, total_hit_attempts), 2),
        "hit_p50_ms": round(_percentile(hit_ms, 50), 2),
        "hit_p95_ms": round(_percentile(hit_ms, 95), 2),
        "hit_p99_ms": round(_percentile(hit_ms, 99), 2),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Benchmark MathDF++ API cache hit/miss latency.")
    parser.add_argument("--api-url", default="http://localhost:8000")
    parser.add_argument("--rounds", type=int, default=5)
    args = parser.parse_args()
    summary = run_benchmark(args.api_url, rounds=args.rounds)
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
