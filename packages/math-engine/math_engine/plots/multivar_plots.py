"""Safe 2D/3D PlotSpec builder for multivariable calculus, integrals, and vector fields."""

from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

import sympy as sp

from math_engine.ast.nodes import (
    ExprNode,
    FuncCallNode,
    IntegralNode,
    VectorOpNode,
    VectorTupleNode,
)
from math_engine.context.assumptions import AssumptionContext
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import ConventionProfile, PlotSpec

MAX_SURFACE_GRID = 40
_DEFAULT_SURFACE_GRID = 28
MAX_VECTOR_2D_GRID = 12
_DEFAULT_VECTOR_2D_GRID = 8
MAX_VECTOR_3D_GRID = 6
_DEFAULT_VECTOR_3D_GRID = 5
_MAX_CURVE_POINTS = 120
_Z_CLIP = 1e4


def _safe_float(val: Any) -> float | None:
    try:
        if val is None or isinstance(val, bool):
            return None
        ev = complex(val)
        if abs(ev.imag) > 1e-8:
            return None
        fval = float(ev.real)
        if not math.isfinite(fval) or abs(fval) > _Z_CLIP:
            return None
        return round(fval, 4)
    except Exception:
        return None


def _compile_2d(expr: sp.Expr, x_sym: sp.Symbol, y_sym: sp.Symbol) -> Any:
    try:
        fn = sp.lambdify((x_sym, y_sym), expr, modules=["math"])

        def _eval(xv: float, yv: float) -> float | None:
            try:
                return _safe_float(fn(xv, yv))
            except Exception:
                return None

        return _eval
    except Exception:

        def _fallback(xv: float, yv: float) -> float | None:
            try:
                raw = expr.subs({x_sym: xv, y_sym: yv}).evalf(12)
                return _safe_float(raw)
            except Exception:
                return None

        return _fallback


def _compile_nd(expr: sp.Expr, syms: Sequence[sp.Symbol]) -> Any:
    try:
        fn = sp.lambdify(tuple(syms), expr, modules=["math"])

        def _eval(*vals: float) -> float | None:
            try:
                return _safe_float(fn(*vals))
            except Exception:
                return None

        return _eval
    except Exception:

        def _fallback(*vals: float) -> float | None:
            try:
                raw = expr.subs(dict(zip(syms, vals, strict=True))).evalf(12)
                return _safe_float(raw)
            except Exception:
                return None

        return _fallback


def _linspace(lo: float, hi: float, count: int) -> list[float]:
    n = max(2, count)
    step = (hi - lo) / (n - 1)
    return [round(lo + i * step, 4) for i in range(n)]


def build_surface_and_contour_plots(
    expr_sp: sp.Expr,
    x_sym: sp.Symbol,
    y_sym: sp.Symbol,
    x_range: tuple[float, float] = (-3.0, 3.0),
    y_range: tuple[float, float] = (-3.0, 3.0),
    *,
    grid_n: int = _DEFAULT_SURFACE_GRID,
    markers: list[dict[str, Any]] | None = None,
    curve_3d: dict[str, Any] | None = None,
    plot_prefix: str = "plot_mv",
) -> list[PlotSpec]:
    """Generate capped surface_3d and contour_2d PlotSpec objects for z = f(x, y)."""
    n = max(8, min(grid_n, MAX_SURFACE_GRID))
    xs = _linspace(x_range[0], x_range[1], n)
    ys = _linspace(y_range[0], y_range[1], n)
    fn = _compile_2d(expr_sp, x_sym, y_sym)
    z_grid: list[list[float | None]] = []
    has_finite = False
    for yv in ys:
        row: list[float | None] = []
        for xv in xs:
            zv = fn(xv, yv)
            if zv is not None:
                has_finite = True
            row.append(zv)
        z_grid.append(row)
    if not has_finite:
        return []

    surf_series: list[dict[str, Any]] = [
        {
            "name_key": "plots.series.surface",
            "kind": "surface",
            "x": xs,
            "y": ys,
            "z": z_grid,
            "colorscale": "Viridis",
        }
    ]
    contour_series: list[dict[str, Any]] = [
        {
            "name_key": "plots.series.contour",
            "kind": "contour",
            "x": xs,
            "y": ys,
            "z": z_grid,
            "colorscale": "Viridis",
        }
    ]
    if markers:
        surf_series.append(
            {
                "name_key": "plots.series.extrema_markers",
                "kind": "markers_3d",
                "x": [m["x"] for m in markers],
                "y": [m["y"] for m in markers],
                "z": [m["z"] for m in markers],
                "labels": [m.get("label", "") for m in markers],
            }
        )
        contour_series.append(
            {
                "name_key": "plots.series.extrema_markers",
                "kind": "markers_2d",
                "x": [m["x"] for m in markers],
                "y": [m["y"] for m in markers],
                "labels": [m.get("label", "") for m in markers],
            }
        )
    if curve_3d is not None:
        surf_series.append(curve_3d)
        contour_series.append(
            {
                "name_key": "plots.series.curve",
                "kind": "curve_2d",
                "x": curve_3d["x"],
                "y": curve_3d["y"],
            }
        )

    axes_3d = {
        "x_label": x_sym.name,
        "y_label": y_sym.name,
        "z_label": f"f({x_sym.name},{y_sym.name})",
        "x_range": [round(x_range[0], 4), round(x_range[1], 4)],
        "y_range": [round(y_range[0], 4), round(y_range[1], 4)],
    }
    axes_2d = {
        "x_label": x_sym.name,
        "y_label": y_sym.name,
        "x_range": [round(x_range[0], 4), round(x_range[1], 4)],
        "y_range": [round(y_range[0], 4), round(y_range[1], 4)],
    }
    return [
        PlotSpec(
            plot_id=f"{plot_prefix}_surface_3d",
            type="surface_3d",
            title_key="plots.surface_3d.title",
            title_params={"x": x_sym.name, "y": y_sym.name},
            series=surf_series,
            axes=axes_3d,
            annotations=[],
        ),
        PlotSpec(
            plot_id=f"{plot_prefix}_contour_2d",
            type="contour_2d",
            title_key="plots.contour_2d.title",
            title_params={"x": x_sym.name, "y": y_sym.name},
            series=contour_series,
            axes=axes_2d,
            annotations=[],
        ),
    ]


def build_sphere_surface_plot(radius: float, plot_id: str = "plot_spherical_domain") -> PlotSpec:
    """Build parametric sphere surface_3d capped within MAX_SURFACE_GRID."""
    n = 24
    us = _linspace(0.0, math.pi, n)
    vs = _linspace(0.0, 2.0 * math.pi, n)
    x_grid: list[list[float]] = []
    y_grid: list[list[float]] = []
    z_grid: list[list[float]] = []
    for u in us:
        xr, yr, zr = [], [], []
        for v in vs:
            xr.append(round(radius * math.sin(u) * math.cos(v), 4))
            yr.append(round(radius * math.sin(u) * math.sin(v), 4))
            zr.append(round(radius * math.cos(u), 4))
        x_grid.append(xr)
        y_grid.append(yr)
        z_grid.append(zr)
    return PlotSpec(
        plot_id=plot_id,
        type="surface_3d",
        title_key="plots.surface_3d.sphere_title",
        title_params={"r": round(radius, 3)},
        series=[
            {
                "name_key": "plots.series.surface",
                "kind": "surface",
                "x": x_grid,
                "y": y_grid,
                "z": z_grid,
                "colorscale": "Blues",
                "opacity": 0.72,
            }
        ],
        axes={"x_label": "x", "y_label": "y", "z_label": "z"},
        annotations=[],
    )


def build_vector_field_2d_plot(
    fx_sp: sp.Expr,
    fy_sp: sp.Expr,
    x_sym: sp.Symbol,
    y_sym: sp.Symbol,
    x_range: tuple[float, float] = (-2.0, 2.0),
    y_range: tuple[float, float] = (-2.0, 2.0),
    *,
    grid_n: int = _DEFAULT_VECTOR_2D_GRID,
    curve_2d: dict[str, Any] | None = None,
    plot_id: str = "plot_vector_field_2d",
) -> PlotSpec | None:
    """Build capped 2D vector field (quiver) PlotSpec."""
    n = max(3, min(grid_n, MAX_VECTOR_2D_GRID))
    xs = _linspace(x_range[0], x_range[1], n)
    ys = _linspace(y_range[0], y_range[1], n)
    fx_fn = _compile_2d(fx_sp, x_sym, y_sym)
    fy_fn = _compile_2d(fy_sp, x_sym, y_sym)
    px, py, u_vals, v_vals = [], [], [], []
    for yv in ys:
        for xv in xs:
            u = fx_fn(xv, yv)
            v = fy_fn(xv, yv)
            if u is None or v is None:
                continue
            px.append(xv)
            py.append(yv)
            u_vals.append(u)
            v_vals.append(v)
    if not px:
        return None
    series: list[dict[str, Any]] = [
        {
            "name_key": "plots.series.vector_field",
            "kind": "quiver_2d",
            "x": px,
            "y": py,
            "u": u_vals,
            "v": v_vals,
        }
    ]
    if curve_2d is not None:
        series.append(curve_2d)
    return PlotSpec(
        plot_id=plot_id,
        type="vector_field_2d",
        title_key="plots.vector_field_2d.title",
        title_params={},
        series=series,
        axes={
            "x_label": x_sym.name,
            "y_label": y_sym.name,
            "x_range": [round(x_range[0], 4), round(x_range[1], 4)],
            "y_range": [round(y_range[0], 4), round(y_range[1], 4)],
        },
        annotations=[],
    )


def build_vector_field_3d_plot(
    comps_sp: Sequence[sp.Expr],
    syms: Sequence[sp.Symbol],
    xyz_range: tuple[float, float] = (-2.0, 2.0),
    *,
    grid_n: int = _DEFAULT_VECTOR_3D_GRID,
    curve_3d: dict[str, Any] | None = None,
    plot_id: str = "plot_vector_field_3d",
) -> PlotSpec | None:
    """Build capped 3D vector field (Plotly cone) PlotSpec (max 6^3 = 216 vectors)."""
    if len(comps_sp) != 3 or len(syms) != 3:
        return None
    n = max(3, min(grid_n, MAX_VECTOR_3D_GRID))
    coords = _linspace(xyz_range[0], xyz_range[1], n)
    fns = [_compile_nd(c, syms) for c in comps_sp]
    px, py, pz, u_vals, v_vals, w_vals = [], [], [], [], [], []
    for zv in coords:
        for yv in coords:
            for xv in coords:
                u, v, w = fns[0](xv, yv, zv), fns[1](xv, yv, zv), fns[2](xv, yv, zv)
                if u is None or v is None or w is None:
                    continue
                px.append(xv)
                py.append(yv)
                pz.append(zv)
                u_vals.append(u)
                v_vals.append(v)
                w_vals.append(w)
    if not px:
        return None
    series: list[dict[str, Any]] = [
        {
            "name_key": "plots.series.vector_field",
            "kind": "cone_3d",
            "x": px,
            "y": py,
            "z": pz,
            "u": u_vals,
            "v": v_vals,
            "w": w_vals,
            "colorscale": "Viridis",
        }
    ]
    if curve_3d is not None:
        series.append(curve_3d)
    return PlotSpec(
        plot_id=plot_id,
        type="vector_field_3d",
        title_key="plots.vector_field_3d.title",
        title_params={},
        series=series,
        axes={"x_label": syms[0].name, "y_label": syms[1].name, "z_label": syms[2].name},
        annotations=[],
    )


def _sample_curve_coords(
    r_vec: Sequence[sp.Expr],
    t_sym: sp.Symbol,
    t_lo: float,
    t_hi: float,
    f_sp: sp.Expr | None = None,
    coord_vars: Sequence[sp.Symbol] | None = None,
) -> tuple[list[float], list[float], list[float] | None]:
    ts = _linspace(t_lo, t_hi, 60)
    fns = [_compile_nd(c, [t_sym]) for c in r_vec]
    xs, ys = [], []
    zs: list[float] = []
    f_sub_fn = None
    if f_sp is not None and coord_vars is not None and len(r_vec) == 2:
        f_sub_fn = _compile_nd(f_sp.subs(dict(zip(coord_vars, r_vec, strict=True))), [t_sym])
    for tv in ts[:_MAX_CURVE_POINTS]:
        xv = fns[0](tv)
        yv = fns[1](tv)
        if xv is None or yv is None:
            continue
        if len(r_vec) == 3:
            zv = fns[2](tv)
            if zv is None:
                continue
            zs.append(zv)
        elif f_sub_fn is not None:
            fv = f_sub_fn(tv)
            zs.append(fv if fv is not None else 0.0)
        xs.append(xv)
        ys.append(yv)
    return (xs, ys, zs if zs else None)


def _bound_float(
    node: ExprNode | None, assumptions: AssumptionContext, conventions: ConventionProfile
) -> float | None:
    if node is None:
        return None
    sp_val = ast_to_sympy(node, assumptions, conventions)
    if sp_val is None or sp_val.free_symbols:
        return None
    return _safe_float(sp_val.evalf())


def build_multivar_plots(
    ast_node: ExprNode,
    module: str,
    operation: str,
    assumptions: AssumptionContext,
    conventions: ConventionProfile,
) -> list[PlotSpec]:
    """Generate capped 2D/3D plots for Sprint 05/06 multivariable operations."""
    if module != "multivar":
        return []
    try:
        # 1. Double iterated integral -> surface_3d + contour_2d
        if (
            operation == "double_integral"
            and isinstance(ast_node, IntegralNode)
            and isinstance(ast_node.integrand, IntegralNode)
            and not isinstance(ast_node.integrand.integrand, IntegralNode)
        ):
            inner = ast_node.integrand
            f_sp = ast_to_sympy(inner.integrand, assumptions, conventions)
            if f_sp is None:
                return []
            vx = sp.Symbol(ast_node.variable, real=True)
            vy = sp.Symbol(inner.variable, real=True)
            f_sp = f_sp.subs(
                {
                    s: vx if s.name == vx.name else vy
                    for s in f_sp.free_symbols
                    if s.name in (vx.name, vy.name)
                }
            )
            if f_sp.free_symbols - {vx, vy}:
                return []
            x0, x1 = (
                _bound_float(ast_node.lower, assumptions, conventions),
                _bound_float(ast_node.upper, assumptions, conventions),
            )
            y0, y1 = (
                _bound_float(inner.lower, assumptions, conventions),
                _bound_float(inner.upper, assumptions, conventions),
            )
            xr = (x0, x1) if x0 is not None and x1 is not None and x1 > x0 else (-2.0, 2.0)
            yr = (y0, y1) if y0 is not None and y1 is not None and y1 > y0 else (-2.0, 2.0)
            return build_surface_and_contour_plots(
                f_sp, vx, vy, xr, yr, plot_prefix="plot_double_int"
            )

        # 2. Polar integral -> surface_3d + contour_2d on [-R, R]^2
        if (
            operation == "polar_integral"
            and isinstance(ast_node, FuncCallNode)
            and len(ast_node.args) in (2, 5)
        ):
            f_sp = ast_to_sympy(ast_node.args[0], assumptions, conventions)
            r_hi_idx = 1 if len(ast_node.args) == 2 else 2
            r_hi = _bound_float(ast_node.args[r_hi_idx], assumptions, conventions)
            if f_sp is None or r_hi is None or r_hi <= 0:
                return []
            x, y = sp.Symbol("x", real=True), sp.Symbol("y", real=True)
            f_sp = f_sp.subs(
                {s: x if s.name == "x" else y for s in f_sp.free_symbols if s.name in ("x", "y")}
            )
            if f_sp.free_symbols - {x, y}:
                return []
            return build_surface_and_contour_plots(
                f_sp, x, y, (-r_hi, r_hi), (-r_hi, r_hi), plot_prefix="plot_polar_int"
            )

        # 3. Spherical integral -> parametric sphere surface_3d
        if (
            operation == "spherical_integral"
            and isinstance(ast_node, FuncCallNode)
            and len(ast_node.args) in (2, 3, 7)
        ):
            r_hi_idx = 1 if len(ast_node.args) == 2 else 2
            r_hi = _bound_float(ast_node.args[r_hi_idx], assumptions, conventions)
            if r_hi is not None and r_hi > 0:
                return [build_sphere_surface_plot(r_hi)]

        # 4. Cylindrical integral -> surface slice of integrand over [-R, R]^2
        if (
            operation == "cylindrical_integral"
            and isinstance(ast_node, FuncCallNode)
            and len(ast_node.args) in (3, 7)
        ):
            f_sp = ast_to_sympy(ast_node.args[0], assumptions, conventions)
            r_hi_idx = 1 if len(ast_node.args) == 3 else 2
            r_hi = _bound_float(ast_node.args[r_hi_idx], assumptions, conventions)
            if f_sp is None or r_hi is None or r_hi <= 0:
                return []
            x, y, z = (
                sp.Symbol("x", real=True),
                sp.Symbol("y", real=True),
                sp.Symbol("z", real=True),
            )
            f_sp = f_sp.subs(
                {
                    s: x if s.name == "x" else y if s.name == "y" else z
                    for s in f_sp.free_symbols
                    if s.name in ("x", "y", "z")
                }
            )
            f_slice = f_sp.subs(z, 0)
            if f_slice.free_symbols - {x, y}:
                return []
            return build_surface_and_contour_plots(
                f_slice, x, y, (-r_hi, r_hi), (-r_hi, r_hi), plot_prefix="plot_cyl_int"
            )

        # 5. Scalar line integral (2D) -> surface + 3D curve
        if (
            operation == "line_integral_scalar"
            and isinstance(ast_node, FuncCallNode)
            and len(ast_node.args) == 5
        ):
            if not isinstance(ast_node.args[1], VectorTupleNode):
                return []
            f_sp = ast_to_sympy(ast_node.args[0], assumptions, conventions)
            r_vec = [ast_to_sympy(c, assumptions, conventions) for c in ast_node.args[1].components]
            t_lo = _bound_float(ast_node.args[3], assumptions, conventions)
            t_hi = _bound_float(ast_node.args[4], assumptions, conventions)
            r_non_none = [c for c in r_vec if c is not None]
            if (
                f_sp is None
                or len(r_non_none) != len(r_vec)
                or t_lo is None
                or t_hi is None
                or len(r_non_none) != 2
            ):
                return []
            x, y = sp.Symbol("x", real=True), sp.Symbol("y", real=True)
            t_sym = sp.Symbol(
                ast_node.args[2].name if hasattr(ast_node.args[2], "name") else "t", real=True
            )
            f_sp = f_sp.subs(
                {s: x if s.name == "x" else y for s in f_sp.free_symbols if s.name in ("x", "y")}
            )
            r_mapped = [
                c.subs({s: t_sym for s in c.free_symbols if s.name == t_sym.name})
                for c in r_non_none
            ]
            if f_sp.free_symbols - {x, y} or any(c.free_symbols - {t_sym} for c in r_mapped):
                return []
            cx, cy, cz = _sample_curve_coords(r_mapped, t_sym, t_lo, t_hi, f_sp, [x, y])
            if not cx:
                return []
            pad = 0.5
            xr = (min(cx) - pad, max(cx) + pad)
            yr = (min(cy) - pad, max(cy) + pad)
            curve = {
                "name_key": "plots.series.curve",
                "kind": "curve_3d",
                "x": cx,
                "y": cy,
                "z": cz or [0.0] * len(cx),
            }
            return build_surface_and_contour_plots(
                f_sp, x, y, xr, yr, curve_3d=curve, plot_prefix="plot_line_scalar"
            )

        # 6. Vector line integral (2D / 3D) -> vector field + curve overlay
        if (
            operation == "line_integral_vector"
            and isinstance(ast_node, FuncCallNode)
            and len(ast_node.args) == 5
        ):
            if not isinstance(ast_node.args[0], VectorTupleNode) or not isinstance(
                ast_node.args[1], VectorTupleNode
            ):
                return []
            f_vec_raw = [
                ast_to_sympy(c, assumptions, conventions) for c in ast_node.args[0].components
            ]
            r_vec_raw = [
                ast_to_sympy(c, assumptions, conventions) for c in ast_node.args[1].components
            ]
            f_vec_ok = [c for c in f_vec_raw if c is not None]
            r_vec_ok = [c for c in r_vec_raw if c is not None]
            t_lo = _bound_float(ast_node.args[3], assumptions, conventions)
            t_hi = _bound_float(ast_node.args[4], assumptions, conventions)
            dim = len(r_vec_raw)
            if (
                len(f_vec_raw) != dim
                or dim not in (2, 3)
                or len(f_vec_ok) != dim
                or len(r_vec_ok) != dim
                or t_lo is None
                or t_hi is None
            ):
                return []
            syms = [sp.Symbol(n, real=True) for n in ("x", "y", "z")[:dim]]
            t_sym = sp.Symbol(
                ast_node.args[2].name if hasattr(ast_node.args[2], "name") else "t", real=True
            )
            sym_map_by_name = {s.name: s for s in syms}
            f_mapped = [
                c.subs(
                    {
                        s: sym_map_by_name[s.name]
                        for s in c.free_symbols
                        if s.name in sym_map_by_name
                    }
                )
                for c in f_vec_ok
            ]
            r_mapped = [
                c.subs({s: t_sym for s in c.free_symbols if s.name == t_sym.name}) for c in r_vec_ok
            ]
            if any(c.free_symbols - set(syms) for c in f_mapped) or any(
                c.free_symbols - {t_sym} for c in r_mapped
            ):
                return []
            cx, cy, cz = _sample_curve_coords(r_mapped, t_sym, t_lo, t_hi)
            if not cx:
                return []
            if dim == 2:
                pad = 0.6
                xr = (min(cx) - pad, max(cx) + pad)
                yr = (min(cy) - pad, max(cy) + pad)
                curve_2d = {"name_key": "plots.series.curve", "kind": "curve_2d", "x": cx, "y": cy}
                vf = build_vector_field_2d_plot(
                    f_mapped[0], f_mapped[1], syms[0], syms[1], xr, yr, curve_2d=curve_2d
                )
                return [vf] if vf is not None else []
            span = max(max(abs(v) for v in cx + cy + (cz or [0.0])), 1.0) + 0.5
            curve_3d = {
                "name_key": "plots.series.curve",
                "kind": "curve_3d",
                "x": cx,
                "y": cy,
                "z": cz or [0.0] * len(cx),
            }
            vf3 = build_vector_field_3d_plot(f_mapped, syms, (-span, span), curve_3d=curve_3d)
            return [vf3] if vf3 is not None else []

        # 7. Extrema (2 variables) -> surface_3d + contour_2d with stationary markers
        if operation == "extrema" and isinstance(ast_node, FuncCallNode) and ast_node.args:
            f_sp = ast_to_sympy(ast_node.args[0], assumptions, conventions)
            if f_sp is None:
                return []
            syms = sorted(f_sp.free_symbols, key=lambda s: s.name)
            if len(syms) != 2:
                return []
            x, y = sp.Symbol(syms[0].name, real=True), sp.Symbol(syms[1].name, real=True)
            f_sp = f_sp.subs({syms[0]: x, syms[1]: y})
            raw_pts = sp.solve([sp.diff(f_sp, x), sp.diff(f_sp, y)], [x, y], dict=True)
            markers: list[dict[str, Any]] = []
            for pt in raw_pts:
                if x not in pt or y not in pt:
                    continue
                px, py = _safe_float(pt[x].evalf()), _safe_float(pt[y].evalf())
                pz = _safe_float(f_sp.subs(pt).evalf())
                if px is not None and py is not None and pz is not None:
                    markers.append({"x": px, "y": py, "z": pz, "label": f"({px}, {py})"})
            xr = (
                (min(m["x"] for m in markers) - 2.0, max(m["x"] for m in markers) + 2.0)
                if markers
                else (-3.0, 3.0)
            )
            yr = (
                (min(m["y"] for m in markers) - 2.0, max(m["y"] for m in markers) + 2.0)
                if markers
                else (-3.0, 3.0)
            )
            return build_surface_and_contour_plots(
                f_sp, x, y, xr, yr, markers=markers or None, plot_prefix="plot_extrema"
            )

        # 8. Curl / 3D Divergence -> vector_field_3d
        if operation in ("curl", "divergence"):
            vec_node = (
                ast_node.operand
                if isinstance(ast_node, VectorOpNode)
                else (
                    ast_node.args[0]
                    if isinstance(ast_node, FuncCallNode) and ast_node.args
                    else None
                )
            )
            if isinstance(vec_node, VectorTupleNode):
                comps_raw = [ast_to_sympy(c, assumptions, conventions) for c in vec_node.components]
                comps = [c for c in comps_raw if c is not None]
                if len(comps) != len(comps_raw):
                    return []
                dim = len(comps)
                if dim == 2 and operation == "divergence":
                    x, y = sp.Symbol("x", real=True), sp.Symbol("y", real=True)
                    mapped = [
                        c.subs(
                            {
                                s: x if s.name == "x" else y
                                for s in c.free_symbols
                                if s.name in ("x", "y")
                            }
                        )
                        for c in comps
                    ]
                    if any(c.free_symbols - {x, y} for c in mapped):
                        return []
                    vf2 = build_vector_field_2d_plot(mapped[0], mapped[1], x, y)
                    return [vf2] if vf2 is not None else []
                if dim == 3:
                    syms = [
                        sp.Symbol("x", real=True),
                        sp.Symbol("y", real=True),
                        sp.Symbol("z", real=True),
                    ]
                    by_name = {s.name: s for s in syms}
                    mapped = [
                        c.subs({s: by_name[s.name] for s in c.free_symbols if s.name in by_name})
                        for c in comps
                    ]
                    if any(c.free_symbols - set(syms) for c in mapped):
                        return []
                    vf3 = build_vector_field_3d_plot(mapped, syms)
                    return [vf3] if vf3 is not None else []
    except Exception:
        return []
    return []
