"""Structured error and SI dimensional analysis models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class DimensionVector(BaseModel):
    """Exponents of the 7 SI base dimensions [L, M, T, I, Theta, N, J]."""

    model_config = ConfigDict(extra="forbid")

    L: int | float = 0
    M: int | float = 0
    T: int | float = 0
    I: int | float = 0  # noqa: E741 (SI electric current dimension)
    Theta: int | float = 0
    N: int | float = 0
    J: int | float = 0


class DimensionalOperand(BaseModel):
    """Single operand included in a dimensional mismatch diagnostic."""

    model_config = ConfigDict(extra="forbid")

    latex: str
    unit: str
    dimension_vector: DimensionVector


class DimensionalErrorDetail(BaseModel):
    """Structured diagnostic error payload (including dimensional errors)."""

    model_config = ConfigDict(extra="forbid")

    code: str = Field(min_length=1)
    message_key: str = Field(min_length=1)
    message_params: dict[str, Any] = Field(default_factory=dict)
    operands: list[DimensionalOperand] | None = None
