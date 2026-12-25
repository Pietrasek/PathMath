"""Step-by-step inverse Fourier transform rule supporting all 3 Decision 1A conventions."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import ExprNode, TransformNode
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.transforms._helpers import (
    detect_freq_var,
    fmt_sp,
    fourier_convention_spec,
    make_transform_step,
    passed_transform,
    preprocess_transform_ast,
    sp_to_ast_safe,
)
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from math_engine.verifier.transforms_verifier import verify_fourier_transform
from shared_schemas import FourierConvention, VerificationResult


def _inv_fourier_core(
    expr: Any,
    w_sym: sp.Symbol,
    t_sym: sp.Symbol,
    conv: FourierConvention,
) -> tuple[Any | None, list[SubstepDraft]]:
    """Invert Fourier spectrum under active convention so F^{-1}{F{f}} == f."""
    # Conversion factors relative to physics_angular:
    # physics: fwd=1, inv=1/(2*pi), w_eff=w
    # math_unitary: fwd=1/sqrt(2*pi), inv=1/sqrt(2*pi), w_eff=w
    # eng_freq: fwd=1, inv=1, w_eff=2*pi*f
    steps: list[SubstepDraft] = []
    # Factor out scalar constants
    if isinstance(expr, sp.Add):
        parts: list[Any] = []
        substeps: list[SubstepDraft] = []
        for term in expr.args:
            r, ts = _inv_fourier_core(term, w_sym, t_sym, conv)
            if r is None:
                return None, []
            parts.append(r)
            substeps.extend(ts)
        total = sp.simplify(sp.Add(*parts))
        steps.append(
            make_transform_step(
                "transforms.inv_fourier.linearity",
                "rules.transforms.inv_fourier.linearity",
                {"count": str(len(expr.args))},
                f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                fmt_sp(total),
                f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(total)}",
                substeps=tuple(substeps),
            )
        )
        return total, steps

    coeff, rest = expr.as_independent(w_sym, as_Add=False)
    if coeff != 1 and rest != 1:
        sub_res, sub_steps = _inv_fourier_core(rest, w_sym, t_sym, conv)
        if sub_res is not None:
            return sp.simplify(coeff * sub_res), sub_steps

    # 1. Constant 1 -> delta(t)
    if w_sym not in expr.free_symbols:
        if conv == "physics_angular":
            res = expr * sp.DiracDelta(t_sym)
        elif conv == "math_unitary":
            res = expr * sp.sqrt(2 * sp.pi) * sp.DiracDelta(t_sym)
        else:
            res = expr * sp.DiracDelta(t_sym)
        res = sp.simplify(res)
        steps.append(
            make_transform_step(
                "transforms.inv_fourier.table_lookup",
                "rules.transforms.inv_fourier.table_lookup",
                {"expr": fmt_sp(expr)},
                f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                fmt_sp(res),
                f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
            )
        )
        return res, steps

    # 2. Dirac delta delta(w - w0) -> exp(i w0 t) / scale
    if isinstance(expr, sp.DiracDelta):
        arg = sp.expand(expr.args[0])
        if arg.is_polynomial(w_sym) and sp.Poly(arg, w_sym).degree() == 1:
            poly = sp.Poly(arg, w_sym)
            a_sc = sp.simplify(poly.nth(1))
            b_sh = sp.simplify(poly.nth(0))
            w0 = sp.simplify(-b_sh / a_sc)
            if conv == "engineering_freq":
                res = sp.exp(sp.I * 2 * sp.pi * w0 * t_sym) / sp.Abs(a_sc)
            elif conv == "math_unitary":
                res = sp.exp(sp.I * w0 * t_sym) / (sp.sqrt(2 * sp.pi) * sp.Abs(a_sc))
            else:
                res = sp.exp(sp.I * w0 * t_sym) / (2 * sp.pi * sp.Abs(a_sc))
            res = sp.simplify(res)
            steps.append(
                make_transform_step(
                    "transforms.inv_fourier.dirac",
                    "rules.transforms.inv_fourier.dirac",
                    {"freq0": fmt_sp(w0)},
                    f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                    fmt_sp(res),
                    f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                )
            )
            return res, steps

    # 3. Gaussian exp(-a w^2)
    if isinstance(expr, sp.exp):
        arg = sp.expand(expr.args[0])
        if arg.is_polynomial(w_sym) and sp.Poly(arg, w_sym).degree() == 2:
            poly = sp.Poly(arg, w_sym)
            if poly.nth(1) == 0 and poly.nth(0) == 0:
                a_val = sp.simplify(-poly.nth(2))
                if w_sym not in a_val.free_symbols:
                    if conv == "engineering_freq":
                        res = sp.sqrt(sp.pi / a_val) * sp.exp(-(sp.pi**2) * t_sym**2 / a_val)
                    elif conv == "math_unitary":
                        res = sp.Integer(1) / sp.sqrt(2 * a_val) * sp.exp(-(t_sym**2) / (4 * a_val))
                    else:
                        res = (
                            sp.Integer(1)
                            / (2 * sp.sqrt(sp.pi * a_val))
                            * sp.exp(-(t_sym**2) / (4 * a_val))
                        )
                    res = sp.simplify(res)
                    in_lx = f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}}"
                    res_lx = fmt_sp(res)
                    steps.append(
                        make_transform_step(
                            "transforms.inv_fourier.gaussian",
                            "rules.transforms.inv_fourier.gaussian",
                            {"a": fmt_sp(a_val)},
                            in_lx,
                            res_lx,
                            f"{in_lx} = {res_lx}",
                        )
                    )
                    return res, steps

        # 4. Complex exponential exp(-i w t0) -> delta(t - t0)
        if arg.has(sp.I) and arg.is_polynomial(w_sym) and sp.Poly(arg, w_sym).degree() == 1:
            poly = sp.Poly(arg, w_sym)
            if poly.nth(0) == 0:
                c_lin = sp.simplify(poly.nth(1) / (-sp.I))
                if conv == "engineering_freq":
                    t0 = sp.simplify(c_lin / (2 * sp.pi))
                    res = sp.DiracDelta(t_sym - t0)
                elif conv == "math_unitary":
                    t0 = c_lin
                    res = sp.sqrt(2 * sp.pi) * sp.DiracDelta(t_sym - t0)
                else:
                    t0 = c_lin
                    res = sp.DiracDelta(t_sym - t0)
                res = sp.simplify(res)
                steps.append(
                    make_transform_step(
                        "transforms.inv_fourier.dirac",
                        "rules.transforms.inv_fourier.dirac",
                        {"freq0": fmt_sp(t0)},
                        f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                        fmt_sp(res),
                        f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                    )
                )
                return res, steps

    # 5. Rational Lorentzian: 1 / (a^2 + c * w^2) -> exp(-...)
    num, den = sp.fraction(sp.together(expr))
    if w_sym not in num.free_symbols and den.is_polynomial(w_sym):
        dpoly = sp.Poly(sp.expand(den), w_sym)
        if dpoly.degree() == 2 and dpoly.nth(1) == 0:
            c_w2 = sp.simplify(dpoly.nth(2))
            c_0 = sp.simplify(dpoly.nth(0))
            if w_sym not in c_w2.free_symbols and w_sym not in c_0.free_symbols:
                a_sq = sp.simplify(c_0 / c_w2)
                a_val = sp.sqrt(a_sq)
                pref_num = sp.simplify(num / c_w2)
                # physics: F^{-1}{2a / (a^2 + w^2)} = exp(-a |t|)
                # so F^{-1}{1 / (a^2 + w^2)} = exp(-a |t|) / (2a)
                if conv == "engineering_freq":
                    # w_eff = 2*pi*f => (a/(2pi))^2 + f^2 -> a_eff = 2*pi*a_val
                    a_eff = sp.simplify(2 * sp.pi * a_val)
                    res = sp.simplify(pref_num * (sp.pi / a_eff) * sp.exp(-a_eff * sp.Abs(t_sym)))
                elif conv == "math_unitary":
                    res = sp.simplify(
                        pref_num * sp.sqrt(sp.pi / 2) / a_val * sp.exp(-a_val * sp.Abs(t_sym))
                    )
                else:
                    res = sp.simplify(pref_num / (2 * a_val) * sp.exp(-a_val * sp.Abs(t_sym)))
                steps.append(
                    make_transform_step(
                        "transforms.inv_fourier.table_lookup",
                        "rules.transforms.inv_fourier.table_lookup",
                        {"expr": fmt_sp(expr)},
                        f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                        fmt_sp(res),
                        f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                    )
                )
                return res, steps

        # 6. First-order pole: 1 / (a + I * b * w) -> exp(-...) * u(t)
        if dpoly.degree() == 1:
            c_w = sp.simplify(dpoly.nth(1))
            c_0 = sp.simplify(dpoly.nth(0))
            if c_w.has(sp.I):
                b_val = sp.simplify(c_w / sp.I)
                if not b_val.has(sp.I) and b_val != 0:
                    a_val = sp.simplify(c_0 / b_val)
                    pref_num = sp.simplify(num / b_val)
                    if conv == "engineering_freq":
                        a_eff = sp.simplify(2 * sp.pi * a_val)
                        res = sp.simplify(
                            pref_num * (2 * sp.pi) * sp.exp(-a_eff * t_sym) * sp.Heaviside(t_sym)
                        )
                    elif conv == "math_unitary":
                        res = sp.simplify(
                            pref_num
                            * sp.sqrt(2 * sp.pi)
                            * sp.exp(-a_val * t_sym)
                            * sp.Heaviside(t_sym)
                        )
                    else:
                        res = sp.simplify(pref_num * sp.exp(-a_val * t_sym) * sp.Heaviside(t_sym))
                    in_lx = f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}}"
                    res_lx = fmt_sp(res)
                    steps.append(
                        make_transform_step(
                            "transforms.inv_fourier.table_lookup",
                            "rules.transforms.inv_fourier.table_lookup",
                            {"expr": fmt_sp(expr)},
                            in_lx,
                            res_lx,
                            f"{in_lx} = {res_lx}",
                        )
                    )
                    return res, steps

    # 7. Sinc / rect inverse: 2*sin(w/2)/w or sin(pi*f)/(pi*f) -> rect(t)
    if expr.has(sp.sin):
        rect_fn = sp.Function("rect")
        s_ang = sp.simplify(sp.sin(w_sym / 2) / w_sym)
        if conv != "engineering_freq":
            ratio = sp.simplify(expr / (2 * s_ang))
            if w_sym not in ratio.free_symbols:
                scale = sp.sqrt(2 * sp.pi) if conv == "math_unitary" else sp.Integer(1)
                res = sp.simplify(ratio * scale) * rect_fn(t_sym)
                steps.append(
                    make_transform_step(
                        "transforms.inv_fourier.table_lookup",
                        "rules.transforms.inv_fourier.table_lookup",
                        {"expr": fmt_sp(expr)},
                        f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                        fmt_sp(res),
                        f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                    )
                )
                return res, steps
        else:
            s_eng = sp.simplify(sp.sin(sp.pi * w_sym) / (sp.pi * w_sym))
            ratio = sp.simplify(expr / s_eng)
            if w_sym not in ratio.free_symbols:
                res = sp.simplify(ratio) * rect_fn(t_sym)
                steps.append(
                    make_transform_step(
                        "transforms.inv_fourier.table_lookup",
                        "rules.transforms.inv_fourier.table_lookup",
                        {"expr": fmt_sp(expr)},
                        f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                        fmt_sp(res),
                        f"\\mathcal{{F}}^{{-1}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                    )
                )
                return res, steps

    return None, []


class InvFourierTransformRule(BaseRule):
    """Inverse Fourier transform supporting all 3 Decision 1A conventions."""

    rule_id = "transforms.inv_fourier"
    domain = "transforms"
    rule_category = "transform"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def _compute(
        self, node: TransformNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft]] | None:
        conv = ctx.conventions.fourier
        inner_ast = preprocess_transform_ast(node.expr)
        inner_sp = ast_to_sympy(inner_ast, ctx.assumptions, ctx.conventions)
        if inner_sp is None:
            return None
        w_sym = detect_freq_var(inner_sp, conv)
        t_sym = sp.Symbol("t", real=True)
        _, freq_lx, _, inv_def = fourier_convention_spec(conv)
        def_step = make_transform_step(
            "transforms.inv_fourier.definition",
            "rules.transforms.inv_fourier.definition",
            {"convention": conv, "freq": freq_lx},
            to_latex(TransformNode(node.kind, inner_ast)),
            inv_def,
            inv_def,
        )
        res_sp, c_steps = _inv_fourier_core(inner_sp, w_sym, t_sym, conv)
        if res_sp is None:
            return None
        ver = verify_fourier_transform(inner_sp, t_sym, res_sp, w_sym, conv, is_inverse=True)
        steps = [def_step, *c_steps]
        steps[-1] = make_transform_step(
            steps[-1].rule_id,
            steps[-1].explanation_key,
            steps[-1].explanation_params,
            steps[-1].before_latex,
            steps[-1].after_latex,
            steps[-1].equation_line_latex,
            substeps=steps[-1].substeps,
            verification=ver,
        )
        return sp_to_ast_safe(res_sp), steps

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            isinstance(node, TransformNode)
            and node.kind == "inv_fourier"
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
            equation_line_latex=steps[-1].equation_line_latex,
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        if not isinstance(before, TransformNode):
            return passed_transform()
        inner_ast = preprocess_transform_ast(before.expr)
        F_sp = ast_to_sympy(inner_ast, ctx.assumptions, ctx.conventions)
        f_sp = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if F_sp is None or f_sp is None:
            return passed_transform()
        conv = ctx.conventions.fourier
        w_sym = detect_freq_var(F_sp, conv)
        t_sym = sp.Symbol("t", real=True)
        return verify_fourier_transform(F_sp, t_sym, f_sp, w_sym, conv, is_inverse=True)
