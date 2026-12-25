"""Safe 2D PlotSpec builder for special functions (Gamma, Beta, Bessel, erf/erfc, zeta).

Handles vertical asymptotes cleanly by inserting explicit None breaks across poles,
clipping extreme values at y_clip = 12.0, and emitting vertical_asymptote annotations.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from typing import Any

import mpmath as mp
import sympy as sp

from math_engine.ast.nodes import (
    BinaryOpNode,
    DerivativeNode,
    EquationNode,
    ExprNode,
    FuncCallNode,
    IntegralNode,
    LimitNode,
    SymbolNode,
)
from math_engine.context.assumptions import AssumptionContext
from math_engine.rules.special.bessel import is_bessel_ode_ast
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import ConventionProfile, PlotSpec

_MAX_PLOT_POINTS = 1000
_DEFAULT_SAMPLES = 360
_SPECIAL_Y_CLIP = 12.0


def _to_real_float(val: Any) -> float | None:
    try:
        if val is None or isinstance(val, bool):
            return None
        if isinstance(val, mp.mpc):
            if abs(float(val.imag)) > 1e-8:
                return None
            fval = float(val.real)
        elif isinstance(val, complex):
            if abs(val.imag) > 1e-8:
                return None
            fval = float(val.real)
        else:
            fval = float(val)
        if not math.isfinite(fval):
            return None
        return fval
    except Exception:
        return None


def _sample_special_curve(
    evaluator: Callable[[float], float | None],
    x_min: float,
    x_max: float,
    *,
    poles: list[float] | None = None,
    n_points: int = _DEFAULT_SAMPLES,
    y_clip: float = _SPECIAL_Y_CLIP,
) -> tuple[list[float | None], list[float | None]]:
    """Sample a real scalar function on [x_min, x_max] with clean pole breaks."""
    pole_list = sorted(p for p in (poles or []) if x_min <= p <= x_max)
    count = max(10, min(n_points, _MAX_PLOT_POINTS))
    dx = (x_max - x_min) / (count - 1)
    pole_margin = max(dx * 0.6, 0.015)

    xs: list[float | None] = []
    ys: list[float | None] = []
    prev_x: float | None = None
    prev_y: float | None = None

    mp.mp.dps = 25
    for i in range(count):
        x_val = x_min + i * dx
        near_pole = any(abs(x_val - p) < pole_margin for p in pole_list)
        crossed_pole = prev_x is not None and any(prev_x < p < x_val for p in pole_list)

        if near_pole:
            if ys and ys[-1] is not None:
                xs.append(None)
                ys.append(None)
            prev_x = x_val
            prev_y = None
            continue

        if crossed_pole and ys and ys[-1] is not None:
            xs.append(None)
            ys.append(None)
            prev_y = None

        y_raw = evaluator(x_val)
        if y_raw is not None and abs(y_raw) > y_clip:
            y_val: float | None = None
        else:
            y_val = y_raw

        # Break across sudden sign flips near unmodeled spikes.
        if (
            y_val is not None
            and prev_y is not None
            and abs(y_val - prev_y) > y_clip * 1.1
            and ys
            and ys[-1] is not None
        ):
            xs.append(None)
            ys.append(None)

        if y_val is None:
            if ys and ys[-1] is not None:
                xs.append(None)
                ys.append(None)
        else:
            xs.append(round(x_val, 6))
            ys.append(round(y_val, 6))

        prev_x = x_val
        prev_y = y_val

    if len(xs) > _MAX_PLOT_POINTS:
        step = len(xs) / _MAX_PLOT_POINTS
        indices = [int(i * step) for i in range(_MAX_PLOT_POINTS)]
        xs = [xs[idx] for idx in indices]
        ys = [ys[idx] for idx in indices]

    return xs, ys


def _asymptote_annotations(poles: list[float]) -> list[dict[str, Any]]:
    return [
        {
            "kind": "vertical_asymptote",
            "x": round(p, 6),
            "label_key": "plots.asymptote",
        }
        for p in poles
    ]


def _make_single_plot(
    *,
    plot_id: str,
    title_key: str,
    title_params: dict[str, Any],
    series_name_key: str,
    series_name_params: dict[str, Any],
    evaluator: Callable[[float], float | None],
    x_range: tuple[float, float],
    y_range: tuple[float, float],
    y_label: str,
    poles: list[float] | None = None,
    n_points: int = _DEFAULT_SAMPLES,
    extra_series: list[dict[str, Any]] | None = None,
) -> PlotSpec:
    pole_list = [p for p in (poles or []) if x_range[0] <= p <= x_range[1]]
    xs, ys = _sample_special_curve(
        evaluator,
        x_range[0],
        x_range[1],
        poles=pole_list,
        n_points=n_points,
        y_clip=_SPECIAL_Y_CLIP,
    )
    series: list[dict[str, Any]] = [
        {
            "name_key": series_name_key,
            "name_params": series_name_params,
            "kind": "line",
            "x": xs,
            "y": ys,
        }
    ]
    if extra_series:
        series.extend(extra_series)

    return PlotSpec(
        plot_id=plot_id,
        type="cartesian_2d",
        title_key=title_key,
        title_params=title_params,
        series=series,
        axes={
            "x_label": "x",
            "y_label": y_label,
            "x_range": [round(x_range[0], 4), round(x_range[1], 4)],
            "y_range": [round(y_range[0], 4), round(y_range[1], 4)],
        },
        annotations=_asymptote_annotations(pole_list),
    )


def _gamma_plot() -> PlotSpec:
    def _eval_gamma(x: float) -> float | None:
        return _to_real_float(mp.gamma(x))

    return _make_single_plot(
        plot_id="plot_special_gamma_01",
        title_key="plots.special.gamma.title",
        title_params={},
        series_name_key="plots.special.series.gamma",
        series_name_params={},
        evaluator=_eval_gamma,
        x_range=(-4.5, 4.5),
        y_range=(-8.0, 8.0),
        y_label="Γ(x)",
        poles=[-4.0, -3.0, -2.0, -1.0, 0.0],
        n_points=420,
    )


def _zeta_plot() -> PlotSpec:
    def _eval_zeta(x: float) -> float | None:
        return _to_real_float(mp.zeta(x))

    return _make_single_plot(
        plot_id="plot_special_zeta_01",
        title_key="plots.special.zeta.title",
        title_params={},
        series_name_key="plots.special.series.zeta",
        series_name_params={},
        evaluator=_eval_zeta,
        x_range=(-4.0, 6.0),
        y_range=(-8.0, 8.0),
        y_label="ζ(x)",
        poles=[1.0],
        n_points=360,
    )


def _erf_erfc_plot(primary: str = "erf") -> PlotSpec:
    def _eval_erf(x: float) -> float | None:
        return _to_real_float(mp.erf(x))

    def _eval_erfc(x: float) -> float | None:
        return _to_real_float(mp.erfc(x))

    if primary == "erfc":
        cx, cy = _sample_special_curve(_eval_erf, -3.5, 3.5, n_points=240)
        return _make_single_plot(
            plot_id="plot_special_erf_01",
            title_key="plots.special.erf.title",
            title_params={},
            series_name_key="plots.special.series.erfc",
            series_name_params={},
            evaluator=_eval_erfc,
            x_range=(-3.5, 3.5),
            y_range=(-1.3, 2.3),
            y_label="y",
            n_points=240,
            extra_series=[
                {
                    "name_key": "plots.special.series.erf",
                    "name_params": {},
                    "kind": "line",
                    "dash": "dash",
                    "x": cx,
                    "y": cy,
                }
            ],
        )

    cx, cy = _sample_special_curve(_eval_erfc, -3.5, 3.5, n_points=240)
    return _make_single_plot(
        plot_id="plot_special_erf_01",
        title_key="plots.special.erf.title",
        title_params={},
        series_name_key="plots.special.series.erf",
        series_name_params={},
        evaluator=_eval_erf,
        x_range=(-3.5, 3.5),
        y_range=(-1.3, 2.3),
        y_label="y",
        n_points=240,
        extra_series=[
            {
                "name_key": "plots.special.series.erfc",
                "name_params": {},
                "kind": "line",
                "dash": "dash",
                "x": cx,
                "y": cy,
            }
        ],
    )


def _beta_slice_plot(y0: float = 2.0) -> PlotSpec:
    y_safe = y0 if y0 > 0 else 2.0

    def _eval_beta(x: float) -> float | None:
        if x <= 0:
            return None
        return _to_real_float(mp.beta(x, y_safe))

    y_label_val = f"{y_safe:g}"
    return _make_single_plot(
        plot_id="plot_special_beta_01",
        title_key="plots.special.beta.title",
        title_params={"y0": y_label_val},
        series_name_key="plots.special.series.beta",
        series_name_params={"y0": y_label_val},
        evaluator=_eval_beta,
        x_range=(0.15, 6.0),
        y_range=(0.0, 6.0),
        y_label=f"B(x, {y_label_val})",
        poles=[],
        n_points=240,
    )


def _bessel_plot(kind: str, nu_val: float) -> PlotSpec:
    fn_map: dict[str, Callable[[float, float], Any]] = {
        "J": mp.besselj,
        "Y": mp.bessely,
        "I": mp.besseli,
        "K": mp.besselk,
    }
    mp_fn = fn_map.get(kind, mp.besselj)
    is_singular = kind in ("Y", "K")
    x_range = (0.05, 12.0) if kind in ("J", "Y") else (0.05, 4.5)
    if not is_singular and kind == "J":
        x_range = (-10.0, 10.0)
    poles = [0.0] if is_singular else []
    y_range = (-1.2, 1.2) if kind == "J" else (-2.5, 4.5) if kind == "Y" else (0.0, 8.0)

    def _eval_bessel(x: float) -> float | None:
        if is_singular and x <= 0:
            return None
        return _to_real_float(mp_fn(nu_val, x))

    nu_str = f"{nu_val:g}"
    return _make_single_plot(
        plot_id=f"plot_special_bessel_{kind.lower()}_01",
        title_key="plots.special.bessel.title",
        title_params={"kind": kind, "nu": nu_str},
        series_name_key="plots.special.series.bessel",
        series_name_params={"kind": kind, "nu": nu_str},
        evaluator=_eval_bessel,
        x_range=x_range,
        y_range=y_range,
        y_label=f"{kind}_{nu_str}(x)",
        poles=poles,
        n_points=320,
    )


def _extract_numeric_float(
    node: ExprNode,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
    default: float,
) -> float:
    val_sp = ast_to_sympy(node, assumptions, conventions)
    if val_sp is None or val_sp.free_symbols:
        return default
    try:
        ev = complex(val_sp.evalf())
        if abs(ev.imag) < 1e-8 and math.isfinite(ev.real):
            return float(ev.real)
    except Exception:
        pass
    return default


def build_special_plots(
    ast_node: ExprNode,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
) -> list[PlotSpec]:
    """Generate clean 2D PlotSpec graphs for special-function expressions."""
    target: ExprNode = ast_node
    if isinstance(ast_node, (LimitNode, DerivativeNode)):
        target = ast_node.expr

    if isinstance(target, FuncCallNode):
        if target.name in ("Gamma", "gamma"):
            return [_gamma_plot()]
        if target.name == "zeta":
            return [_zeta_plot()]
        if target.name in ("erf", "erfc"):
            return [_erf_erfc_plot(target.name)]
        if target.name in ("Beta", "B"):
            y0 = (
                _extract_numeric_float(target.args[1], assumptions, conventions, 2.0)
                if len(target.args) >= 2
                else 2.0
            )
            return [_beta_slice_plot(y0)]
        if target.name in ("J", "Y", "I", "K") and target.subscript:
            from math_engine.parser.builder import parse_latex

            nu_val = _extract_numeric_float(
                parse_latex(target.subscript), assumptions, conventions, 0.0
            )
            return [_bessel_plot(target.name, nu_val)]

    if isinstance(target, BinaryOpNode) and target.op in ("*", "/"):
        if isinstance(target.left, FuncCallNode) and target.left.name in ("Gamma", "gamma"):
            return [_gamma_plot()]
        if isinstance(target.left, FuncCallNode) and target.left.name in ("erf", "erfc"):
            return [_erf_erfc_plot(target.left.name)]

    if isinstance(target, DerivativeNode) or (
        isinstance(ast_node, DerivativeNode) and isinstance(ast_node.expr, BinaryOpNode)
    ):
        expr_sp = (
            ast_to_sympy(ast_node.expr, assumptions, conventions)
            if isinstance(ast_node, DerivativeNode)
            else None
        )
        if expr_sp is not None:
            bessels = list(expr_sp.atoms(sp.besselj, sp.bessely, sp.besseli, sp.besselk))
            if bessels:
                b0 = bessels[0]
                kind_map = {
                    sp.besselj: "J",
                    sp.bessely: "Y",
                    sp.besseli: "I",
                    sp.besselk: "K",
                }
                kind = kind_map.get(type(b0), "J")
                nu_f = _to_real_float(b0.args[0].evalf()) if not b0.args[0].free_symbols else 0.0
                return [_bessel_plot(kind, nu_f if nu_f is not None else 0.0)]

    if isinstance(target, EquationNode):
        ode_spec = is_bessel_ode_ast(target)
        if ode_spec is not None:
            nu_sp = ode_spec[2]
            nu_f = _to_real_float(nu_sp.evalf()) if not nu_sp.free_symbols else 0.0
            return [_bessel_plot("J", nu_f if nu_f is not None else 0.0)]

    if isinstance(target, IntegralNode):
        ig_sp = ast_to_sympy(target.integrand, assumptions, conventions)
        if ig_sp is not None:
            is_inf_upper = (
                target.upper is not None and str(target.upper) == str(SymbolNode("infty"))
            ) or (hasattr(target.upper, "name") and getattr(target.upper, "name", None) == "infty")
            if is_inf_upper and ig_sp.has(sp.exp):
                # Gaussian exp(-a x^2) vs Gamma x^p exp(-a x)
                if ig_sp.atoms(sp.Pow):
                    for p in ig_sp.atoms(sp.Pow):
                        if p.exp == 2 and any(
                            s.name == target.variable for s in p.base.free_symbols
                        ):
                            return [_erf_erfc_plot("erf")]
                return [_gamma_plot()]
            # Finite [0, 1] or [0, pi/2] beta integrals
            return [_beta_slice_plot(2.0)]

    return []
