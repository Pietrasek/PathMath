"""Step-by-step Fourier transform rule supporting all 3 Decision 1A conventions."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    DerivativeNode,
    ExprNode,
    FuncCallNode,
    TransformNode,
)
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.transforms._helpers import (
    detect_time_var,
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


def _eval_fourier_core(
    expr: Any,
    t_sym: sp.Symbol,
    freq_sym: sp.Symbol,
    conv: FourierConvention,
) -> tuple[Any | None, list[SubstepDraft], list[str]]:
    """Evaluate Fourier transform under active convention; return (result, steps, domains)."""
    # Effective angular frequency omega_eff = 2*pi*f for engineering_freq
    omega_eff = (2 * sp.pi * freq_sym) if conv == "engineering_freq" else freq_sym
    unitary_pref = sp.Integer(1) / sp.sqrt(2 * sp.pi) if conv == "math_unitary" else sp.Integer(1)
    scale_note = conv in ("math_unitary", "engineering_freq")
    steps: list[SubstepDraft] = []
    domains: list[str] = []

    rect_fn = sp.Function("rect")

    # 1. Linearity for sums
    if isinstance(expr, sp.Add):
        parts: list[Any] = []
        substeps: list[SubstepDraft] = []
        for term in expr.args:
            res, t_steps, t_doms = _eval_fourier_core(term, t_sym, freq_sym, conv)
            if res is None:
                return None, [], []
            parts.append(res)
            substeps.extend(t_steps)
            domains.extend(t_doms)
        total = sp.simplify(sp.Add(*parts))
        steps.append(
            make_transform_step(
                "transforms.fourier.linearity",
                "rules.transforms.fourier.linearity",
                {"count": str(len(expr.args))},
                f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                fmt_sp(total),
                f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(total)}",
                substeps=tuple(substeps),
            )
        )
        return total, steps, domains

    # 2. Constant scaling c * g(t)
    coeff, rest = expr.as_independent(t_sym, as_Add=False)
    if coeff != 1 and rest != 1:
        sub_res, sub_steps, sub_doms = _eval_fourier_core(rest, t_sym, freq_sym, conv)
        if sub_res is not None:
            total = sp.simplify(coeff * sub_res)
            steps.extend(sub_steps)
            domains.extend(sub_doms)
            return total, steps, domains

    # 3. Constant signal c
    if t_sym not in expr.free_symbols:
        delta_term = 2 * sp.pi * sp.DiracDelta(omega_eff)
        if conv == "engineering_freq":
            delta_term = sp.DiracDelta(freq_sym)
        elif conv == "math_unitary":
            delta_term = sp.sqrt(2 * sp.pi) * sp.DiracDelta(freq_sym)
        res = sp.simplify(expr * delta_term)
        steps.append(
            make_transform_step(
                "transforms.fourier.constant",
                "rules.transforms.fourier.constant",
                {"c": fmt_sp(expr)},
                f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                fmt_sp(res),
                f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
            )
        )
        return res, steps, domains

    # 4. Dirac delta delta(t) or delta(t - t0)
    if isinstance(expr, sp.DiracDelta):
        arg = sp.expand(expr.args[0])
        if arg.is_polynomial(t_sym) and sp.Poly(arg, t_sym).degree() == 1:
            poly = sp.Poly(arg, t_sym)
            a_sc = sp.simplify(poly.nth(1))
            b_sh = sp.simplify(poly.nth(0))
            t0 = sp.simplify(-b_sh / a_sc)
            res = sp.simplify(unitary_pref * sp.exp(-sp.I * omega_eff * t0) / sp.Abs(a_sc))
            steps.append(
                make_transform_step(
                    "transforms.fourier.dirac",
                    "rules.transforms.fourier.dirac",
                    {"t0": fmt_sp(t0)},
                    f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                    fmt_sp(res),
                    f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                )
            )
            return res, steps, domains

    # 5. Gaussian exp(-a t^2)
    if isinstance(expr, sp.exp):
        arg = sp.expand(expr.args[0])
        if arg.is_polynomial(t_sym) and sp.Poly(arg, t_sym).degree() == 2:
            poly = sp.Poly(arg, t_sym)
            if poly.nth(1) == 0 and poly.nth(0) == 0:
                a_val = sp.simplify(-poly.nth(2))
                if t_sym not in a_val.free_symbols and (a_val.is_real is not True or a_val > 0):
                    # physics_angular: sqrt(pi/a) * exp(-w^2 / (4a))
                    w_ang = sp.Symbol("\\omega", real=True)
                    base_phys_res = sp.sqrt(sp.pi / a_val) * sp.exp(-(w_ang**2) / (4 * a_val))
                    phys_res = sp.sqrt(sp.pi / a_val) * sp.exp(-(omega_eff**2) / (4 * a_val))
                    res = sp.simplify(unitary_pref * phys_res)
                    dom = f"{fmt_sp(a_val)} > 0"
                    domains.append(dom)
                    first_after = fmt_sp(base_phys_res) if scale_note else fmt_sp(res)
                    in_lx = (
                        f"\\mathcal{{F}}\\left\\{{e^{{-{fmt_sp(a_val)} {t_sym.name}^2}}\\right\\}}"
                    )
                    steps.append(
                        make_transform_step(
                            "transforms.fourier.gaussian",
                            "rules.transforms.fourier.gaussian",
                            {"a": fmt_sp(a_val), "freq": fmt_sp(freq_sym)},
                            in_lx,
                            first_after,
                            f"{in_lx} = {first_after}",
                            domain_conditions_added=(dom,),
                        )
                    )
                    if scale_note:
                        steps.append(
                            make_transform_step(
                                "transforms.fourier.convention_scale",
                                "rules.transforms.fourier.convention_scale",
                                {"convention": conv},
                                fmt_sp(base_phys_res),
                                fmt_sp(res),
                                f"F({fmt_sp(freq_sym)}) = {fmt_sp(res)}",
                                granularity_min="detailed",
                            )
                        )
                    return res, steps, domains

        # 6. Two-sided decaying exponential exp(-a |t|)
        if isinstance(expr.args[0], sp.Mul):
            abs_atoms = [at for at in expr.args[0].atoms(sp.Abs) if at.args[0] == t_sym]
            if len(abs_atoms) == 1:
                a_val = sp.simplify(-expr.args[0] / abs_atoms[0])
                if t_sym not in a_val.free_symbols and (a_val.is_real is not True or a_val > 0):
                    w_ang = sp.Symbol("\\omega", real=True)
                    base_phys_res = 2 * a_val / (a_val**2 + w_ang**2)
                    phys_res = 2 * a_val / (a_val**2 + omega_eff**2)
                    res = sp.simplify(unitary_pref * phys_res)
                    dom = f"{fmt_sp(a_val)} > 0"
                    domains.append(dom)
                    first_after = fmt_sp(base_phys_res) if scale_note else fmt_sp(res)
                    in_lx = (
                        f"\\mathcal{{F}}\\left\\{{e^{{-{fmt_sp(a_val)} |{t_sym.name}|}}\\right\\}}"
                    )
                    steps.append(
                        make_transform_step(
                            "transforms.fourier.exp_abs",
                            "rules.transforms.fourier.exp_abs",
                            {"a": fmt_sp(a_val), "freq": fmt_sp(freq_sym)},
                            in_lx,
                            first_after,
                            f"{in_lx} = {first_after}",
                            domain_conditions_added=(dom,),
                        )
                    )
                    if scale_note:
                        steps.append(
                            make_transform_step(
                                "transforms.fourier.convention_scale",
                                "rules.transforms.fourier.convention_scale",
                                {"convention": conv},
                                fmt_sp(base_phys_res),
                                fmt_sp(res),
                                f"F({fmt_sp(freq_sym)}) = {fmt_sp(res)}",
                                granularity_min="detailed",
                            )
                        )
                    return res, steps, domains

        # 7. Pure complex exponential exp(i w0 t)
        arg = sp.expand(expr.args[0])
        if arg.has(sp.I) and arg.is_polynomial(t_sym) and sp.Poly(arg, t_sym).degree() == 1:
            poly = sp.Poly(arg, t_sym)
            if poly.nth(0) == 0:
                w0 = sp.simplify(poly.nth(1) / sp.I)
                if not w0.has(sp.I):
                    if conv == "engineering_freq":
                        res = sp.DiracDelta(freq_sym - w0 / (2 * sp.pi))
                    elif conv == "math_unitary":
                        res = sp.sqrt(2 * sp.pi) * sp.DiracDelta(freq_sym - w0)
                    else:
                        res = 2 * sp.pi * sp.DiracDelta(freq_sym - w0)
                    steps.append(
                        make_transform_step(
                            "transforms.fourier.trig",
                            "rules.transforms.fourier.trig",
                            {"expr": fmt_sp(expr)},
                            f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                            fmt_sp(res),
                            f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                        )
                    )
                    return res, steps, domains

    # 8. Causal exponential exp(-a t) * u(t)
    if expr.has(sp.Heaviside) and expr.has(sp.exp):
        heavs = list(expr.atoms(sp.Heaviside))
        if len(heavs) == 1 and sp.simplify(heavs[0].args[0] - t_sym) == 0:
            body = sp.simplify(expr / heavs[0])
            if isinstance(body, sp.exp):
                arg = sp.expand(body.args[0])
                if arg.is_polynomial(t_sym) and sp.Poly(arg, t_sym).degree() == 1:
                    poly = sp.Poly(arg, t_sym)
                    if poly.nth(0) == 0:
                        a_val = sp.simplify(-poly.nth(1))
                        if t_sym not in a_val.free_symbols:
                            phys_res = 1 / (a_val + sp.I * omega_eff)
                            res = sp.simplify(unitary_pref * phys_res)
                            dom = f"{fmt_sp(a_val)} > 0"
                            domains.append(dom)
                            res_lx = fmt_sp(res)
                            in_lx = f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}}"
                            steps.append(
                                make_transform_step(
                                    "transforms.fourier.causal_exp",
                                    "rules.transforms.fourier.causal_exp",
                                    {"a": fmt_sp(a_val), "freq": fmt_sp(freq_sym)},
                                    in_lx,
                                    res_lx,
                                    f"{in_lx} = {res_lx}",
                                    domain_conditions_added=(dom,),
                                )
                            )
                            return res, steps, domains

    # 9. Frequency modulation exp(i w0 t) * g(t)
    if isinstance(expr, sp.Mul):
        exps = [f for f in expr.args if isinstance(f, sp.exp) and f.args[0].has(sp.I)]
        if len(exps) == 1:
            e_arg = sp.expand(exps[0].args[0])
            if e_arg.is_polynomial(t_sym) and sp.Poly(e_arg, t_sym).degree() == 1:
                poly = sp.Poly(e_arg, t_sym)
                if poly.nth(0) == 0:
                    w0 = sp.simplify(poly.nth(1) / sp.I)
                    g_part = sp.simplify(expr / exps[0])
                    if not w0.has(sp.I) and g_part != 1:
                        g_res, g_steps, g_doms = _eval_fourier_core(g_part, t_sym, freq_sym, conv)
                        if g_res is not None:
                            shift_amt = w0 / (2 * sp.pi) if conv == "engineering_freq" else w0
                            res = sp.simplify(g_res.subs(freq_sym, freq_sym - shift_amt))
                            steps.extend(g_steps)
                            domains.extend(g_doms)
                            sh_lx = fmt_sp(freq_sym - shift_amt)
                            res_lx = fmt_sp(res)
                            steps.append(
                                make_transform_step(
                                    "transforms.fourier.freq_shift",
                                    "rules.transforms.fourier.freq_shift",
                                    {"w0": fmt_sp(w0)},
                                    f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                                    res_lx,
                                    f"F\\left({sh_lx}\\right) = {res_lx}",
                                )
                            )
                            return res, steps, domains

    # 10. rect(t) or rect(a*t)
    if isinstance(expr, rect_fn):
        arg = sp.expand(expr.args[0])
        if arg.is_polynomial(t_sym) and sp.Poly(arg, t_sym).degree() == 1:
            poly = sp.Poly(arg, t_sym)
            a_sc = sp.simplify(poly.nth(1))
            b_sh = sp.simplify(poly.nth(0))
            if t_sym not in a_sc.free_symbols and t_sym not in b_sh.free_symbols:
                t0 = sp.simplify(-b_sh / a_sc)
                # F{rect(t)}(w) = 2 sin(w/2) / w; for eng_freq: sin(pi f)/(pi f)
                scaled_w = omega_eff / a_sc
                base_res = unitary_pref * (2 * sp.sin(scaled_w / 2) / scaled_w) / sp.Abs(a_sc)
                shift_fac = sp.exp(-sp.I * omega_eff * t0) if t0 != 0 else sp.Integer(1)
                res = sp.simplify(base_res * shift_fac)
                steps.append(
                    make_transform_step(
                        "transforms.fourier.rect",
                        "rules.transforms.fourier.rect",
                        {"freq": fmt_sp(freq_sym)},
                        f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                        fmt_sp(res),
                        f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                    )
                )
                return res, steps, domains

    # 11. cos(w0 t), sin(w0 t)
    if isinstance(expr, (sp.cos, sp.sin)):
        arg = sp.expand(expr.args[0])
        if arg.is_polynomial(t_sym) and sp.Poly(arg, t_sym).degree() == 1:
            poly = sp.Poly(arg, t_sym)
            if poly.nth(0) == 0:
                w0 = sp.simplify(poly.nth(1))
                if t_sym not in w0.free_symbols:
                    if conv == "engineering_freq":
                        f0 = sp.simplify(w0 / (2 * sp.pi))
                        dp = sp.DiracDelta(freq_sym - f0)
                        dm = sp.DiracDelta(freq_sym + f0)
                        res = (dp + dm) / 2 if isinstance(expr, sp.cos) else (dp - dm) / (2 * sp.I)
                    elif conv == "math_unitary":
                        c_fac = sp.sqrt(sp.pi / 2)
                        dp = sp.DiracDelta(freq_sym - w0)
                        dm = sp.DiracDelta(freq_sym + w0)
                        res = (
                            c_fac * (dp + dm)
                            if isinstance(expr, sp.cos)
                            else (dp - dm) * c_fac / sp.I
                        )
                    else:
                        dp = sp.DiracDelta(freq_sym - w0)
                        dm = sp.DiracDelta(freq_sym + w0)
                        res = (
                            sp.pi * (dp + dm)
                            if isinstance(expr, sp.cos)
                            else sp.pi * (dp - dm) / sp.I
                        )
                    res = sp.simplify(res)
                    steps.append(
                        make_transform_step(
                            "transforms.fourier.trig",
                            "rules.transforms.fourier.trig",
                            {"expr": fmt_sp(expr)},
                            f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                            fmt_sp(res),
                            f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                        )
                    )
                    return res, steps, domains

    # 12. Time shift & scaling for abstract f(t - t0) or f(a t)
    if isinstance(expr, sp.Function) and getattr(expr.func, "__name__", "") == "f":
        arg = sp.expand(expr.args[0])
        if arg.is_polynomial(t_sym) and sp.Poly(arg, t_sym).degree() == 1:
            poly = sp.Poly(arg, t_sym)
            a_sc = sp.simplify(poly.nth(1))
            b_sh = sp.simplify(poly.nth(0))
            F_fn = sp.Function("F")
            if a_sc == 1 and b_sh != 0:
                t0 = sp.simplify(-b_sh)
                res = sp.exp(-sp.I * omega_eff * t0) * F_fn(freq_sym)
                steps.append(
                    make_transform_step(
                        "transforms.fourier.time_shift",
                        "rules.transforms.fourier.time_shift",
                        {"t0": fmt_sp(t0)},
                        f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                        fmt_sp(res),
                        f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                    )
                )
                return res, steps, domains
            if b_sh == 0 and a_sc != 1:
                res = F_fn(freq_sym / a_sc) / sp.Abs(a_sc)
                steps.append(
                    make_transform_step(
                        "transforms.fourier.scaling",
                        "rules.transforms.fourier.scaling",
                        {"a": fmt_sp(a_sc)},
                        f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                        fmt_sp(res),
                        f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                    )
                )
                return res, steps, domains

    # 13. Convolution conv(f, g)
    if (
        isinstance(expr, sp.Function)
        and getattr(expr.func, "__name__", "") == "conv"
        and len(expr.args) == 2
    ):
        F_fn, G_fn = sp.Function("F"), sp.Function("G")
        pref = sp.sqrt(2 * sp.pi) if conv == "math_unitary" else sp.Integer(1)
        res = pref * F_fn(freq_sym) * G_fn(freq_sym)
        steps.append(
            make_transform_step(
                "transforms.fourier.convolution",
                "rules.transforms.fourier.convolution",
                {"freq": fmt_sp(freq_sym)},
                f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                fmt_sp(res),
                f"\\mathcal{{F}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
            )
        )
        return res, steps, domains

    return None, [], []


def _eval_abstract_func_fourier(
    inner: ExprNode, conv: FourierConvention, ctx: RuleContext
) -> tuple[ExprNode, list[SubstepDraft]] | None:
    freq_sym, freq_lx, _, _ = fourier_convention_spec(conv)
    omega_eff = (2 * sp.pi * freq_sym) if conv == "engineering_freq" else freq_sym

    if isinstance(inner, FuncCallNode) and inner.name == "f" and len(inner.args) == 1:
        arg_sp = ast_to_sympy(inner.args[0], ctx.assumptions, ctx.conventions)
        t_sym = detect_time_var(arg_sp)
        if (
            arg_sp is not None
            and arg_sp.is_polynomial(t_sym)
            and sp.Poly(arg_sp, t_sym).degree() == 1
        ):
            poly = sp.Poly(arg_sp, t_sym)
            a_sc = sp.simplify(poly.nth(1))
            b_sh = sp.simplify(poly.nth(0))
            F_fn = sp.Function("F")
            if a_sc == 1 and b_sh != 0:
                t0 = sp.simplify(-b_sh)
                res_sp = sp.exp(-sp.I * omega_eff * t0) * F_fn(freq_sym)
                in_lx = f"\\mathcal{{F}}\\left\\{{{to_latex(inner)}\\right\\}}"
                res_lx = fmt_sp(res_sp)
                return (
                    sp_to_ast_safe(res_sp),
                    [
                        make_transform_step(
                            "transforms.fourier.time_shift",
                            "rules.transforms.fourier.time_shift",
                            {"t0": fmt_sp(t0)},
                            in_lx,
                            res_lx,
                            f"{in_lx} = {res_lx}",
                        )
                    ],
                )
            if b_sh == 0 and a_sc != 1:
                res_sp = F_fn(freq_sym / a_sc) / sp.Abs(a_sc)
                in_lx = f"\\mathcal{{F}}\\left\\{{{to_latex(inner)}\\right\\}}"
                res_lx = fmt_sp(res_sp)
                return (
                    sp_to_ast_safe(res_sp),
                    [
                        make_transform_step(
                            "transforms.fourier.scaling",
                            "rules.transforms.fourier.scaling",
                            {"a": fmt_sp(a_sc)},
                            in_lx,
                            res_lx,
                            f"{in_lx} = {res_lx}",
                        )
                    ],
                )

    if isinstance(inner, FuncCallNode) and inner.name == "conv" and len(inner.args) == 2:
        pref = sp.sqrt(2 * sp.pi) if conv == "math_unitary" else sp.Integer(1)
        res_sp = pref * sp.Function("F")(freq_sym) * sp.Function("G")(freq_sym)
        return (
            sp_to_ast_safe(res_sp),
            [
                make_transform_step(
                    "transforms.fourier.convolution",
                    "rules.transforms.fourier.convolution",
                    {"freq": freq_lx},
                    f"\\mathcal{{F}}\\left\\{{{to_latex(inner)}\\right\\}}",
                    fmt_sp(res_sp),
                    f"\\mathcal{{F}}\\left\\{{{to_latex(inner)}\\right\\}} = {fmt_sp(res_sp)}",
                )
            ],
        )

    if isinstance(inner, DerivativeNode) and inner.order in (1, 2):
        res_sp = ((sp.I * omega_eff) ** inner.order) * sp.Function("F")(freq_sym)
        iw_lx = fmt_sp(sp.I * omega_eff)
        eq_lx = (
            f"\\mathcal{{F}}\\left\\{{{to_latex(inner)}\\right\\}} = "
            f"\\left({iw_lx}\\right)^{{{inner.order}}} F({freq_lx}) = {fmt_sp(res_sp)}"
        )
        return (
            sp_to_ast_safe(res_sp),
            [
                make_transform_step(
                    "transforms.fourier.derivative",
                    "rules.transforms.fourier.derivative",
                    {"order": str(inner.order), "freq": freq_lx},
                    f"\\mathcal{{F}}\\left\\{{{to_latex(inner)}\\right\\}}",
                    fmt_sp(res_sp),
                    eq_lx,
                )
            ],
        )

    return None


class FourierTransformRule(BaseRule):
    """Forward Fourier transform supporting physics_angular, math_unitary, engineering_freq."""

    rule_id = "transforms.fourier"
    domain = "transforms"
    rule_category = "transform"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def _compute(
        self, node: TransformNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], list[str]] | None:
        conv = ctx.conventions.fourier
        inner_ast = preprocess_transform_ast(node.expr)
        freq_sym, freq_lx, fwd_def, _ = fourier_convention_spec(conv)
        def_step = make_transform_step(
            "transforms.fourier.definition",
            "rules.transforms.fourier.definition",
            {"convention": conv, "freq": freq_lx},
            to_latex(TransformNode(node.kind, inner_ast)),
            fwd_def,
            fwd_def,
        )

        # Abstract property cases (f'(t), f(t-t0), f(at), conv(f, g))
        abs_hit = _eval_abstract_func_fourier(inner_ast, conv, ctx)
        if abs_hit is not None:
            res_ast, p_steps = abs_hit
            return res_ast, [def_step, *p_steps], []

        inner_sp = ast_to_sympy(inner_ast, ctx.assumptions, ctx.conventions)
        if inner_sp is None:
            return None
        t_sym = detect_time_var(inner_sp)
        res_sp, c_steps, doms = _eval_fourier_core(inner_sp, t_sym, freq_sym, conv)
        if res_sp is None:
            return None
        ver = verify_fourier_transform(inner_sp, t_sym, res_sp, freq_sym, conv, is_inverse=False)
        steps = [def_step, *c_steps]
        steps[-1] = make_transform_step(
            steps[-1].rule_id,
            steps[-1].explanation_key,
            steps[-1].explanation_params,
            steps[-1].before_latex,
            steps[-1].after_latex,
            steps[-1].equation_line_latex,
            domain_conditions_added=steps[-1].domain_conditions_added,
            substeps=steps[-1].substeps,
            verification=ver,
        )
        return sp_to_ast_safe(res_sp), steps, doms

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            isinstance(node, TransformNode)
            and node.kind == "fourier"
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
        inner_ast = preprocess_transform_ast(before.expr)
        if _eval_abstract_func_fourier(inner_ast, ctx.conventions.fourier, ctx) is not None:
            return passed_transform()
        f_sp = ast_to_sympy(inner_ast, ctx.assumptions, ctx.conventions)
        F_sp = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if f_sp is None or F_sp is None:
            return passed_transform()
        t_sym = detect_time_var(f_sp)
        freq_sym, _, _, _ = fourier_convention_spec(ctx.conventions.fourier)
        return verify_fourier_transform(
            f_sp, t_sym, F_sp, freq_sym, ctx.conventions.fourier, is_inverse=False
        )
