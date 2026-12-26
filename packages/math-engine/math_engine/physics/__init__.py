"""Physics core: exact SI dimensions, Pint unit bridge, offset temperatures, and QuantityExpr."""

from math_engine.physics.dimensions import (
    DERIVED_SI_EXPANSIONS,
    PHYSICAL_ASSUMPTION_PRESETS,
    SYMBOL_DEFAULT_DIMENSIONS,
    DimVector7,
    format_si_unit_from_dim,
    format_unit_latex,
    get_physical_presets_for_symbols,
    preferred_si_unit,
)
from math_engine.physics.offset_temps import (
    convert_temperature_exact,
    is_delta_temp_unit,
    is_offset_temp_unit,
    validate_offset_temp_op,
)
from math_engine.physics.pint_bridge import (
    UnitInfo,
    conversion_factor_exact,
    normalize_unit_text,
    parse_unit_info,
    pint_convert_float,
)
from math_engine.physics.quantity import QuantityExpr, evaluate_quantity_ast

__all__ = [
    "DERIVED_SI_EXPANSIONS",
    "PHYSICAL_ASSUMPTION_PRESETS",
    "SYMBOL_DEFAULT_DIMENSIONS",
    "DimVector7",
    "QuantityExpr",
    "UnitInfo",
    "conversion_factor_exact",
    "convert_temperature_exact",
    "evaluate_quantity_ast",
    "format_si_unit_from_dim",
    "format_unit_latex",
    "get_physical_presets_for_symbols",
    "is_delta_temp_unit",
    "is_offset_temp_unit",
    "normalize_unit_text",
    "parse_unit_info",
    "pint_convert_float",
    "preferred_si_unit",
    "validate_offset_temp_op",
]
