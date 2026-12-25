"""Structured JSONL logging for missing rule telemetry (Decision 3A)."""

from __future__ import annotations

import json
import logging
from datetime import UTC, datetime
from pathlib import Path

logger = logging.getLogger(__name__)


def record_missing_rule(
    telemetry_path: Path,
    *,
    fingerprint: str,
    module: str,
    operation: str,
    canonical_latex: str,
    fallback_verified: bool,
) -> None:
    """Append a structured missing-rule telemetry record safely."""
    event = {
        "timestamp": datetime.now(UTC).isoformat(),
        "fingerprint": fingerprint,
        "module": module,
        "operation": operation,
        "canonical_latex": canonical_latex,
        "fallback_verified": fallback_verified,
    }
    try:
        telemetry_path.parent.mkdir(parents=True, exist_ok=True)
        with telemetry_path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    except OSError:
        logger.warning("Could not write missing_rule_telemetry to %s", telemetry_path)
