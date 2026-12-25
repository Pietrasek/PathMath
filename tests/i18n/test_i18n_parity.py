"""CI parity checks ensuring PL and EN locale files stay 100% synchronized."""

from __future__ import annotations

import json
import re
from pathlib import Path

EXPECTED_DOMAINS: tuple[str, ...] = (
    "ui.json",
    "errors.json",
    "conventions.json",
    "rules_algebra.json",
    "rules_calculus_1d.json",
    "rules_multivar.json",
    "rules_special.json",
    "rules_transforms.json",
    "rules_physics.json",
    "plots.json",
)

PLACEHOLDER_RE = re.compile(r"\{([a-zA-Z_][a-zA-Z0-9_]*)\}")


def _extract_placeholders(text: str) -> set[str]:
    return set(PLACEHOLDER_RE.findall(text))


def _load_locale_file(path: Path) -> dict[str, str]:
    raw = json.loads(path.read_text(encoding="utf-8"))
    assert isinstance(raw, dict), f"{path} must contain a JSON object"
    result: dict[str, str] = {}
    for key, value in raw.items():
        assert isinstance(key, str) and key.strip(), f"Invalid key in {path}: {key!r}"
        assert isinstance(value, str) and value.strip(), f"Empty translation for {key!r} in {path}"
        result[key] = value
    return result


def test_locale_domains_exist_and_match() -> None:
    repo_root = Path(__file__).resolve().parent.parent.parent
    pl_dir = repo_root / "locales" / "pl"
    en_dir = repo_root / "locales" / "en"

    pl_files = sorted(p.name for p in pl_dir.glob("*.json"))
    en_files = sorted(p.name for p in en_dir.glob("*.json"))

    assert pl_files == sorted(EXPECTED_DOMAINS)
    assert en_files == sorted(EXPECTED_DOMAINS)


def test_locale_keys_and_icu_placeholders_match() -> None:
    repo_root = Path(__file__).resolve().parent.parent.parent
    pl_dir = repo_root / "locales" / "pl"
    en_dir = repo_root / "locales" / "en"

    for domain in EXPECTED_DOMAINS:
        pl_data = _load_locale_file(pl_dir / domain)
        en_data = _load_locale_file(en_dir / domain)

        missing_in_en = sorted(set(pl_data) - set(en_data))
        missing_in_pl = sorted(set(en_data) - set(pl_data))
        assert not missing_in_en, f"{domain}: keys missing in EN: {missing_in_en}"
        assert not missing_in_pl, f"{domain}: keys missing in PL: {missing_in_pl}"

        for key in sorted(pl_data):
            pl_ph = _extract_placeholders(pl_data[key])
            en_ph = _extract_placeholders(en_data[key])
            assert pl_ph == en_ph, (
                f"{domain}:{key}: placeholder mismatch PL={sorted(pl_ph)} vs EN={sorted(en_ph)}"
            )
