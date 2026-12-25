"""Sprint 08 integral transform rule pack (Fourier, Laplace, Laplace ODE, Z)."""

from __future__ import annotations

from math_engine.rules.base import BaseRule
from math_engine.rules.transforms.fourier import FourierTransformRule
from math_engine.rules.transforms.fourier_inverse import InvFourierTransformRule
from math_engine.rules.transforms.laplace import LaplaceTransformRule
from math_engine.rules.transforms.laplace_inverse import InvLaplaceTransformRule
from math_engine.rules.transforms.laplace_ode import LaplaceOdeRule
from math_engine.rules.transforms.z_inverse import InvZTransformRule
from math_engine.rules.transforms.z_transform import ZTransformRule


def build_transform_rules() -> list[BaseRule]:
    return [
        LaplaceOdeRule(),
        FourierTransformRule(),
        InvFourierTransformRule(),
        LaplaceTransformRule(),
        InvLaplaceTransformRule(),
        ZTransformRule(),
        InvZTransformRule(),
    ]


__all__ = ["build_transform_rules"]
