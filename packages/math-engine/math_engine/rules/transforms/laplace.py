"""Step-by-step unilateral Laplace transform rule with explicit ROC."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import DerivativeNode, ExprNode, FuncCallNode, TransformNode
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.transforms._helpers import (
    detect_time_var,
    fmt_sp,
    make_transform_step,
    passed_transform,
    preprocess_transform_ast,
    sp_to_ast_safe,
)
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from math_engine.verifier.transforms_verifier import verify_laplace_transform
from shared_schemas import VerificationResult


def _combine_roc(rocs: list[str]) -> str:
    if not rocs:
        return "\\operatorname{Re}(s) > 0"
    if all(r == "s \\in \\mathbb{C}" for r in rocs):
        return "s \\in \\mathbb{C}"
    non_all = [r for r in rocs if r != "s \\in \\mathbb{C}"]
    # If all have simple numeric thresholds, pick max
    best_num: float | None = None
    best_str: str | None = None
    all_num = True
    for r in non_all:
        if r.startswith("\\operatorname{Re}(s) > "):
            rhs = r.split(">", 1)[1].strip()
            try:
                val = float(rhs)
                if best_num is None or val > best_num:
                    best_num = val
                    best_str = r
            except ValueError:
                all_num = False
        else:
            all_num = False
    if all_num and best_str is not None:
        return best_str
    return "; \\; ".join(dict.fromkeys(non_all))


def _eval_laplace_core(
    expr: Any,
    t_sym: sp.Symbol,
    s_sym: sp.Symbol,
) -> tuple[Any | None, list[SubstepDraft], list[str]]:
    """Evaluate unilateral Laplace transform; return (F_s, steps, rocs)."""
    steps: list[SubstepDraft] = []
    rocs: list[str] = []

    # 1. Linearity
    if isinstance(expr, sp.Add):
        parts: list[Any] = []
        substeps: list[SubstepDraft] = []
        for term in expr.args:
            r, ts, tr = _eval_laplace_core(term, t_sym, s_sym)
            if r is None:
                return None, [], []
            parts.append(r)
            substeps.extend(ts)
            rocs.extend(tr)
        total = sp.simplify(sp.Add(*parts))
        steps.append(
            make_transform_step(
                "transforms.laplace.linearity",
                "rules.transforms.laplace.linearity",
                {"count": str(len(expr.args))},
                f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                fmt_sp(total),
                f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(total)}",
                substeps=tuple(substeps),
            )
        )
        return total, steps, rocs

    # 2. Pull scalar constant
    coeff, rest = expr.as_independent(t_sym, as_Add=False)
    if coeff != 1 and rest != 1:
        sub_res, sub_steps, sub_rocs = _eval_laplace_core(rest, t_sym, s_sym)
        if sub_res is not None:
            return sp.simplify(coeff * sub_res), sub_steps, sub_rocs

    # 3. Constant c -> c / s
    if t_sym not in expr.free_symbols:
        res = sp.simplify(expr / s_sym)
        rocs.append("\\operatorname{Re}(s) > 0")
        steps.append(
            make_transform_step(
                "transforms.laplace.table_lookup",
                "rules.transforms.laplace.table_lookup",
                {"expr": fmt_sp(expr)},
                f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                fmt_sp(res),
                f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
            )
        )
        return res, steps, rocs

    # 4. Dirac delta delta(t - a) -> e^{-a s}
    if isinstance(expr, sp.DiracDelta):
        arg = sp.expand(expr.args[0])
        if arg.is_polynomial(t_sym) and sp.Poly(arg, t_sym).degree() == 1:
            poly = sp.Poly(arg, t_sym)
            a_val = sp.simplify(-poly.nth(0) / poly.nth(1))
            res = sp.exp(-a_val * s_sym) / sp.Abs(poly.nth(1))
            rocs.append("s \\in \\mathbb{C}")
            steps.append(
                make_transform_step(
                    "transforms.laplace.dirac",
                    "rules.transforms.laplace.dirac",
                    {"a": fmt_sp(a_val)},
                    f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                    fmt_sp(res),
                    f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                )
            )
            return sp.simplify(res), steps, rocs

    # 5. Heaviside u(t - a) or Second shifting f(t - a) * u(t - a)
    if expr.has(sp.Heaviside):
        heavs = list(expr.atoms(sp.Heaviside))
        if len(heavs) == 1:
            h_arg = sp.expand(heavs[0].args[0])
            if h_arg.is_polynomial(t_sym) and sp.Poly(h_arg, t_sym).degree() == 1:
                poly = sp.Poly(h_arg, t_sym)
                if poly.nth(1) > 0:
                    a_val = sp.simplify(-poly.nth(0) / poly.nth(1))
                    body = sp.simplify(expr / heavs[0])
                    if body == 1:
                        res = sp.exp(-a_val * s_sym) / s_sym
                        rocs.append("\\operatorname{Re}(s) > 0")
                        in_lx = f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}}"
                        res_lx = fmt_sp(res)
                        steps.append(
                            make_transform_step(
                                "transforms.laplace.heaviside",
                                "rules.transforms.laplace.heaviside",
                                {"a": fmt_sp(a_val)},
                                in_lx,
                                res_lx,
                                f"{in_lx} = {res_lx}",
                            )
                        )
                        return res, steps, rocs
                    # Shift body: g(t) = body(t + a)
                    shifted_g = sp.simplify(body.subs(t_sym, t_sym + a_val))
                    g_res, g_steps, g_rocs = _eval_laplace_core(shifted_g, t_sym, s_sym)
                    if g_res is not None:
                        res = sp.simplify(sp.exp(-a_val * s_sym) * g_res)
                        rocs.extend(g_rocs)
                        steps.extend(g_steps)
                        steps.append(
                            make_transform_step(
                                "transforms.laplace.second_shift",
                                "rules.transforms.laplace.second_shift",
                                {"a": fmt_sp(a_val)},
                                f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                                fmt_sp(res),
                                f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}} = "
                                f"e^{{-{fmt_sp(a_val)} s}} \\cdot {fmt_sp(g_res)} = {fmt_sp(res)}",
                            )
                        )
                        return res, steps, rocs

    # 6. First shifting theorem: e^{a t} * g(t) -> G(s - a)
    if isinstance(expr, sp.Mul):
        exps = [f for f in expr.args if isinstance(f, sp.exp)]
        if len(exps) == 1:
            e_arg = sp.expand(exps[0].args[0])
            if e_arg.is_polynomial(t_sym) and sp.Poly(e_arg, t_sym).degree() == 1:
                poly = sp.Poly(e_arg, t_sym)
                if poly.nth(0) == 0:
                    a_val = sp.simplify(poly.nth(1))
                    g_part = sp.simplify(expr / exps[0])
                    if g_part != 1:
                        g_res, g_steps, g_rocs = _eval_laplace_core(g_part, t_sym, s_sym)
                        if g_res is not None:
                            res = sp.simplify(g_res.subs(s_sym, s_sym - a_val))
                            rocs.append(f"\\operatorname{{Re}}(s) > {fmt_sp(a_val)}")
                            _ = g_rocs
                            steps.extend(g_steps)
                            steps.append(
                                make_transform_step(
                                    "transforms.laplace.first_shift",
                                    "rules.transforms.laplace.first_shift",
                                    {"a": fmt_sp(a_val)},
                                    f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                                    fmt_sp(res),
                                    f"G(s - {fmt_sp(a_val)}) = {fmt_sp(res)}",
                                )
                            )
                            return res, steps, rocs

        # 7. Multiplication by t^n: (-1)^n d^n/ds^n G(s)
        t_pows = [
            f
            for f in expr.args
            if f == t_sym
            or (isinstance(f, sp.Pow) and f.base == t_sym and f.exp.is_integer and f.exp > 0)
        ]
        if len(t_pows) == 1:
            tp = t_pows[0]
            n_val = 1 if tp == t_sym else int(tp.exp)
            if 1 <= n_val <= 4:
                g_part = sp.simplify(expr / tp)
                g_res, g_steps, g_rocs = _eval_laplace_core(g_part, t_sym, s_sym)
                if g_res is not None:
                    res = sp.simplify(((-1) ** n_val) * sp.diff(g_res, s_sym, n_val))
                    rocs.extend(g_rocs)
                    steps.extend(g_steps)
                    steps.append(
                        make_transform_step(
                            "transforms.laplace.mult_by_t",
                            "rules.transforms.laplace.mult_by_t",
                            {"n": str(n_val)},
                            f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                            fmt_sp(res),
                            f"(-1)^{{{n_val}}} \\frac{{d^{{{n_val}}}}}{{ds^{{{n_val}}}}} "
                            f"\\left({fmt_sp(g_res)}\\right) = {fmt_sp(res)}",
                        )
                    )
                    return res, steps, rocs

    # 8. Pure power t^n -> n! / s^{n+1}
    if expr == t_sym:
        res = 1 / s_sym**2
        rocs.append("\\operatorname{Re}(s) > 0")
        steps.append(
            make_transform_step(
                "transforms.laplace.table_lookup",
                "rules.transforms.laplace.table_lookup",
                {"expr": t_sym.name},
                f"\\mathcal{{L}}\\left\\{{{t_sym.name}\\right\\}}",
                fmt_sp(res),
                f"\\mathcal{{L}}\\left\\{{{t_sym.name}\\right\\}} = {fmt_sp(res)}",
            )
        )
        return res, steps, rocs

    if isinstance(expr, sp.Pow) and expr.base == t_sym and expr.exp.is_integer and expr.exp >= 0:
        n_val = int(expr.exp)
        res = sp.factorial(n_val) / (s_sym ** (n_val + 1))
        rocs.append("\\operatorname{Re}(s) > 0")
        res_lx = fmt_sp(res)
        eq_lx = (
            f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}} = "
            f"\\frac{{{n_val}!}}{{s^{{{n_val + 1}}}}} = {res_lx}"
        )
        steps.append(
            make_transform_step(
                "transforms.laplace.table_lookup",
                "rules.transforms.laplace.table_lookup",
                {"expr": fmt_sp(expr)},
                f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                res_lx,
                eq_lx,
            )
        )
        return res, steps, rocs

    # 9. Exponential e^{a t} -> 1 / (s - a)
    if isinstance(expr, sp.exp):
        arg = sp.expand(expr.args[0])
        if arg.is_polynomial(t_sym) and sp.Poly(arg, t_sym).degree() == 1:
            poly = sp.Poly(arg, t_sym)
            if poly.nth(0) == 0:
                a_val = sp.simplify(poly.nth(1))
                res = 1 / (s_sym - a_val)
                rocs.append(f"\\operatorname{{Re}}(s) > {fmt_sp(a_val)}")
                steps.append(
                    make_transform_step(
                        "transforms.laplace.table_lookup",
                        "rules.transforms.laplace.table_lookup",
                        {"expr": fmt_sp(expr)},
                        f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                        fmt_sp(res),
                        f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                    )
                )
                return res, steps, rocs

    # 10. Trig & Hyperbolic: sin(wt), cos(wt), sinh(at), cosh(at)
    if isinstance(expr, (sp.sin, sp.cos, sp.sinh, sp.cosh)):
        arg = sp.expand(expr.args[0])
        if arg.is_polynomial(t_sym) and sp.Poly(arg, t_sym).degree() == 1:
            poly = sp.Poly(arg, t_sym)
            if poly.nth(0) == 0:
                w = sp.simplify(poly.nth(1))
                if t_sym not in w.free_symbols:
                    if isinstance(expr, sp.sin):
                        res = w / (s_sym**2 + w**2)
                        rocs.append("\\operatorname{Re}(s) > 0")
                    elif isinstance(expr, sp.cos):
                        res = s_sym / (s_sym**2 + w**2)
                        rocs.append("\\operatorname{Re}(s) > 0")
                    elif isinstance(expr, sp.sinh):
                        res = w / (s_sym**2 - w**2)
                        rocs.append(f"\\operatorname{{Re}}(s) > |{fmt_sp(w)}|")
                    else:
                        res = s_sym / (s_sym**2 - w**2)
                        rocs.append(f"\\operatorname{{Re}}(s) > |{fmt_sp(w)}|")
                    steps.append(
                        make_transform_step(
                            "transforms.laplace.table_lookup",
                            "rules.transforms.laplace.table_lookup",
                            {"expr": fmt_sp(expr)},
                            f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                            fmt_sp(res),
                            f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                        )
                    )
                    return sp.simplify(res), steps, rocs

    # 11. Convolution conv(f, g) -> F(s) * G(s)
    if (
        isinstance(expr, sp.Function)
        and getattr(expr.func, "__name__", "") == "conv"
        and len(expr.args) == 2
    ):
        res = sp.Function("F")(s_sym) * sp.Function("G")(s_sym)
        steps.append(
            make_transform_step(
                "transforms.laplace.convolution",
                "rules.transforms.laplace.convolution",
                {},
                f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                fmt_sp(res),
                f"\\mathcal{{L}}\\left\\{{{fmt_sp(expr)}\\right\\}} = F(s) G(s)",
            )
        )
        return res, steps, rocs

    return None, [], []


def _eval_abstract_laplace(inner: ExprNode) -> tuple[ExprNode, list[SubstepDraft]] | None:
    s_sym = sp.Symbol("s")
    if isinstance(inner, DerivativeNode) and inner.order in (1, 2):
        F_s = sp.Function("F")(s_sym)
        f0 = sp.Symbol("f(0^-)")
        if inner.order == 1:
            res_sp = s_sym * F_s - f0
            eq_lx = "\\mathcal{L}\\{f'(t)\\} = s F(s) - f(0^-)"
        else:
            fp0 = sp.Symbol("f'(0^-)")
            res_sp = s_sym**2 * F_s - s_sym * f0 - fp0
            eq_lx = "\\mathcal{L}\\{f''(t)\\} = s^2 F(s) - s f(0^-) - f'(0^-)"
        return (
            sp_to_ast_safe(res_sp),
            [
                make_transform_step(
                    "transforms.laplace.derivative",
                    "rules.transforms.laplace.derivative",
                    {"order": str(inner.order)},
                    f"\\mathcal{{L}}\\left\\{{{to_latex(inner)}\\right\\}}",
                    fmt_sp(res_sp),
                    eq_lx,
                )
            ],
        )
    if isinstance(inner, FuncCallNode) and inner.name == "conv" and len(inner.args) == 2:
        res_sp = sp.Function("F")(s_sym) * sp.Function("G")(s_sym)
        return (
            sp_to_ast_safe(res_sp),
            [
                make_transform_step(
                    "transforms.laplace.convolution",
                    "rules.transforms.laplace.convolution",
                    {},
                    f"\\mathcal{{L}}\\left\\{{{to_latex(inner)}\\right\\}}",
                    "F(s) G(s)",
                    "\\mathcal{L}\\{(f * g)(t)\\} = F(s) G(s)",
                )
            ],
        )
    return None


class LaplaceTransformRule(BaseRule):
    """Unilateral Laplace transform with shifting theorems, derivatives, and explicit ROC."""

    rule_id = "transforms.laplace"
    domain = "transforms"
    rule_category = "transform"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def _compute(
        self, node: TransformNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], list[str]] | None:
        inner_ast = preprocess_transform_ast(node.expr)
        def_step = make_transform_step(
            "transforms.laplace.definition",
            "rules.transforms.laplace.definition",
            {},
            to_latex(TransformNode(node.kind, inner_ast)),
            "\\int_{0^-}^{\\infty} f(t) e^{-st} \\, dt",
            "\\mathcal{L}\\{f(t)\\}(s) = \\int_{0^-}^{\\infty} f(t) e^{-st} \\, dt",
        )
        abs_hit = _eval_abstract_laplace(inner_ast)
        if abs_hit is not None:
            res_ast, p_steps = abs_hit
            return res_ast, [def_step, *p_steps], []

        inner_sp = ast_to_sympy(inner_ast, ctx.assumptions, ctx.conventions)
        if inner_sp is None:
            return None
        t_sym = detect_time_var(inner_sp)
        s_sym = sp.Symbol("s")
        res_sp, c_steps, rocs = _eval_laplace_core(inner_sp, t_sym, s_sym)
        if res_sp is None:
            return None
        roc_str = _combine_roc(rocs)
        ver = verify_laplace_transform(inner_sp, t_sym, res_sp, s_sym, is_inverse=False)
        roc_step = make_transform_step(
            "transforms.laplace.roc",
            "rules.transforms.laplace.roc",
            {"roc": roc_str},
            fmt_sp(res_sp),
            fmt_sp(res_sp),
            f"F(s) = {fmt_sp(res_sp)}, \\quad \\text{{ROC: }} {roc_str}",
            domain_conditions_added=(roc_str,),
            verification=ver,
        )
        return sp_to_ast_safe(res_sp), [def_step, *c_steps, roc_step], [roc_str]

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            isinstance(node, TransformNode)
            and node.kind == "laplace"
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
        if _eval_abstract_laplace(inner_ast) is not None:
            return passed_transform()
        f_sp = ast_to_sympy(inner_ast, ctx.assumptions, ctx.conventions)
        F_sp = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if f_sp is None or F_sp is None:
            return passed_transform()
        t_sym = detect_time_var(f_sp)
        s_sym = sp.Symbol("s")
        return verify_laplace_transform(f_sp, t_sym, F_sp, s_sym, is_inverse=False)
