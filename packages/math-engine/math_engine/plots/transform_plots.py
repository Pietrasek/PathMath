"""Safe 2D amplitude & phase spectrum PlotSpec builder for Fourier transforms (Sprint 08)."""

from __future__ import annotations

import math
from typing import Any

import mpmath as mp
import sympy as sp

from math_engine.ast.nodes import ExprNode, TransformNode
from math_engine.context.assumptions import AssumptionContext
from math_engine.rules.transforms._helpers import detect_freq_var, preprocess_transform_ast
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import ConventionProfile, PlotSpec

_MAX_SPECTRUM_POINTS = 320
_PHASE_JUMP_THRESHOLD = 2.5
_DEFAULT_PARAM_VALUES: dict[str, float] = {
    "a": 1.0,
    "b": 1.0,
    "c": 1.0,
    "t_0": 1.0,
    "w_0": 2.0,
    "omega_0": 2.0,
    "f_0": 1.0,
}


def _to_complex_pair(val: Any) -> tuple[float, float] | None:
    try:
        if val is None or isinstance(val, bool):
            return None
        c = complex(val)
        if not (math.isfinite(c.real) and math.isfinite(c.imag)):
            return None
        return (c.real, c.imag)
    except Exception:
        return None


def _sample_dirac_spectrum(
    expr_num: Any,
    freq_sym: sp.Symbol,
    x_label: str,
    x_range: tuple[float, float],
    conv_name: str,
) -> PlotSpec | None:
    """Build stem-line amplitude spectrum for pure Dirac delta combinations."""
    impulses: list[tuple[float, float]] = []
    for term in sp.Add.make_args(sp.expand(expr_num)):
        deltas = list(term.atoms(sp.DiracDelta))
        if len(deltas) != 1:
            return None
        arg = sp.simplify(deltas[0].args[0])
        if not arg.is_polynomial(freq_sym) or sp.Poly(arg, freq_sym).degree() != 1:
            return None
        sol = sp.solve(arg, freq_sym)
        if not sol:
            return None
        weight = sp.simplify(term / deltas[0])
        try:
            pos = float(complex(sol[0].evalf()).real)
            amp = abs(complex(weight.evalf()))
        except Exception:
            return None
        if math.isfinite(pos) and math.isfinite(amp):
            impulses.append((round(pos, 4), round(amp, 4)))

    if not impulses:
        return None

    ax: list[float | None] = []
    ay: list[float | None] = []
    px: list[float | None] = []
    py: list[float | None] = []
    for pos, amp in sorted(impulses):
        ax.extend([pos, pos, None])
        ay.extend([0.0, amp, None])
        px.extend([pos, pos, None])
        py.extend([0.0, 0.0, None])

    return PlotSpec(
        plot_id="plot_spectrum_01",
        type="spectrum_amp_phase",
        title_key="plots.spectrum.title",
        title_params={"axis": x_label, "convention": conv_name},
        series=[
            {
                "name_key": "plots.series.amplitude",
                "panel": "amplitude",
                "kind": "line",
                "x": ax,
                "y": ay,
            },
            {
                "name_key": "plots.series.phase",
                "panel": "phase",
                "kind": "line",
                "x": px,
                "y": py,
            },
        ],
        axes={
            "x_label": x_label,
            "amp_label": "|F|",
            "phase_label": "arg(F) [rad]",
            "x_range": [x_range[0], x_range[1]],
        },
        annotations=[],
    )


def build_transform_plots(
    ast_node: ExprNode,
    result_node: ExprNode | None,
    operation: str,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
) -> list[PlotSpec]:
    """Generate spectrum_amp_phase PlotSpec for Fourier forward and inverse transforms."""
    if not isinstance(ast_node, TransformNode):
        return []
    if operation not in ("fourier", "inv_fourier") and ast_node.kind not in (
        "fourier",
        "inv_fourier",
    ):
        return []

    conv = conventions.fourier
    if conv == "engineering_freq":
        x_label = "f [Hz]"
        x_range = (-4.0, 4.0)
    else:
        x_label = "ω [rad/s]"
        x_range = (-12.0, 12.0)

    # Forward: plot resulting spectrum. Inverse: plot input spectrum.
    spec_ast: ExprNode | None = (
        result_node if ast_node.kind == "fourier" else preprocess_transform_ast(ast_node.expr)
    )
    if spec_ast is None:
        return []
    spec_sp = ast_to_sympy(spec_ast, assumptions, conventions)
    if spec_sp is None:
        return []

    # Skip abstract property spectra containing F(w) / G(w)
    for fn in spec_sp.atoms(sp.Function):
        if getattr(fn.func, "__name__", "") in ("F", "G", "f", "g"):
            return []

    freq_sym = detect_freq_var(spec_sp, conv)
    other_syms = sorted(
        (s for s in spec_sp.free_symbols if s != freq_sym),
        key=lambda s: s.name,
    )
    p_subs: dict[sp.Symbol, sp.Float] = {}
    for sym in other_syms:
        val = _DEFAULT_PARAM_VALUES.get(sym.name, 1.0)
        p_subs[sym] = sp.Float(str(val))
    spec_num = spec_sp.subs(p_subs) if p_subs else spec_sp

    if spec_num.has(sp.DiracDelta):
        dirac_plot = _sample_dirac_spectrum(spec_num, freq_sym, x_label, x_range, conv)
        return [dirac_plot] if dirac_plot is not None else []

    try:
        fn = sp.lambdify(freq_sym, spec_num, modules=["mpmath"])
    except Exception:
        return []

    n_pts = _MAX_SPECTRUM_POINTS
    dx = (x_range[1] - x_range[0]) / (n_pts - 1)
    xs: list[float | None] = []
    amp_ys: list[float | None] = []
    phase_xs: list[float | None] = []
    phase_ys: list[float | None] = []
    prev_phase: float | None = None
    has_finite = False

    mp.mp.dps = 15
    for i in range(n_pts):
        xv = x_range[0] + i * dx
        # Avoid exact division by zero at w = 0 in sinc-like spectra
        if abs(xv) < 1e-6:
            xv = 1e-5
        pair = None
        try:
            pair = _to_complex_pair(fn(xv))
        except Exception:
            pair = None

        if pair is None:
            if amp_ys and amp_ys[-1] is not None:
                xs.append(None)
                amp_ys.append(None)
            if phase_ys and phase_ys[-1] is not None:
                phase_xs.append(None)
                phase_ys.append(None)
                prev_phase = None
            continue

        re_v, im_v = pair
        amp = math.hypot(re_v, im_v)
        if not math.isfinite(amp) or amp > 1e4:
            if amp_ys and amp_ys[-1] is not None:
                xs.append(None)
                amp_ys.append(None)
            if phase_ys and phase_ys[-1] is not None:
                phase_xs.append(None)
                phase_ys.append(None)
                prev_phase = None
            continue

        has_finite = True
        phase = math.atan2(im_v, re_v) if amp > 1e-9 else 0.0
        xs.append(round(xv, 5))
        amp_ys.append(round(amp, 5))

        if prev_phase is not None and abs(phase - prev_phase) > _PHASE_JUMP_THRESHOLD:
            phase_xs.append(None)
            phase_ys.append(None)
        phase_xs.append(round(xv, 5))
        phase_ys.append(round(phase, 5))
        prev_phase = phase

    if not has_finite:
        return []

    return [
        PlotSpec(
            plot_id="plot_spectrum_01",
            type="spectrum_amp_phase",
            title_key="plots.spectrum.title",
            title_params={"axis": x_label, "convention": conv},
            series=[
                {
                    "name_key": "plots.series.amplitude",
                    "panel": "amplitude",
                    "kind": "line",
                    "x": xs,
                    "y": amp_ys,
                },
                {
                    "name_key": "plots.series.phase",
                    "panel": "phase",
                    "kind": "line",
                    "x": phase_xs,
                    "y": phase_ys,
                },
            ],
            axes={
                "x_label": x_label,
                "amp_label": "|F|",
                "phase_label": "arg(F) [rad]",
                "x_range": [x_range[0], x_range[1]],
                "phase_range": [-3.4, 3.4],
            },
            annotations=[],
        )
    ]
