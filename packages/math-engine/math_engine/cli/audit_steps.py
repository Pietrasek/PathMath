"""Generate didactic step-by-step audit reports (Markdown + JSON) from Golden Dataset CSVs."""

from __future__ import annotations

import argparse
import csv
import json
import re
from pathlib import Path
from typing import Any

from math_engine import solve_expression
from shared_schemas import (
    AssumptionItem,
    ConventionProfile,
    DetailLevel,
    SolutionDocument,
    StepNode,
)

_ASSUMPTION_CONSTRAINT_MAP: dict[str, tuple[str, str]] = {
    ">0": ("gt", "0"),
    ">=0": ("ge", "0"),
    "<0": ("lt", "0"),
    "<=0": ("le", "0"),
    "!=0": ("ne", "0"),
    "≠0": ("ne", "0"),
    "in R": ("in", "R"),
    "in Z": ("in", "Z"),
    "in N": ("in", "N"),
    "in C": ("in", "C"),
    "positive": ("gt", "0"),
    "nonnegative": ("ge", "0"),
    "negative": ("lt", "0"),
    "nonzero": ("ne", "0"),
    "real": ("in", "R"),
    "integer": ("in", "Z"),
    "complex": ("in", "C"),
}


def parse_assumption_spec(raw: str) -> list[AssumptionItem]:
    """Parse semicolon-delimited assumption strings like 'x>0; a:real'."""
    items: list[AssumptionItem] = []
    for token in raw.split(";"):
        t = token.strip()
        if not t:
            continue
        match = re.fullmatch(
            r"([A-Za-z][A-Za-z0-9_]*)\s*(>=0|<=0|>0|<0|!=0|≠0|in\s+[RZNC]|:[a-z]+)",
            t,
        )
        if not match:
            continue
        var = match.group(1)
        cond_raw = match.group(2).lstrip(":").strip()
        cond_norm = re.sub(r"\s+", " ", cond_raw)
        mapped = _ASSUMPTION_CONSTRAINT_MAP.get(cond_norm)
        if mapped is not None:
            predicate, value = mapped
            items.append(AssumptionItem(symbol=var, predicate=predicate, value=value))  # type: ignore[arg-type]
    return items


def parse_convention_spec(raw: str) -> ConventionProfile:
    """Parse convention strings like 'default', 'log_base=log10', or 'fourier=math_unitary'."""
    stripped = raw.strip()
    if not stripped or stripped == "default":
        return ConventionProfile()
    kwargs: dict[str, str] = {}
    for token in stripped.split(";"):
        part = token.strip()
        if not part or part == "default":
            continue
        if "=" in part:
            key, val = part.split("=", 1)
            k = key.strip()
            v = val.strip()
            if k in ("fourier", "spherical", "imaginary_unit", "log_base", "z_transform"):
                kwargs[k] = "engineering_freq" if (k == "fourier" and v == "engineering_hz") else v
        elif part in ("ln", "log10"):
            kwargs["log_base"] = part
        elif part in ("physics_angular", "engineering_freq", "math_unitary"):
            kwargs["fourier"] = part
        elif part == "engineering_hz":
            kwargs["fourier"] = "engineering_freq"
        elif part in ("unilateral", "bilateral"):
            kwargs["z_transform"] = part
        elif part in ("iso_physics", "math_us"):
            kwargs["spherical"] = part
    return ConventionProfile(**kwargs)  # type: ignore[arg-type]


def load_locale_map(locales_root: Path, locale: str) -> dict[str, str]:
    """Load and merge all JSON translation files for a locale."""
    result: dict[str, str] = {}
    locale_dir = locales_root / locale
    if not locale_dir.is_dir():
        return result
    for path in sorted(locale_dir.glob("*.json")):
        payload = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(payload, dict):
            for k, v in payload.items():
                if isinstance(k, str) and isinstance(v, str):
                    result[k] = v
    return result


def _render_template(template: str, params: dict[str, Any]) -> str:
    rendered = template
    for key, value in params.items():
        rendered = rendered.replace("{" + str(key) + "}", str(value))
    return rendered


def _escape_md(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def _iter_steps(steps: list[StepNode], prefix: str = "") -> list[tuple[str, StepNode]]:
    flat: list[tuple[str, StepNode]] = []
    for step in steps:
        label = f"{prefix}{step.index}" if not prefix else f"{prefix}.{step.index}"
        flat.append((label, step))
        if step.substeps:
            flat.extend(_iter_steps(step.substeps, label))
    return flat


def _iter_csv_files(dataset_path: Path) -> list[Path]:
    if dataset_path.is_file():
        return [dataset_path]
    if dataset_path.is_dir():
        return sorted(
            p for p in dataset_path.glob("*.csv") if p.name != "template_golden_dataset.csv"
        )
    raise FileNotFoundError(f"Dataset path not found: {dataset_path}")


def generate_audit_report(
    dataset_path: Path,
    out_md_path: Path,
    locales_root: Path,
    detail_level: DetailLevel = "detailed",
) -> tuple[Path, Path]:
    """Run solver on CSV dataset rows and write Markdown audit table + sibling JSON dump."""
    pl_map = load_locale_map(locales_root, "pl")
    en_map = load_locale_map(locales_root, "en")

    csv_files = _iter_csv_files(dataset_path)
    records: list[dict[str, Any]] = []
    status_counts: dict[str, int] = {}
    missing_pl_keys: set[str] = set()
    missing_en_keys: set[str] = set()

    lines: list[str] = [
        "# Didactic Step-by-Step Audit Report",
        "",
        f"- Dataset: `{dataset_path}`",
        f"- Detail level: `{detail_level}`",
        "",
    ]

    for csv_file in csv_files:
        with csv_file.open(encoding="utf-8", newline="") as handle:
            reader = csv.DictReader(handle)
            for raw_row in reader:
                row_id = (raw_row.get("id") or "").strip()
                latex_input = (raw_row.get("latex_input") or "").strip()
                if not row_id or not latex_input:
                    continue
                module = (raw_row.get("module") or "auto").strip() or "auto"
                operation = (raw_row.get("operation") or "").strip() or None
                assumptions = parse_assumption_spec(raw_row.get("assumptions") or "")
                conventions = parse_convention_spec(raw_row.get("convention") or "default")
                row_detail_raw = (raw_row.get("detail_level") or "").strip()
                effective_detail: DetailLevel = (
                    row_detail_raw if row_detail_raw in ("standard", "detailed") else detail_level  # type: ignore[assignment]
                )

                doc: SolutionDocument = solve_expression(
                    latex_input,
                    module=module,
                    operation=operation,
                    assumptions=assumptions,
                    conventions=conventions,
                    detail_level=effective_detail,
                )
                status_counts[doc.status] = status_counts.get(doc.status, 0) + 1
                records.append(
                    {
                        "dataset": csv_file.name,
                        "id": row_id,
                        "expected_latex": (raw_row.get("expected_latex") or "").strip(),
                        "solution": doc.model_dump(mode="json"),
                    }
                )

                lines.append(f"## `{row_id}` ({csv_file.name}) — `{doc.status}`")
                lines.append("")
                lines.append(f"- Input: `${latex_input}$`")
                res_str = doc.result.latex if doc.result and doc.result.latex else "NONE"
                lines.append(f"- Result: `${res_str}$`")
                lines.append(
                    f"- Verified: `{doc.verification_summary.all_steps_verified}` "
                    f"| Methods: `{', '.join(doc.verification_summary.methods_used)}`"
                )
                if doc.result and doc.result.domain_conditions:
                    conds = ", ".join(f"`{c}`" for c in doc.result.domain_conditions)
                    lines.append(f"- Domain conditions: {conds}")
                lines.append("")
                lines.append(
                    "| Step | Rule ID | Before | After | Opis PL | Description EN | Verification |"
                )
                lines.append("| --- | --- | --- | --- | --- | --- | --- |")

                for label, step in _iter_steps(doc.steps):
                    pl_tpl = pl_map.get(step.explanation_key)
                    en_tpl = en_map.get(step.explanation_key)
                    if pl_tpl is None:
                        missing_pl_keys.add(step.explanation_key)
                        pl_text = f"MISSING:{step.explanation_key}"
                    else:
                        pl_text = _render_template(pl_tpl, step.explanation_params)
                    if en_tpl is None:
                        missing_en_keys.add(step.explanation_key)
                        en_text = f"MISSING:{step.explanation_key}"
                    else:
                        en_text = _render_template(en_tpl, step.explanation_params)

                    ver = f"{step.verification.method}:{step.verification.status}"
                    lines.append(
                        f"| {label} | `{step.rule_id}` | `${_escape_md(step.before_latex)}$` | "
                        f"`${_escape_md(step.after_latex)}$` | {_escape_md(pl_text)} | "
                        f"{_escape_md(en_text)} | `{ver}` |"
                    )
                lines.append("")

    summary_lines = [
        "## Summary",
        "",
        f"- Total cases: `{len(records)}`",
        f"- Status breakdown: `{json.dumps(status_counts, sort_keys=True)}`",
        f"- Missing PL keys: `{len(missing_pl_keys)}`",
        f"- Missing EN keys: `{len(missing_en_keys)}`",
        "",
    ]
    full_lines = lines[:4] + [""] + summary_lines + lines[4:]

    out_md_path.parent.mkdir(parents=True, exist_ok=True)
    out_md_path.write_text("\n".join(full_lines), encoding="utf-8")

    out_json_path = out_md_path.with_suffix(".json")
    out_json_path.write_text(
        json.dumps(records, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return out_md_path, out_json_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Audit deterministic step-by-step solutions.")
    parser.add_argument(
        "--dataset",
        type=Path,
        required=True,
        help="Path to a Golden Dataset CSV file or directory of CSV files.",
    )
    parser.add_argument(
        "--out",
        type=Path,
        required=True,
        help="Path to the output Markdown report (a sibling .json file is also generated).",
    )
    parser.add_argument(
        "--locales",
        type=Path,
        default=Path("locales"),
        help="Path to locales root directory containing pl/ and en/.",
    )
    parser.add_argument(
        "--detail-level",
        choices=("standard", "detailed"),
        default="detailed",
        help="Default detail level when not specified per CSV row.",
    )
    args = parser.parse_args()
    md_path, json_path = generate_audit_report(
        dataset_path=args.dataset,
        out_md_path=args.out,
        locales_root=args.locales,
        detail_level=args.detail_level,
    )
    print(f"Wrote audit Markdown: {md_path}")
    print(f"Wrote audit JSON: {json_path}")


if __name__ == "__main__":
    main()
