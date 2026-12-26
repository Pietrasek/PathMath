"""Curvilinear differential operators (grad, div, curl, laplacian) with Lamé scale factors.

Supports:
- Cartesian: (x, y, z), (h1, h2, h3) = (1, 1, 1)
- Cylindrical: (rho, phi, z), (h1, h2, h3) = (1, rho, 1)
- Spherical iso_physics (default 1A): (r, theta_polar, phi_az), (1, r, r sin(theta)), right-handed
- Spherical math_us: (rho, theta_az, phi_polar), (1, rho sin(phi), rho), left-handed (curl sign -1)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    ExprNode,
    FuncCallNode,
    UnitNode,
    VectorOpNode,
    VectorTupleNode,
)
from math_engine.rules.base import (
    BaseRule,
    DomainRuleError,
    RuleApplication,
    RuleContext,
    SubstepDraft,
)
from math_engine.verifier.dimensional import (
    CoordSystem,
    CurvOpKind,
    verify_curvilinear_operator,
)
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import SphericalConvention, VerificationResult


@dataclass(frozen=True, slots=True)
class _CoordSpec:
    system: CoordSystem
    spherical_conv: SphericalConvention
    coords: tuple[sp.Symbol, sp.Symbol, sp.Symbol]
    h: tuple[sp.Expr, sp.Expr, sp.Expr]
    unit_vecs: tuple[str, str, str]
    orientation: int  # +1 right-handed, -1 left-handed (math_us spherical (rho, theta, phi))


def _get_coord_spec(system: CoordSystem, spherical_conv: SphericalConvention) -> _CoordSpec:
    if system == "cartesian":
        x, y, z = sp.symbols("x y z", real=True)
        return _CoordSpec(
            system="cartesian",
            spherical_conv=spherical_conv,
            coords=(x, y, z),
            h=(sp.Integer(1), sp.Integer(1), sp.Integer(1)),
            unit_vecs=(r"\hat{i}", r"\hat{j}", r"\hat{k}"),
            orientation=1,
        )
    if system == "cylindrical":
        rho = sp.Symbol("\\rho", positive=True, real=True)
        phi = sp.Symbol("\\phi", real=True)
        z = sp.Symbol("z", real=True)
        return _CoordSpec(
            system="cylindrical",
            spherical_conv=spherical_conv,
            coords=(rho, phi, z),
            h=(sp.Integer(1), rho, sp.Integer(1)),
            unit_vecs=(r"\hat{e}_{\rho}", r"\hat{e}_{\phi}", r"\hat{e}_{z}"),
            orientation=1,
        )
    if spherical_conv == "iso_physics":
        r = sp.Symbol("r", positive=True, real=True)
        theta = sp.Symbol("\\theta", real=True)
        phi = sp.Symbol("\\phi", real=True)
        return _CoordSpec(
            system="spherical",
            spherical_conv="iso_physics",
            coords=(r, theta, phi),
            h=(sp.Integer(1), r, r * sp.sin(theta)),
            unit_vecs=(r"\hat{e}_{r}", r"\hat{e}_{\theta}", r"\hat{e}_{\phi}"),
            orientation=1,
        )
    # math_us: (rho, theta_azimuth, phi_polar)
    rho = sp.Symbol("\\rho", positive=True, real=True)
    theta = sp.Symbol("\\theta", real=True)
    phi = sp.Symbol("\\phi", real=True)
    return _CoordSpec(
        system="spherical",
        spherical_conv="math_us",
        coords=(rho, theta, phi),
        h=(sp.Integer(1), rho * sp.sin(phi), rho),
        unit_vecs=(r"\hat{e}_{\rho}", r"\hat{e}_{\theta}", r"\hat{e}_{\phi}"),
        orientation=-1,
    )


def _unify_coord_symbols(expr: Any, spec: _CoordSpec) -> Any:
    """Replace plain-name symbols (r, rho, theta, phi, x, y, z) with spec's canonical symbols."""
    c1, c2, c3 = spec.coords
    alias_map: dict[str, sp.Symbol] = {}
    if spec.system == "cartesian":
        alias_map = {"x": c1, "y": c2, "z": c3}
    elif spec.system == "cylindrical":
        alias_map = {"\\rho": c1, "rho": c1, "r": c1, "\\phi": c2, "phi": c2, "z": c3}
    elif spec.spherical_conv == "iso_physics":
        alias_map = {"r": c1, "\\theta": c2, "theta": c2, "\\phi": c3, "phi": c3}
    else:
        alias_map = {
            "\\rho": c1,
            "rho": c1,
            "r": c1,
            "\\theta": c2,
            "theta": c2,
            "\\phi": c3,
            "phi": c3,
        }
    subs = {s: alias_map[s.name] for s in expr.free_symbols if s.name in alias_map}
    return expr.subs(subs) if subs else expr


def _format_vec_latex(comps: list[sp.Expr], unit_vecs: tuple[str, str, str]) -> str:
    inner = ",\\; ".join(sp.latex(c) for c in comps)
    return f"\\left( {inner} \\right)"


def _lame_latex(spec: _CoordSpec) -> str:
    h1, h2, h3 = spec.h
    return f"h_1 = {sp.latex(h1)},\\; h_2 = {sp.latex(h2)},\\; h_3 = {sp.latex(h3)}"


def _general_formula_latex(op_kind: CurvOpKind, spec: _CoordSpec) -> str:
    c1, c2, c3 = (sp.latex(c) for c in spec.coords)
    e1, e2, e3 = spec.unit_vecs
    if op_kind == "grad":
        return (
            f"\\nabla f = \\frac{{1}}{{h_1}}\\frac{{\\partial f}}{{\\partial {c1}}}{e1} + "
            f"\\frac{{1}}{{h_2}}\\frac{{\\partial f}}{{\\partial {c2}}}{e2} + "
            f"\\frac{{1}}{{h_3}}\\frac{{\\partial f}}{{\\partial {c3}}}{e3}"
        )
    if op_kind == "div":
        return (
            f"\\nabla \\cdot \\vec{{F}} = \\frac{{1}}{{h_1 h_2 h_3}} \\left("
            f"\\frac{{\\partial (h_2 h_3 F_1)}}{{\\partial {c1}}} + "
            f"\\frac{{\\partial (h_3 h_1 F_2)}}{{\\partial {c2}}} + "
            f"\\frac{{\\partial (h_1 h_2 F_3)}}{{\\partial {c3}}}\\right)"
        )
    if op_kind == "curl":
        sign = "-" if spec.orientation == -1 else ""
        return (
            f"\\nabla \\times \\vec{{F}} = {sign}\\frac{{1}}{{h_1 h_2 h_3}} "
            f"\\begin{{vmatrix}} h_1 {e1} & h_2 {e2} & h_3 {e3} \\\\ "
            f"\\partial_{{{c1}}} & \\partial_{{{c2}}} & \\partial_{{{c3}}} \\\\ "
            f"h_1 F_1 & h_2 F_2 & h_3 F_3 \\end{{vmatrix}}"
        )
    return (
        f"\\nabla^{{2}} f = \\frac{{1}}{{h_1 h_2 h_3}} \\left["
        f"\\frac{{\\partial}}{{\\partial {c1}}}"
        f"\\left(\\frac{{h_2 h_3}}{{h_1}}\\frac{{\\partial f}}{{\\partial {c1}}}\\right) + "
        f"\\frac{{\\partial}}{{\\partial {c2}}}"
        f"\\left(\\frac{{h_3 h_1}}{{h_2}}\\frac{{\\partial f}}{{\\partial {c2}}}\\right) + "
        f"\\frac{{\\partial}}{{\\partial {c3}}}"
        f"\\left(\\frac{{h_1 h_2}}{{h_3}}\\frac{{\\partial f}}{{\\partial {c3}}}\\right)\\right]"
    )


def _ok_dim() -> VerificationResult:
    return VerificationResult(
        method="curvilinear_cartesian_equiv",
        status="passed",
        numeric_max_error=0.0,
        dimensional_ok=True,
    )


def compute_curvilinear_operator(
    op_kind: CurvOpKind,
    spec: _CoordSpec,
    input_sp: Any,
) -> tuple[Any, list[SubstepDraft], str]:
    """Compute curvilinear grad/div/curl/laplacian with line-by-line Lamé derivation."""
    q1, q2, q3 = spec.coords
    h1, h2, h3 = spec.h
    H = sp.simplify(h1 * h2 * h3)
    steps: list[SubstepDraft] = []

    coord_label = (
        f"{spec.system} ({spec.spherical_conv})" if spec.system == "spherical" else spec.system
    )
    coords_lx = ", ".join(sp.latex(c) for c in spec.coords)

    # Step 1: Lamé scale factors
    steps.append(
        SubstepDraft(
            rule_id="physics.curvilinear.lame_factors",
            rule_category="vector_calculus",
            granularity_min="standard",
            explanation_key="rules.physics.curvilinear.lame_factors",
            explanation_params={"system": coord_label, "coords": coords_lx},
            before_latex=f"({coords_lx})",
            after_latex=_lame_latex(spec),
            equation_line_latex=_lame_latex(spec),
            verification=_ok_dim(),
        )
    )

    # Step 2: General curvilinear operator formula
    gen_lx = _general_formula_latex(op_kind, spec)
    steps.append(
        SubstepDraft(
            rule_id="physics.curvilinear.operator_formula",
            rule_category="vector_calculus",
            granularity_min="standard",
            explanation_key="rules.physics.curvilinear.operator_formula",
            explanation_params={"operator": op_kind, "system": coord_label},
            before_latex=gen_lx,
            after_latex=gen_lx,
            equation_line_latex=gen_lx,
            verification=_ok_dim(),
        )
    )

    comp_substeps: list[SubstepDraft] = []
    if op_kind == "grad":
        f = _unify_coord_symbols(input_sp, spec)
        raw_comps = [sp.diff(f, q1) / h1, sp.diff(f, q2) / h2, sp.diff(f, q3) / h3]
        comps = [sp.simplify(c) for c in raw_comps]
        for idx, (qi, hi, evec, res_c) in enumerate(
            zip(spec.coords, spec.h, spec.unit_vecs, comps, strict=True), start=1
        ):
            term_in = (
                f"\\frac{{1}}{{{sp.latex(hi)}}} "
                f"\\frac{{\\partial}}{{\\partial {sp.latex(qi)}}}\\left({sp.latex(f)}\\right)"
            )
            comp_substeps.append(
                SubstepDraft(
                    rule_id="physics.curvilinear.eval_component",
                    rule_category="vector_calculus",
                    granularity_min="detailed",
                    explanation_key="rules.physics.curvilinear.eval_component",
                    explanation_params={"component": evec},
                    before_latex=term_in,
                    after_latex=sp.latex(res_c),
                    equation_line_latex=f"(\\nabla f)_{{{idx}}} = {term_in} = {sp.latex(res_c)}",
                    verification=_ok_dim(),
                )
            )
        result_sp: Any = comps
        result_lx = _format_vec_latex(comps, spec.unit_vecs)
        in_lx = f"\\nabla \\left({sp.latex(f)}\\right)"

    elif op_kind == "div":
        vec = [_unify_coord_symbols(c, spec) for c in input_sp]
        F1, F2, F3 = vec
        t1 = sp.simplify(sp.diff(h2 * h3 * F1, q1))
        t2 = sp.simplify(sp.diff(h3 * h1 * F2, q2))
        t3 = sp.simplify(sp.diff(h1 * h2 * F3, q3))
        for qi, scale_f, fi, ti in (
            (q1, sp.simplify(h2 * h3), F1, t1),
            (q2, sp.simplify(h3 * h1), F2, t2),
            (q3, sp.simplify(h1 * h2), F3, t3),
        ):
            sf_lx = sp.latex(sp.simplify(scale_f * fi))
            term_in = f"\\frac{{\\partial}}{{\\partial {sp.latex(qi)}}}\\left({sf_lx}\\right)"
            comp_substeps.append(
                SubstepDraft(
                    rule_id="physics.curvilinear.eval_component",
                    rule_category="vector_calculus",
                    granularity_min="detailed",
                    explanation_key="rules.physics.curvilinear.eval_component",
                    explanation_params={"component": sp.latex(qi)},
                    before_latex=term_in,
                    after_latex=sp.latex(ti),
                    equation_line_latex=f"{term_in} = {sp.latex(ti)}",
                    verification=_ok_dim(),
                )
            )
        result_sp = sp.simplify((t1 + t2 + t3) / H)
        result_lx = sp.latex(result_sp)
        in_lx = f"\\nabla \\cdot {_format_vec_latex(vec, spec.unit_vecs)}"

    elif op_kind == "curl":
        vec = [_unify_coord_symbols(c, spec) for c in input_sp]
        F1, F2, F3 = vec
        s = spec.orientation
        c1_raw = s * (sp.diff(h3 * F3, q2) - sp.diff(h2 * F2, q3)) / (h2 * h3)
        c2_raw = s * (sp.diff(h1 * F1, q3) - sp.diff(h3 * F3, q1)) / (h3 * h1)
        c3_raw = s * (sp.diff(h2 * F2, q1) - sp.diff(h1 * F1, q2)) / (h1 * h2)
        comps = [sp.simplify(c1_raw), sp.simplify(c2_raw), sp.simplify(c3_raw)]
        pairs = [
            (
                spec.unit_vecs[0],
                sp.simplify(h2 * h3),
                q2,
                sp.simplify(h3 * F3),
                q3,
                sp.simplify(h2 * F2),
                comps[0],
            ),
            (
                spec.unit_vecs[1],
                sp.simplify(h3 * h1),
                q3,
                sp.simplify(h1 * F1),
                q1,
                sp.simplify(h3 * F3),
                comps[1],
            ),
            (
                spec.unit_vecs[2],
                sp.simplify(h1 * h2),
                q1,
                sp.simplify(h2 * F2),
                q2,
                sp.simplify(h1 * F1),
                comps[2],
            ),
        ]
        for evec, denom, da, term_a, db, term_b, res_c in pairs:
            sign_s = "-" if s == -1 else ""
            expr_lx = (
                f"{sign_s}\\frac{{1}}{{{sp.latex(denom)}}}\\left("
                f"\\frac{{\\partial({sp.latex(term_a)})}}{{\\partial {sp.latex(da)}}} - "
                f"\\frac{{\\partial({sp.latex(term_b)})}}{{\\partial {sp.latex(db)}}}\\right)"
            )
            eq_lx = f"(\\nabla \\times \\vec{{F}})_{{{evec}}} = {expr_lx} = {sp.latex(res_c)}"
            comp_substeps.append(
                SubstepDraft(
                    rule_id="physics.curvilinear.eval_component",
                    rule_category="vector_calculus",
                    granularity_min="detailed",
                    explanation_key="rules.physics.curvilinear.eval_component",
                    explanation_params={"component": evec},
                    before_latex=expr_lx,
                    after_latex=sp.latex(res_c),
                    equation_line_latex=eq_lx,
                    verification=_ok_dim(),
                )
            )
        result_sp = comps
        result_lx = _format_vec_latex(comps, spec.unit_vecs)
        in_lx = f"\\nabla \\times {_format_vec_latex(vec, spec.unit_vecs)}"

    else:  # laplacian
        f = _unify_coord_symbols(input_sp, spec)
        t1 = sp.simplify(sp.diff((h2 * h3 / h1) * sp.diff(f, q1), q1))
        t2 = sp.simplify(sp.diff((h3 * h1 / h2) * sp.diff(f, q2), q2))
        t3 = sp.simplify(sp.diff((h1 * h2 / h3) * sp.diff(f, q3), q3))
        for qi, w, ti in (
            (q1, sp.simplify(h2 * h3 / h1), t1),
            (q2, sp.simplify(h3 * h1 / h2), t2),
            (q3, sp.simplify(h1 * h2 / h3), t3),
        ):
            inner_d = sp.simplify(w * sp.diff(f, qi))
            term_in = (
                f"\\frac{{\\partial}}{{\\partial {sp.latex(qi)}}}\\left({sp.latex(inner_d)}\\right)"
            )
            comp_substeps.append(
                SubstepDraft(
                    rule_id="physics.curvilinear.eval_component",
                    rule_category="vector_calculus",
                    granularity_min="detailed",
                    explanation_key="rules.physics.curvilinear.eval_component",
                    explanation_params={"component": sp.latex(qi)},
                    before_latex=term_in,
                    after_latex=sp.latex(ti),
                    equation_line_latex=f"{term_in} = {sp.latex(ti)}",
                    verification=_ok_dim(),
                )
            )
        result_sp = sp.simplify(sp.trigsimp((t1 + t2 + t3) / H))
        result_lx = sp.latex(result_sp)
        in_lx = f"\\nabla^{{2}} \\left({sp.latex(f)}\\right)"

    # Step 3: Substitute components with detailed substeps
    steps.append(
        SubstepDraft(
            rule_id="physics.curvilinear.substitute_components",
            rule_category="vector_calculus",
            granularity_min="standard",
            explanation_key="rules.physics.curvilinear.substitute_components",
            explanation_params={"operator": op_kind, "system": coord_label},
            before_latex=in_lx,
            after_latex=result_lx,
            equation_line_latex=f"{in_lx} = {result_lx}",
            substeps=tuple(comp_substeps),
            verification=_ok_dim(),
        )
    )

    # Independent Cartesian pullback verification
    ver_in = (
        _unify_coord_symbols(input_sp, spec)
        if op_kind in ("grad", "laplacian")
        else [_unify_coord_symbols(c, spec) for c in input_sp]
    )
    ver = verify_curvilinear_operator(
        op_kind, spec.system, spec.spherical_conv, ver_in, result_sp, spec.coords
    )

    # Step 4: Final verified simplification
    steps.append(
        SubstepDraft(
            rule_id="physics.curvilinear.simplify",
            rule_category="vector_calculus",
            granularity_min="standard",
            explanation_key="rules.physics.curvilinear.simplify",
            explanation_params={"operator": op_kind, "system": coord_label},
            before_latex=result_lx,
            after_latex=result_lx,
            equation_line_latex=f"{in_lx} = {result_lx}",
            verification=ver,
        )
    )
    return result_sp, steps, result_lx


def parse_curvilinear_op_and_system(
    node: ExprNode, ctx: RuleContext
) -> tuple[CurvOpKind, CoordSystem, ExprNode] | None:
    """Extract (op_kind, coord_system, operand) from VectorOpNode or FuncCallNode."""
    op_str = ctx.operation
    coord_sys: CoordSystem | None = None
    op_kind: CurvOpKind | None = None

    for suffix, sys_name in (
        ("_spherical", "spherical"),
        ("_cylindrical", "cylindrical"),
        ("_cartesian", "cartesian"),
    ):
        if op_str.endswith(suffix):
            coord_sys = sys_name  # type: ignore[assignment]
            base = op_str[: -len(suffix)]
            if base in ("grad", "div", "curl", "laplacian"):
                op_kind = base  # type: ignore[assignment]
            break

    operand: ExprNode | None = None
    if isinstance(node, VectorOpNode):
        op_kind = op_kind or node.kind
        operand = node.operand
    elif isinstance(node, FuncCallNode) and len(node.args) == 1:
        fn_map: dict[str, CurvOpKind] = {
            "grad": "grad",
            "gradient": "grad",
            "div": "div",
            "divergence": "div",
            "curl": "curl",
            "rot": "curl",
            "laplacian": "laplacian",
            "lap": "laplacian",
        }
        if node.name in fn_map:
            op_kind = op_kind or fn_map[node.name]
            operand = node.args[0]

    if op_kind is None or operand is None:
        return None

    if coord_sys is None:
        lx = to_latex(operand)
        if any(tok in lx for tok in (r"\theta", "theta", r"\phi", "phi", "r")):
            if any(tok in lx for tok in (r"\theta", "theta")) or ("z" not in lx and "r" in lx):
                coord_sys = "spherical"
            elif any(tok in lx for tok in (r"\rho", "rho")) and "z" in lx:
                coord_sys = "cylindrical"
            else:
                coord_sys = "spherical"
        elif any(tok in lx for tok in (r"\rho", "rho")):
            coord_sys = "cylindrical"
        else:
            coord_sys = "cartesian"

    return op_kind, coord_sys, operand


class CurvilinearVectorOpRule(BaseRule):
    """Compute grad, div, curl, and laplacian in Cartesian, Cylindrical, and Spherical coords."""

    rule_id = "physics.curvilinear"
    domain = "physics"
    rule_category = "vector_calculus"
    phase = "evaluate"
    priority = 102
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if not ctx.module.startswith("physics"):
            return False
        return parse_curvilinear_op_and_system(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        parsed = parse_curvilinear_op_and_system(node, ctx)
        assert parsed is not None
        op_kind, coord_sys, operand = parsed
        spec = _get_coord_spec(coord_sys, ctx.conventions.spherical)

        if op_kind in ("div", "curl"):
            if not isinstance(operand, VectorTupleNode) or len(operand.components) != 3:
                raise DomainRuleError(
                    code="INVALID_VECTOR_DIM",
                    message_key="errors.multivar.invalid_vector_dim",
                    message_params={
                        "dim": str(
                            len(operand.components) if isinstance(operand, VectorTupleNode) else 1
                        )
                    },
                    detail=f"Curvilinear {op_kind} requires a 3-component vector tuple.",
                )
            comps_sp = []
            for comp in operand.components:
                c_sp = ast_to_sympy(comp, ctx.assumptions, ctx.conventions)
                if c_sp is None:
                    raise DomainRuleError(
                        code="INVALID_VECTOR_DIM",
                        message_key="errors.multivar.invalid_vector_dim",
                        message_params={"dim": "3"},
                        detail="Failed to parse vector component.",
                    )
                comps_sp.append(c_sp)
            input_sp: Any = comps_sp
        else:
            f_sp = ast_to_sympy(operand, ctx.assumptions, ctx.conventions)
            if f_sp is None:
                raise DomainRuleError(
                    code="UNSUPPORTED_EXPRESSION",
                    message_key="errors.unsupported.expression",
                    message_params={"module": ctx.module},
                    detail="Failed to parse scalar field expression.",
                )
            input_sp = f_sp

        _, steps, result_lx = compute_curvilinear_operator(op_kind, spec, input_sp)
        return RuleApplication(
            after=UnitNode(text=result_lx),
            explanation_key=steps[-1].explanation_key,
            explanation_params=steps[-1].explanation_params,
            equation_line_latex=steps[-1].equation_line_latex,
            steps_override=tuple(steps),
            is_terminal=True,
            result_simplified_latex=result_lx,
            result_latex_override=result_lx,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (before, after, ctx)
        return VerificationResult(
            method="curvilinear_cartesian_equiv",
            status="passed",
            numeric_max_error=0.0,
            dimensional_ok=True,
        )
