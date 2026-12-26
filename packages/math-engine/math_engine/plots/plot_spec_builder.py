"""Safe 2D PlotSpec builder for 1D integrals (Decision 4A).

Samples expressions defensively against division by zero, NaN, Inf,
vertical asymptotes, and enforces MAX_PLOT_POINTS = 1000.
"""

from __future__ import annotations

import math
from typing import Any

import sympy as sp

from math_engine.ast.nodes import (
    BinaryOpNode,
    ExprNode,
    FuncCallNode,
    IntegralNode,
    SymbolNode,
)
from math_engine.context.assumptions import AssumptionContext
from math_engine.plots.physics_plots import (
    build_bode_rlc_plot,
    build_wavefunction_1d_plot,
)
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import ConventionProfile, PlotSpec

__all__ = [
    "MAX_PLOT_POINTS",
    "build_bode_rlc_plot",
    "build_plots_for_solution",
    "build_wavefunction_1d_plot",
]

MAX_PLOT_POINTS = 1000
_DEFAULT_SAMPLE_COUNT = 320
_ASYMPTOTE_Y_CLIP = 50.0


def _strip_constant_c(node: ExprNode) -> ExprNode:
    if (
        isinstance(node, BinaryOpNode)
        and node.op == "+"
        and isinstance(node.right, SymbolNode)
        and node.right.name == "C"
    ):
        return node.left
    return node


def _to_finite_float(val: Any) -> float | None:
    try:
        if val is None or isinstance(val, bool):
            return None
        if isinstance(val, complex):
            if abs(val.imag) > 1e-9:
                return None
            fval = float(val.real)
        elif hasattr(val, "is_real") and val.is_real is False:
            return None
        else:
            ev = complex(val)
            if abs(ev.imag) > 1e-9:
                return None
            fval = float(ev.real)
        if not math.isfinite(fval):
            return None
        return fval
    except Exception:
        return None


def _safe_eval_expr(expr: sp.Expr, var: sp.Symbol, x_val: float) -> float | None:
    try:
        raw = expr.subs(var, x_val).evalf(15)
        if raw in (sp.oo, -sp.oo, sp.zoo, sp.nan):
            return None
        if raw.has(sp.I):
            cval = complex(raw)
            if abs(cval.imag) > 1e-8:
                return None
            fval = float(cval.real)
        else:
            fval = float(raw)
        if not math.isfinite(fval):
            return None
        return fval
    except Exception:
        return None


def _compile_evaluator(expr: sp.Expr, var: sp.Symbol) -> Any:
    """Compile a fast numeric evaluator via SymPy lambdify with math fallback."""
    try:
        fn = sp.lambdify(var, expr, modules=["math"])

        def _eval(x_val: float) -> float | None:
            try:
                return _to_finite_float(fn(x_val))
            except Exception:
                return None

        # Quick sanity probe
        _ = _eval(0.5)
        return _eval
    except Exception:
        return lambda x_val: _safe_eval_expr(expr, var, x_val)


def _find_vertical_asymptotes(
    expr: sp.Expr, var: sp.Symbol, x_min: float, x_max: float
) -> list[float]:
    """Detect candidate vertical asymptotes inside [x_min, x_max]."""
    asymptotes: list[float] = []
    try:
        singular_exprs: list[sp.Expr] = []
        _, den = sp.fraction(sp.together(expr))
        if den != 1 and var in den.free_symbols:
            singular_exprs.append(den)
        for log_node in expr.atoms(sp.log):
            arg = log_node.args[0]
            if isinstance(arg, sp.Abs):
                arg = arg.args[0]
            if var in arg.free_symbols:
                singular_exprs.append(arg)

        for target in singular_exprs:
            try:
                sols = sp.solve(target, var)
            except Exception:
                continue
            for sol in sols:
                if sol.is_real is False:
                    continue
                val = _to_finite_float(sol.evalf()) if hasattr(sol, "evalf") else None
                if val is None:
                    continue
                if x_min <= val <= x_max and not any(
                    abs(val - existing) < 1e-6 for existing in asymptotes
                ):
                    asymptotes.append(round(val, 6))
    except Exception:
        return []
    return sorted(asymptotes)


def _choose_domain(
    lo_sp: sp.Expr | None,
    hi_sp: sp.Expr | None,
) -> tuple[float, float, float | None, float | None, bool]:
    """Return (x_min, x_max, shade_lo, shade_hi, is_improper)."""
    if lo_sp is None or hi_sp is None:
        return (-5.0, 5.0, None, None, False)

    is_improper = bool(lo_sp in (sp.oo, -sp.oo) or hi_sp in (sp.oo, -sp.oo))
    lo_f = None if lo_sp in (sp.oo, -sp.oo) else _to_finite_float(lo_sp.evalf())
    hi_f = None if hi_sp in (sp.oo, -sp.oo) else _to_finite_float(hi_sp.evalf())

    if lo_sp == -sp.oo and hi_sp == sp.oo:
        return (-6.0, 6.0, -5.0, 5.0, True)
    if lo_sp == -sp.oo and hi_f is not None:
        return (hi_f - 8.0, hi_f + 2.0, hi_f - 6.0, hi_f, True)
    if hi_sp == sp.oo and lo_f is not None:
        return (lo_f - 1.5, lo_f + 8.0, lo_f, lo_f + 6.0, True)

    if lo_f is None or hi_f is None:
        return (-5.0, 5.0, None, None, is_improper)

    a, b = (lo_f, hi_f) if lo_f <= hi_f else (hi_f, lo_f)
    span = max(abs(b - a), 1.0)
    pad = max(0.35 * span, 0.75)
    return (a - pad, b + pad, a, b, is_improper)


def _sample_curve(
    expr: sp.Expr,
    var: sp.Symbol,
    x_min: float,
    x_max: float,
    n_points: int,
    asymptotes: list[float],
    y_clip: float = _ASYMPTOTE_Y_CLIP,
) -> tuple[list[float | None], list[float | None]]:
    """Sample expr on [x_min, x_max], inserting None breaks at singularities/jumps."""
    count = max(2, min(n_points, MAX_PLOT_POINTS))
    evaluator = _compile_evaluator(expr, var)
    dx = (x_max - x_min) / (count - 1)
    xs: list[float | None] = []
    ys: list[float | None] = []

    raw_pts: list[tuple[float, float | None]] = []
    finite_vals: list[float] = []
    for i in range(count):
        x_val = x_min + i * dx
        if any(abs(x_val - asym) < dx * 0.55 for asym in asymptotes):
            raw_pts.append((x_val, None))
            continue
        y_val = evaluator(x_val)
        if y_val is not None and abs(y_val) > y_clip:
            y_val = None
        if y_val is not None:
            finite_vals.append(abs(y_val))
        raw_pts.append((x_val, y_val))

    # Dynamic jump threshold to break lines cleanly across unmodeled poles.
    if finite_vals:
        finite_vals.sort()
        q90 = finite_vals[min(len(finite_vals) - 1, int(0.9 * len(finite_vals)))]
        jump_limit = max(12.0, 8.0 * q90)
    else:
        jump_limit = 20.0

    prev_x: float | None = None
    prev_y: float | None = None
    for x_val, y_val in raw_pts:
        crossed_asym = prev_x is not None and any(prev_x < asym < x_val for asym in asymptotes)
        big_jump = prev_y is not None and y_val is not None and abs(y_val - prev_y) > jump_limit
        if (crossed_asym or big_jump) and ys and ys[-1] is not None:
            xs.append(None)
            ys.append(None)
        xs.append(round(x_val, 6))
        ys.append(round(y_val, 6) if y_val is not None else None)
        prev_x = x_val
        prev_y = y_val

    # Enforce strict MAX_PLOT_POINTS cap even after inserted None breaks.
    if len(xs) > MAX_PLOT_POINTS:
        step = len(xs) / MAX_PLOT_POINTS
        indices = [int(i * step) for i in range(MAX_PLOT_POINTS)]
        xs = [xs[idx] for idx in indices]
        ys = [ys[idx] for idx in indices]

    return xs, ys


def _compute_y_range(ys_lists: list[list[float | None]]) -> list[float] | None:
    vals = sorted(v for ys in ys_lists for v in ys if v is not None and math.isfinite(v))
    if not vals:
        return None
    low_idx = max(0, int(0.02 * (len(vals) - 1)))
    high_idx = min(len(vals) - 1, int(0.98 * (len(vals) - 1)))
    y_lo, y_hi = vals[low_idx], vals[high_idx]
    if abs(y_hi - y_lo) < 1e-6:
        return [round(y_lo - 1.0, 4), round(y_hi + 1.0, 4)]
    pad = 0.15 * (y_hi - y_lo)
    return [round(y_lo - pad, 4), round(y_hi + pad, 4)]


def _build_taylor_plots(
    ast_node: FuncCallNode,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
) -> list[PlotSpec]:
    if ast_node.name == "maclaurin" and len(ast_node.args) == 3:
        f_node, var_node, n_node = ast_node.args
        x0_sp: Any = sp.Integer(0)
    elif ast_node.name == "taylor" and len(ast_node.args) == 4:
        f_node, var_node, x0_node, n_node = ast_node.args
        x0_sp = ast_to_sympy(x0_node, assumptions, conventions)
    else:
        return []
    if not isinstance(var_node, SymbolNode) or x0_sp is None:
        return []
    f_sp = ast_to_sympy(f_node, assumptions, conventions)
    n_sp = ast_to_sympy(n_node, assumptions, conventions)
    if f_sp is None or n_sp is None or not n_sp.is_integer:
        return []
    order = min(int(n_sp), 12)
    var = sp.Symbol(var_node.name, **assumptions.to_sympy_assumptions(var_node.name))
    f_sp = f_sp.subs({s: var for s in f_sp.free_symbols if s.name == var.name})
    if f_sp.free_symbols - {var}:
        return []
    x0_f = _to_finite_float(x0_sp.evalf())
    if x0_f is None:
        return []

    x_min, x_max = x0_f - 3.5, x0_f + 3.5
    asymptotes = _find_vertical_asymptotes(f_sp, var, x_min, x_max)
    fx, fy = _sample_curve(f_sp, var, x_min, x_max, 240, asymptotes)
    series: list[dict[str, Any]] = [
        {
            "name_key": "plots.series.function",
            "name_params": {"var": var.name},
            "kind": "line",
            "x": fx,
            "y": fy,
        }
    ]
    ys_all: list[list[float | None]] = [fy]
    orders = sorted({k for k in (1, max(1, order // 2), order) if 0 <= k <= order})
    dashes = ["dot", "dash", "dashdot"]
    for idx, k in enumerate(orders):
        try:
            tk = sp.expand(sp.series(f_sp, var, x0_sp, k + 1).removeO())
            tx, ty = _sample_curve(tk, var, x_min, x_max, 240, asymptotes)
            series.append(
                {
                    "name_key": "plots.series.taylor_partial",
                    "name_params": {"n": k},
                    "kind": "line",
                    "dash": dashes[idx % len(dashes)],
                    "x": tx,
                    "y": ty,
                }
            )
            ys_all.append(ty)
        except Exception:
            continue

    y_range = _compute_y_range([fy])
    axes: dict[str, Any] = {
        "x_label": var.name,
        "y_label": "y",
        "x_range": [round(x_min, 4), round(x_max, 4)],
    }
    if y_range is not None:
        y_span = max(y_range[1] - y_range[0], 4.0)
        axes["y_range"] = [round(y_range[0] - 0.5 * y_span, 4), round(y_range[1] + 0.5 * y_span, 4)]

    return [
        PlotSpec(
            plot_id="plot_taylor_01",
            type="cartesian_2d",
            title_key="plots.taylor.title",
            title_params={"n": order, "x0": str(x0_sp)},
            series=series,
            axes=axes,
            annotations=[{"kind": "bound_marker", "x": round(x0_f, 6), "label": "x0"}],
        )
    ]


def build_plots_for_solution(
    ast_node: ExprNode,
    result_node: ExprNode | None,
    module: str,
    operation: str,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
) -> list[PlotSpec]:
    """Generate declarative 2D/3D PlotSpec entries for integrals, Taylor, multivar, and special."""
    if module == "multivar":
        from math_engine.plots.multivar_plots import build_multivar_plots

        return build_multivar_plots(ast_node, module, operation, assumptions, conventions)
    if module == "special_functions":
        from math_engine.plots.special_plots import build_special_plots

        return build_special_plots(ast_node, assumptions, conventions)
    if module == "transforms":
        from math_engine.plots.transform_plots import build_transform_plots

        return build_transform_plots(ast_node, result_node, operation, assumptions, conventions)
    if isinstance(ast_node, FuncCallNode) and ast_node.name in ("taylor", "maclaurin"):
        return _build_taylor_plots(ast_node, assumptions, conventions)
    if not isinstance(ast_node, IntegralNode):
        return []

    var = sp.Symbol(ast_node.variable, **assumptions.to_sympy_assumptions(ast_node.variable))
    f_sp = ast_to_sympy(ast_node.integrand, assumptions, conventions)
    if f_sp is None:
        return []
    f_sp = f_sp.subs({s: var for s in f_sp.free_symbols if s.name == ast_node.variable})
    # Skip plots if extra free parameters remain (e.g. \int e^{-ax} dx)
    if f_sp.free_symbols - {var}:
        return []

    lo_sp = (
        ast_to_sympy(ast_node.lower, assumptions, conventions)
        if ast_node.lower is not None
        else None
    )
    hi_sp = (
        ast_to_sympy(ast_node.upper, assumptions, conventions)
        if ast_node.upper is not None
        else None
    )
    if lo_sp is not None and (lo_sp.free_symbols - {var}):
        return []
    if hi_sp is not None and (hi_sp.free_symbols - {var}):
        return []

    x_min, x_max, shade_lo, shade_hi, is_improper = _choose_domain(lo_sp, hi_sp)
    asymptotes = _find_vertical_asymptotes(f_sp, var, x_min, x_max)

    # Definite / improper integral -> cartesian_2d_area
    if lo_sp is not None and hi_sp is not None and shade_lo is not None and shade_hi is not None:
        fx, fy = _sample_curve(f_sp, var, x_min, x_max, _DEFAULT_SAMPLE_COUNT, asymptotes)
        sx, sy = _sample_curve(f_sp, var, shade_lo, shade_hi, 220, asymptotes)
        if not is_improper and any(v is not None and math.isfinite(v) for v in sy):
            y_range = _compute_y_range([sy, [0.0]])
        else:
            y_range = _compute_y_range([fy, sy])
        annotations: list[dict[str, Any]] = [
            {
                "kind": "vertical_asymptote",
                "x": ax,
                "label_key": "plots.asymptote",
            }
            for ax in asymptotes
        ]
        if not is_improper:
            annotations.append({"kind": "bound_marker", "x": round(shade_lo, 6), "label": "a"})
            annotations.append({"kind": "bound_marker", "x": round(shade_hi, 6), "label": "b"})

        axes: dict[str, Any] = {
            "x_label": ast_node.variable,
            "y_label": f"f({ast_node.variable})",
            "x_range": [round(x_min, 4), round(x_max, 4)],
        }
        if y_range is not None:
            axes["y_range"] = y_range

        return [
            PlotSpec(
                plot_id="plot_integral_area_01",
                type="cartesian_2d_area",
                title_key="plots.integrand_area.title",
                title_params={"param": ast_node.variable},
                series=[
                    {
                        "name_key": "plots.series.area",
                        "kind": "area",
                        "x": sx,
                        "y": sy,
                        "fill": "tozeroy",
                    },
                    {
                        "name_key": "plots.series.integrand",
                        "kind": "line",
                        "x": fx,
                        "y": fy,
                    },
                ],
                axes=axes,
                annotations=annotations,
            )
        ]

    # Indefinite integral -> cartesian_2d (f(x) + F(x) with C=0)
    fx, fy = _sample_curve(f_sp, var, x_min, x_max, _DEFAULT_SAMPLE_COUNT, asymptotes)
    series: list[dict[str, Any]] = [
        {
            "name_key": "plots.series.integrand",
            "kind": "line",
            "x": fx,
            "y": fy,
        }
    ]
    ys_all: list[list[float | None]] = [fy]

    if result_node is not None:
        anti_ast = _strip_constant_c(result_node)
        anti_sp = ast_to_sympy(anti_ast, assumptions, conventions)
        if anti_sp is not None:
            anti_sp = anti_sp.subs(
                {s: var for s in anti_sp.free_symbols if s.name == ast_node.variable}
            )
            if not (anti_sp.free_symbols - {var}):
                anti_asym = _find_vertical_asymptotes(anti_sp, var, x_min, x_max)
                merged_asym = sorted(set(asymptotes) | set(anti_asym))
                gx, gy = _sample_curve(
                    anti_sp, var, x_min, x_max, _DEFAULT_SAMPLE_COUNT, merged_asym
                )
                series.append(
                    {
                        "name_key": "plots.series.antiderivative",
                        "kind": "line",
                        "dash": "dash",
                        "x": gx,
                        "y": gy,
                    }
                )
                ys_all.append(gy)
                asymptotes = merged_asym

    y_range = _compute_y_range(ys_all)
    axes = {
        "x_label": ast_node.variable,
        "y_label": "y",
        "x_range": [round(x_min, 4), round(x_max, 4)],
    }
    if y_range is not None:
        axes["y_range"] = y_range

    annotations = [
        {
            "kind": "vertical_asymptote",
            "x": ax,
            "label_key": "plots.asymptote",
        }
        for ax in asymptotes
    ]

    return [
        PlotSpec(
            plot_id="plot_integral_indef_01",
            type="cartesian_2d",
            title_key="plots.indefinite.title",
            title_params={"var": ast_node.variable},
            series=series,
            axes=axes,
            annotations=annotations,
        )
    ]
