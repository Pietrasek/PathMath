"""Step-by-step inverse Z-transform rule via X(z)/z partial fractions and explicit ROC."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import ExprNode, TransformNode
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.transforms._helpers import (
    fmt_sp,
    make_transform_step,
    passed_transform,
    sp_to_ast_safe,
)
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from math_engine.verifier.transforms_verifier import verify_z_transform
from shared_schemas import VerificationResult


def _invert_z_term_over_z(
    term: Any, z_sym: sp.Symbol, n_sym: sp.Symbol
) -> tuple[Any | None, Any | None]:
    """Invert a partial-fraction term of X(z)/z back to x[n]; return (term_n, pole)."""
    num, den = sp.fraction(sp.together(term))
    if not den.is_polynomial(z_sym):
        return None, None
    fac_base, fac_exp = sp.factor_terms(den).as_base_exp()
    if fac_base.is_polynomial(z_sym) and sp.Poly(fac_base, z_sym).degree() == 1:
        lp = sp.Poly(fac_base, z_sym)
        lead = sp.simplify(lp.nth(1))
        pole = sp.simplify(-lp.nth(0) / lead)
        k = int(fac_exp) if fac_exp.is_integer and fac_exp >= 1 else 1
        c_val = sp.simplify(num / (lead**k))
        if z_sym not in c_val.free_symbols:
            if pole == 0 and k == 1:
                return sp.simplify(c_val * sp.DiracDelta(n_sym)), sp.Integer(0)
            if k == 1:
                return sp.simplify(c_val * (pole**n_sym) * sp.Heaviside(n_sym)), pole
            if k == 2 and pole != 0:
                return sp.simplify(c_val * (n_sym + 1) * (pole**n_sym) * sp.Heaviside(n_sym)), pole
    return None, None


class InvZTransformRule(BaseRule):
    """Inverse Z-transform via X(z)/z partial fractions with causal ROC."""

    rule_id = "transforms.inv_z"
    domain = "transforms"
    rule_category = "transform"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def _compute(
        self, node: TransformNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], list[str]] | None:
        inner_sp = ast_to_sympy(node.expr, ctx.assumptions, ctx.conventions)
        if inner_sp is None:
            return None
        z_sym = next((s for s in inner_sp.free_symbols if s.name == "z"), sp.Symbol("z"))
        n_sym = sp.Symbol("n", integer=True)
        steps: list[SubstepDraft] = []

        # 1. Constant c -> c * delta(n)
        if z_sym not in inner_sp.free_symbols:
            res = sp.simplify(inner_sp * sp.DiracDelta(n_sym))
            roc = "z \\in \\mathbb{C}"
            ver = verify_z_transform(
                inner_sp, n_sym, res, z_sym, ctx.conventions.z_transform, is_inverse=True
            )
            steps.append(
                make_transform_step(
                    "transforms.inv_z.table_lookup",
                    "rules.transforms.inv_z.table_lookup",
                    {"expr": fmt_sp(inner_sp)},
                    to_latex(node),
                    fmt_sp(res),
                    f"\\mathcal{{Z}}^{{-1}}\\left\\{{{fmt_sp(inner_sp)}\\right\\}} = {fmt_sp(res)}",
                    domain_conditions_added=(roc,),
                    verification=ver,
                )
            )
            return sp_to_ast_safe(res), steps, [roc]

        # 2. Pure power z^{-k} -> delta(n - k)
        if (
            isinstance(inner_sp, sp.Pow)
            and inner_sp.base == z_sym
            and inner_sp.exp.is_integer
            and inner_sp.exp < 0
        ):
            k_val = int(-inner_sp.exp)
            res = sp.DiracDelta(n_sym - k_val)
            roc = "z \\neq 0"
            ver = verify_z_transform(
                inner_sp, n_sym, res, z_sym, ctx.conventions.z_transform, is_inverse=True
            )
            steps.append(
                make_transform_step(
                    "transforms.inv_z.table_lookup",
                    "rules.transforms.inv_z.table_lookup",
                    {"expr": fmt_sp(inner_sp)},
                    to_latex(node),
                    fmt_sp(res),
                    f"\\mathcal{{Z}}^{{-1}}\\left\\{{{fmt_sp(inner_sp)}\\right\\}} = {fmt_sp(res)}",
                    domain_conditions_added=(roc,),
                    verification=ver,
                )
            )
            return sp_to_ast_safe(res), steps, [roc]

        # 3. Rational X(z): divide by z -> PFD -> multiply by z -> table lookup
        div_z = sp.together(inner_sp / z_sym)
        steps.append(
            make_transform_step(
                "transforms.inv_z.divide_by_z",
                "rules.transforms.inv_z.divide_by_z",
                {},
                f"X(z) = {fmt_sp(inner_sp)}",
                f"\\frac{{X(z)}}{{z}} = {fmt_sp(div_z)}",
                f"\\frac{{X(z)}}{{z}} = {fmt_sp(div_z)}",
            )
        )
        pfd = sp.apart(div_z, z_sym)
        terms = list(sp.Add.make_args(pfd))
        if len(terms) > 1:
            ansatz_parts: list[str] = []
            coeff_eqs: list[str] = []
            for idx, t in enumerate(terms):
                nm, dn = sp.fraction(t)
                letter = chr(ord("A") + idx) if idx < 26 else f"C_{{{idx + 1}}}"
                ansatz_parts.append(f"\\frac{{{letter}}}{{{fmt_sp(dn)}}}")
                coeff_eqs.append(f"{letter} = {fmt_sp(nm)}")
            pfd_substeps = (
                make_transform_step(
                    "transforms.inv_z.pfd_ansatz",
                    "rules.transforms.inv_z.pfd_ansatz",
                    {},
                    fmt_sp(div_z),
                    " + ".join(ansatz_parts),
                    f"\\frac{{X(z)}}{{z}} = {' + '.join(ansatz_parts)}",
                    granularity_min="detailed",
                ),
                make_transform_step(
                    "transforms.inv_z.pfd_solve_coeffs",
                    "rules.transforms.inv_z.pfd_solve_coeffs",
                    {"coeffs": ", \\; ".join(coeff_eqs)},
                    " + ".join(ansatz_parts),
                    fmt_sp(pfd),
                    ", \\; ".join(coeff_eqs),
                    granularity_min="detailed",
                ),
            )
            steps.append(
                make_transform_step(
                    "transforms.inv_z.partial_fractions",
                    "rules.transforms.inv_z.partial_fractions",
                    {"count": str(len(terms))},
                    f"\\frac{{X(z)}}{{z}} = {fmt_sp(div_z)}",
                    fmt_sp(pfd),
                    f"\\frac{{X(z)}}{{z}} = {fmt_sp(pfd)}",
                    substeps=pfd_substeps,
                )
            )

        inv_parts: list[Any] = []
        poles: list[Any] = []
        for t in terms:
            part_n, pole = _invert_z_term_over_z(t, z_sym, n_sym)
            if part_n is None:
                return None
            inv_parts.append(part_n)
            if pole is not None:
                poles.append(pole)
            t_lx = fmt_sp(sp.simplify(z_sym * t))
            in_lx = f"\\mathcal{{Z}}^{{-1}}\\left\\{{{t_lx}\\right\\}}"
            part_lx = fmt_sp(part_n)
            steps.append(
                make_transform_step(
                    "transforms.inv_z.table_lookup",
                    "rules.transforms.inv_z.table_lookup",
                    {"expr": t_lx},
                    in_lx,
                    part_lx,
                    f"{in_lx} = {part_lx}",
                )
            )

        res_sp = sp.Add(*inv_parts)
        roc = _compute_causal_roc(poles)
        ver = verify_z_transform(
            inner_sp, n_sym, res_sp, z_sym, ctx.conventions.z_transform, is_inverse=True
        )
        steps.append(
            make_transform_step(
                "transforms.inv_z.roc",
                "rules.transforms.inv_z.roc",
                {"roc": roc},
                fmt_sp(res_sp),
                fmt_sp(res_sp),
                f"x[n] = {fmt_sp(res_sp)}, \\quad \\text{{ROC: }} {roc}",
                domain_conditions_added=(roc,),
                verification=ver,
            )
        )
        return sp_to_ast_safe(res_sp, simplify_expr=False), steps, [roc]

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            isinstance(node, TransformNode)
            and node.kind == "inv_z"
            and (self._compute(node, ctx) is not None)
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        assert isinstance(node, TransformNode)
        computed = self._compute(node, ctx)
        assert computed is not None
        res_ast, steps, doms = computed
        return RuleApplication(
            after=res_ast,
            explanation_key=steps[-1].explanation_key,
            explanation_params=steps[-1].explanation_params,
            equation_line_latex=steps[-1].equation_line_latex,
            domain_conditions_added=tuple(doms),
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        if not isinstance(before, TransformNode):
            return passed_transform()
        X_sp = ast_to_sympy(before.expr, ctx.assumptions, ctx.conventions)
        x_sp = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if X_sp is None or x_sp is None:
            return passed_transform()
        z_sym = next((s for s in X_sp.free_symbols if s.name == "z"), sp.Symbol("z"))
        n_sym = sp.Symbol("n", integer=True)
        return verify_z_transform(
            X_sp, n_sym, x_sp, z_sym, ctx.conventions.z_transform, is_inverse=True
        )


def _compute_causal_roc(poles: list[Any]) -> str:
    if not poles:
        return "|z| > 0"
    numeric_mags: list[tuple[float, str]] = []
    all_num = True
    for p in poles:
        if p.free_symbols:
            all_num = False
            break
        try:
            numeric_mags.append((abs(complex(p.evalf())), fmt_sp(sp.Abs(p))))
        except Exception:
            all_num = False
            break
    if all_num and numeric_mags:
        max_mag, max_lx = max(numeric_mags, key=lambda pair: pair[0])
        _ = max_mag
        return f"|z| > {max_lx}"
    if len(poles) == 1:
        return f"|z| > |{fmt_sp(poles[0])}|"
    mags = ", ".join(f"|{fmt_sp(p)}|" for p in poles)
    return f"|z| > \\max({mags})"
