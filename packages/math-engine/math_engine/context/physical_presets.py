"""Predefined physical assumption presets (Decision 1A & physics domain rules)."""

from __future__ import annotations

from shared_schemas import AssumptionItem

PHYSICAL_PRESETS: dict[str, list[AssumptionItem]] = {
    "mechanics": [
        AssumptionItem(symbol="m", predicate="gt", value="0", source="physical_preset"),
        AssumptionItem(symbol="t", predicate="ge", value="0", source="physical_preset"),
        AssumptionItem(symbol="g", predicate="gt", value="0", source="physical_preset"),
    ],
    "thermodynamics": [
        AssumptionItem(symbol="T", predicate="gt", value="0", source="physical_preset"),
        AssumptionItem(symbol="n", predicate="gt", value="0", source="physical_preset"),
        AssumptionItem(symbol="V", predicate="gt", value="0", source="physical_preset"),
        AssumptionItem(symbol="p", predicate="gt", value="0", source="physical_preset"),
    ],
    "rlc": [
        AssumptionItem(symbol="R", predicate="gt", value="0", source="physical_preset"),
        AssumptionItem(symbol="L", predicate="gt", value="0", source="physical_preset"),
        AssumptionItem(symbol="C", predicate="gt", value="0", source="physical_preset"),
        AssumptionItem(symbol="omega", predicate="gt", value="0", source="physical_preset"),
    ],
    "quantum_1d": [
        AssumptionItem(symbol="m", predicate="gt", value="0", source="physical_preset"),
        AssumptionItem(symbol="L", predicate="gt", value="0", source="physical_preset"),
        AssumptionItem(symbol="hbar", predicate="gt", value="0", source="physical_preset"),
        AssumptionItem(symbol="omega", predicate="gt", value="0", source="physical_preset"),
    ],
}
