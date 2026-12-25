"""Deterministic assumption context for rules and SymPy/mpmath verification."""

from __future__ import annotations

from dataclasses import dataclass

from shared_schemas import AssumptionItem


@dataclass(frozen=True, slots=True)
class AssumptionContext:
    """Sorted immutable collection of mathematical and physical assumptions."""

    items: tuple[AssumptionItem, ...] = ()

    @classmethod
    def from_list(
        cls, items: list[AssumptionItem] | tuple[AssumptionItem, ...]
    ) -> AssumptionContext:
        ordered = sorted(
            items,
            key=lambda a: (a.symbol, a.predicate, a.value, a.source),
        )
        return cls(items=tuple(ordered))

    def is_positive(self, symbol: str) -> bool:
        return any(
            item.symbol == symbol and item.predicate == "gt" and item.value == "0"
            for item in self.items
        )

    def is_nonnegative(self, symbol: str) -> bool:
        return self.is_positive(symbol) or any(
            item.symbol == symbol and item.predicate == "ge" and item.value == "0"
            for item in self.items
        )

    def is_real(self, symbol: str) -> bool:
        return any(
            item.symbol == symbol and item.predicate == "in" and item.value in ("R", "ℝ", "real")
            for item in self.items
        )

    def to_sympy_assumptions(self, symbol: str) -> dict[str, bool]:
        flags: dict[str, bool] = {}
        if self.is_positive(symbol):
            flags["positive"] = True
            flags["real"] = True
        elif self.is_nonnegative(symbol):
            flags["nonnegative"] = True
            flags["real"] = True
        elif self.is_real(symbol):
            flags["real"] = True
        return flags

    def as_sorted_list(self) -> list[AssumptionItem]:
        return list(self.items)
