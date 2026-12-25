"""Declarative PlotSpec contracts for Plotly.js (Decision 4A)."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

PlotType = Literal[
    "cartesian_2d",
    "cartesian_2d_area",
    "surface_3d",
    "contour_2d",
    "vector_field_2d",
    "vector_field_3d",
    "spectrum_amp_phase",
    "bode_rlc",
    "wavefunction_1d",
]


class PlotSpec(BaseModel):
    """Backend-generated plot specification independent of JS renderer."""

    model_config = ConfigDict(extra="forbid")

    plot_id: str = Field(min_length=1)
    type: PlotType
    title_key: str = Field(min_length=1)
    title_params: dict[str, Any] = Field(default_factory=dict)
    series: list[dict[str, Any]] = Field(default_factory=list)
    axes: dict[str, Any] = Field(default_factory=dict)
    annotations: list[dict[str, Any]] = Field(default_factory=list)
