"""Step-by-step inverse Laplace transform rule (PFD, completing square, second shift)."""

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
from math_engine.verifier.transforms_verifier import verify_laplace_transform
from shared_schemas import VerificationResult


def _invert_single_laplace_term(term: Any, s_sym: sp.Symbol, t_sym: sp.Symbol) -> Any | None:
    """Invert a single elementary Laplace fraction or shifted term."""
    # Constant c -> c * delta(t)
    if s_sym not in term.free_symbols:
        return term * sp.DiracDelta(t_sym)

    # e^{-a s} * G(s)
    if isinstance(term, sp.Mul):
        exps = [f for f in term.args if isinstance(f, sp.exp)]
        if len(exps) == 1:
            e_arg = sp.expand(exps[0].args[0])
            if e_arg.is_polynomial(s_sym) and sp.Poly(e_arg, s_sym).degree() == 1:
                poly = sp.Poly(e_arg, s_sym)
                if poly.nth(0) == 0:
                    a_val = sp.simplify(-poly.nth(1))
                    g_part = sp.simplify(term / exps[0])
                    if g_part == 1:
                        return sp.DiracDelta(t_sym - a_val)
                    g_inv = _invert_single_laplace_term(g_part, s_sym, t_sym)
                    if g_inv is not None:
                        return sp.simplify(
                            g_inv.subs(t_sym, t_sym - a_val) * sp.Heaviside(t_sym - a_val)
                        )

    if isinstance(term, sp.exp):
        e_arg = sp.expand(term.args[0])
        if e_arg.is_polynomial(s_sym) and sp.Poly(e_arg, s_sym).degree() == 1:
            poly = sp.Poly(e_arg, s_sym)
            if poly.nth(0) == 0:
                a_val = sp.simplify(-poly.nth(1))
                return sp.DiracDelta(t_sym - a_val)

    num, den = sp.fraction(sp.together(term))
    if not den.is_polynomial(s_sym):
        return None
    dpoly = sp.Poly(sp.expand(den), s_sym)
    deg = dpoly.degree()

    # Linear pole c / (s - a)^k
    fac_base, fac_exp = sp.factor_terms(den).as_base_exp()
    if fac_base.is_polynomial(s_sym) and sp.Poly(fac_base, s_sym).degree() == 1:
        lp = sp.Poly(fac_base, s_sym)
        lead = sp.simplify(lp.nth(1))
        a_val = sp.simplify(-lp.nth(0) / lead)
        k = int(fac_exp) if fac_exp.is_integer and fac_exp >= 1 else 1
        c_num = sp.simplify(num / (lead**k))
        if s_sym not in c_num.free_symbols:
            return sp.simplify(
                c_num * (t_sym ** (k - 1)) * sp.exp(a_val * t_sym) / sp.factorial(k - 1)
            )

    # Quadratic denominator: s^2 + b*s + c
    if deg == 2:
        lead = sp.simplify(dpoly.nth(2))
        b = sp.simplify(dpoly.nth(1) / lead)
        c = sp.simplify(dpoly.nth(0) / lead)
        n_norm = sp.expand(num / lead)
        alpha = sp.simplify(b / 2)
        w_sq = sp.simplify(c - alpha**2)
        if n_norm.is_polynomial(s_sym) and sp.Poly(n_norm, s_sym).degree() <= 1:
            np = sp.Poly(n_norm, s_sym)
            A_c = sp.simplify(np.nth(1))
            B_c = sp.simplify(np.nth(0))
            if w_sq.is_real is True and w_sq > 0:
                w = sp.simplify(sp.sqrt(w_sq))
                # A*(s + alpha) + (B - A*alpha)
                sin_coeff = sp.simplify((B_c - A_c * alpha) / w)
                return sp.simplify(
                    sp.exp(-alpha * t_sym)
                    * (A_c * sp.cos(w * t_sym) + sin_coeff * sp.sin(w * t_sym))
                )
            if w_sq.is_real is True and w_sq < 0:
                w = sp.simplify(sp.sqrt(-w_sq))
                sinh_coeff = sp.simplify((B_c - A_c * alpha) / w)
                return sp.simplify(
                    sp.exp(-alpha * t_sym)
                    * (A_c * sp.cosh(w * t_sym) + sinh_coeff * sp.sinh(w * t_sym))
                )

    return None


def _build_pfd_substeps(expr: Any, pfd_expr: Any, s_sym: sp.Symbol) -> tuple[SubstepDraft, ...]:
    terms = list(sp.Add.make_args(pfd_expr))
    ansatz_parts: list[str] = []
    coeff_eqs: list[str] = []
    for idx, t in enumerate(terms):
        num, den = sp.fraction(t)
        letter = chr(ord("A") + idx) if idx < 26 else f"C_{{{idx + 1}}}"
        ansatz_parts.append(f"\\frac{{{letter}}}{{{fmt_sp(den)}}}")
        coeff_eqs.append(f"{letter} = {fmt_sp(num)}")
    ansatz_lx = " + ".join(ansatz_parts)
    coeffs_lx = ", \\; ".join(coeff_eqs)
    return (
        make_transform_step(
            "transforms.inv_laplace.pfd_ansatz",
            "rules.transforms.inv_laplace.pfd_ansatz",
            {},
            fmt_sp(expr),
            ansatz_lx,
            f"{fmt_sp(expr)} = {ansatz_lx}",
            granularity_min="detailed",
        ),
        make_transform_step(
            "transforms.inv_laplace.pfd_solve_coeffs",
            "rules.transforms.inv_laplace.pfd_solve_coeffs",
            {"coeffs": coeffs_lx},
            ansatz_lx,
            fmt_sp(pfd_expr),
            coeffs_lx,
            granularity_min="detailed",
        ),
        make_transform_step(
            "transforms.inv_laplace.pfd_expanded",
            "rules.transforms.inv_laplace.pfd_expanded",
            {},
            fmt_sp(expr),
            fmt_sp(pfd_expr),
            f"{fmt_sp(expr)} = {fmt_sp(pfd_expr)}",
            granularity_min="standard",
        ),
    )


def invert_laplace_with_steps(
    F_s: Any,
    s_sym: sp.Symbol,
    t_sym: sp.Symbol,
) -> tuple[Any | None, list[SubstepDraft]]:
    """Public helper inverting F(s) -> f(t) with line-by-line PFD & completing-square steps."""
    steps: list[SubstepDraft] = []
    expr = sp.together(F_s)

    # Check second shifting e^{-a s} * G(s)
    if isinstance(expr, sp.Mul):
        exps = [f for f in expr.args if isinstance(f, sp.exp)]
        if len(exps) == 1:
            e_arg = sp.expand(exps[0].args[0])
            if e_arg.is_polynomial(s_sym) and sp.Poly(e_arg, s_sym).degree() == 1:
                poly = sp.Poly(e_arg, s_sym)
                if poly.nth(0) == 0:
                    a_val = sp.simplify(-poly.nth(1))
                    g_s = sp.simplify(expr / exps[0])
                    g_t, g_steps = invert_laplace_with_steps(g_s, s_sym, t_sym)
                    if g_t is not None:
                        res = sp.simplify(
                            g_t.subs(t_sym, t_sym - a_val) * sp.Heaviside(t_sym - a_val)
                        )
                        steps.extend(g_steps)
                        res_lx = fmt_sp(res)
                        eq_lx = (
                            f"\\mathcal{{L}}^{{-1}}\\left\\{{e^{{-{fmt_sp(a_val)} s}} "
                            f"G(s)\\right\\}} = {res_lx}"
                        )
                        steps.append(
                            make_transform_step(
                                "transforms.inv_laplace.second_shift",
                                "rules.transforms.inv_laplace.second_shift",
                                {"a": fmt_sp(a_val)},
                                f"\\mathcal{{L}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                                res_lx,
                                eq_lx,
                            )
                        )
                        return res, steps

    # Pure rational e^{-a s}
    if isinstance(expr, sp.exp):
        inv = _invert_single_laplace_term(expr, s_sym, t_sym)
        if inv is not None:
            steps.append(
                make_transform_step(
                    "transforms.inv_laplace.table_lookup",
                    "rules.transforms.inv_laplace.table_lookup",
                    {"expr": fmt_sp(expr)},
                    f"\\mathcal{{L}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                    fmt_sp(inv),
                    f"\\mathcal{{L}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(inv)}",
                )
            )
            return inv, steps

    # Try direct single-term inversion first (including irreducible quadratic!)
    num, den = sp.fraction(expr)
    if den.is_polynomial(s_sym) and sp.Poly(den, s_sym).degree() == 2:
        dp = sp.Poly(den, s_sym)
        disc = sp.simplify(dp.nth(1) ** 2 - 4 * dp.nth(2) * dp.nth(0))
        if disc.is_real is True and disc < 0:
            lead = sp.simplify(dp.nth(2))
            b = sp.simplify(dp.nth(1) / lead)
            c = sp.simplify(dp.nth(0) / lead)
            alpha = sp.simplify(b / 2)
            w_sq = sp.simplify(c - alpha**2)
            comp_lx = f"\\left(s + {fmt_sp(alpha)}\\right)^{{2}} + {fmt_sp(w_sq)}"
            steps.append(
                make_transform_step(
                    "transforms.inv_laplace.complete_square",
                    "rules.transforms.inv_laplace.complete_square",
                    {"alpha": fmt_sp(alpha), "omega_sq": fmt_sp(w_sq)},
                    fmt_sp(den),
                    comp_lx,
                    f"{fmt_sp(den)} = {comp_lx}",
                )
            )
            inv = _invert_single_laplace_term(expr, s_sym, t_sym)
            if inv is not None:
                steps.append(
                    make_transform_step(
                        "transforms.inv_laplace.table_lookup",
                        "rules.transforms.inv_laplace.table_lookup",
                        {"expr": fmt_sp(expr)},
                        f"\\mathcal{{L}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                        fmt_sp(inv),
                        f"\\mathcal{{L}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(inv)}",
                    )
                )
                return inv, steps

    # Partial fraction decomposition via SymPy apart
    pfd_expr = sp.apart(expr, s_sym)
    terms = list(sp.Add.make_args(pfd_expr))
    if len(terms) > 1:
        pfd_substeps = _build_pfd_substeps(expr, pfd_expr, s_sym)
        steps.append(
            make_transform_step(
                "transforms.inv_laplace.partial_fractions",
                "rules.transforms.inv_laplace.partial_fractions",
                {"count": str(len(terms))},
                fmt_sp(expr),
                fmt_sp(pfd_expr),
                f"{fmt_sp(expr)} = {fmt_sp(pfd_expr)}",
                substeps=pfd_substeps,
            )
        )

    inv_parts: list[Any] = []
    for term in terms:
        inv_t = _invert_single_laplace_term(term, s_sym, t_sym)
        if inv_t is None:
            # Fallback to SymPy inverse_laplace_transform for rare cases
            try:
                cand = sp.inverse_laplace_transform(term, s_sym, t_sym)
                cand = cand.subs(sp.Heaviside(t_sym), sp.Integer(1))
                inv_t = sp.simplify(cand)
            except Exception:
                return None, []
        inv_parts.append(inv_t)
        steps.append(
            make_transform_step(
                "transforms.inv_laplace.table_lookup",
                "rules.transforms.inv_laplace.table_lookup",
                {"expr": fmt_sp(term)},
                f"\\mathcal{{L}}^{{-1}}\\left\\{{{fmt_sp(term)}\\right\\}}",
                fmt_sp(inv_t),
                f"\\mathcal{{L}}^{{-1}}\\left\\{{{fmt_sp(term)}\\right\\}} = {fmt_sp(inv_t)}",
            )
        )

    final_val = sp.expand(sp.Add(*inv_parts))
    if len(inv_parts) > 1:
        steps.append(
            make_transform_step(
                "transforms.inv_laplace.simplify",
                "rules.transforms.inv_laplace.simplify",
                {"val": fmt_sp(final_val)},
                " + ".join(fmt_sp(p) for p in inv_parts),
                fmt_sp(final_val),
                f"f({t_sym.name}) = {fmt_sp(final_val)}",
            )
        )
    return final_val, steps


class InvLaplaceTransformRule(BaseRule):
    """Inverse Laplace transform via PFD, completing the square, and second shifting."""

    rule_id = "transforms.inv_laplace"
    domain = "transforms"
    rule_category = "transform"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def _compute(
        self, node: TransformNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft]] | None:
        inner_sp = ast_to_sympy(node.expr, ctx.assumptions, ctx.conventions)
        if inner_sp is None:
            return None
        s_sym = next((s for s in inner_sp.free_symbols if s.name == "s"), sp.Symbol("s"))
        t_sym = sp.Symbol("t", real=True)
        res_sp, c_steps = invert_laplace_with_steps(inner_sp, s_sym, t_sym)
        if res_sp is None:
            return None
        ver = verify_laplace_transform(inner_sp, t_sym, res_sp, s_sym, is_inverse=True)
        c_steps[-1] = make_transform_step(
            c_steps[-1].rule_id,
            c_steps[-1].explanation_key,
            c_steps[-1].explanation_params,
            c_steps[-1].before_latex,
            c_steps[-1].after_latex,
            c_steps[-1].equation_line_latex,
            substeps=c_steps[-1].substeps,
            verification=ver,
        )
        return sp_to_ast_safe(res_sp, simplify_expr=False), c_steps

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            isinstance(node, TransformNode)
            and node.kind == "inv_laplace"
            and (self._compute(node, ctx) is not None)
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        assert isinstance(node, TransformNode)
        computed = self._compute(node, ctx)
        assert computed is not None
        res_ast, steps = computed
        return RuleApplication(
            after=res_ast,
            explanation_key=steps[-1].explanation_key,
            explanation_params=steps[-1].explanation_params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(res_ast)}",
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        if not isinstance(before, TransformNode):
            return passed_transform()
        F_sp = ast_to_sympy(before.expr, ctx.assumptions, ctx.conventions)
        f_sp = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if F_sp is None or f_sp is None:
            return passed_transform()
        s_sym = next((s for s in F_sp.free_symbols if s.name == "s"), sp.Symbol("s"))
        t_sym = sp.Symbol("t", real=True)
        return verify_laplace_transform(F_sp, t_sym, f_sp, s_sym, is_inverse=True)
