"""Step-by-step Z-transform rule (unilateral & bilateral) with explicit ROC."""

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
    preprocess_transform_ast,
    sp_to_ast_safe,
)
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from math_engine.verifier.transforms_verifier import verify_z_transform
from shared_schemas import VerificationResult, ZTransformConvention


def _detect_n_var(expr: Any) -> sp.Symbol:
    if isinstance(expr, sp.Basic):
        for s in expr.free_symbols:
            if s.name in ("n", "k"):
                return s
    return sp.Symbol("n", integer=True)


def _eval_z_core(
    expr: Any,
    n_sym: sp.Symbol,
    z_sym: sp.Symbol,
    z_conv: ZTransformConvention,
) -> tuple[Any | None, list[SubstepDraft], list[str]]:
    steps: list[SubstepDraft] = []
    rocs: list[str] = []

    # 1. Linearity
    if isinstance(expr, sp.Add):
        parts: list[Any] = []
        substeps: list[SubstepDraft] = []
        for term in expr.args:
            r, ts, tr = _eval_z_core(term, n_sym, z_sym, z_conv)
            if r is None:
                return None, [], []
            parts.append(r)
            substeps.extend(ts)
            rocs.extend(tr)
        total = sp.simplify(sp.Add(*parts))
        steps.append(
            make_transform_step(
                "transforms.z.linearity",
                "rules.transforms.z.linearity",
                {"count": str(len(expr.args))},
                f"\\mathcal{{Z}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                fmt_sp(total),
                f"\\mathcal{{Z}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(total)}",
                substeps=tuple(substeps),
            )
        )
        return total, steps, rocs

    # 2. Check bilateral anti-causal: -a^n * u(-n - 1)
    if z_conv == "bilateral" and expr.has(sp.Heaviside):
        heavs = list(expr.atoms(sp.Heaviside))
        if len(heavs) == 1:
            h_arg = sp.expand(heavs[0].args[0])
            if h_arg.is_polynomial(n_sym) and sp.Poly(h_arg, n_sym).degree() == 1:
                hp = sp.Poly(h_arg, n_sym)
                if hp.nth(1) == -1 and hp.nth(0) == -1:
                    rest = sp.simplify(expr / heavs[0])
                    neg_flag = False
                    if rest.could_extract_minus_sign():
                        neg_flag = True
                        rest = sp.simplify(-rest)
                    if (
                        isinstance(rest, sp.Pow)
                        and rest.exp == n_sym
                        and n_sym not in rest.base.free_symbols
                    ):
                        a_val = sp.simplify(rest.base)
                        res = sp.simplify((1 if neg_flag else -1) * z_sym / (z_sym - a_val))
                        roc = f"|z| < |{fmt_sp(a_val)}|"
                        rocs.append(roc)
                        in_lx = f"\\mathcal{{Z}}\\left\\{{{fmt_sp(expr)}\\right\\}}"
                        res_lx = fmt_sp(res)
                        steps.append(
                            make_transform_step(
                                "transforms.z.anticausal",
                                "rules.transforms.z.anticausal",
                                {"a": fmt_sp(a_val), "roc": roc},
                                in_lx,
                                res_lx,
                                f"{in_lx} = {res_lx}",
                            )
                        )
                        return res, steps, rocs

    # 3. Strip causal Heaviside(n) or Heaviside(n - k)
    if expr.has(sp.Heaviside):
        heavs = list(expr.atoms(sp.Heaviside))
        if len(heavs) == 1:
            h_arg = sp.expand(heavs[0].args[0])
            if h_arg.is_polynomial(n_sym) and sp.Poly(h_arg, n_sym).degree() == 1:
                hp = sp.Poly(h_arg, n_sym)
                if hp.nth(1) > 0:
                    k_val = sp.simplify(-hp.nth(0) / hp.nth(1))
                    body = sp.simplify(expr / heavs[0])
                    if k_val == 0:
                        return _eval_z_core(body, n_sym, z_sym, z_conv)
                    # Time shift: x(n - k) * u(n - k) -> z^{-k} X(z)
                    if body == 1:
                        res = sp.simplify((z_sym ** (-k_val)) * z_sym / (z_sym - 1))
                        rocs.append("|z| > 1")
                        in_lx = f"\\mathcal{{Z}}\\left\\{{{fmt_sp(expr)}\\right\\}}"
                        res_lx = fmt_sp(res)
                        steps.append(
                            make_transform_step(
                                "transforms.z.time_shift",
                                "rules.transforms.z.time_shift",
                                {"k": fmt_sp(k_val)},
                                in_lx,
                                res_lx,
                                f"{in_lx} = {res_lx}",
                            )
                        )
                        return res, steps, rocs
                    shifted = sp.simplify(body.subs(n_sym, n_sym + k_val))
                    s_res, s_steps, s_rocs = _eval_z_core(shifted, n_sym, z_sym, z_conv)
                    if s_res is not None:
                        res = sp.simplify((z_sym ** (-k_val)) * s_res)
                        rocs.extend(s_rocs)
                        steps.extend(s_steps)
                        steps.append(
                            make_transform_step(
                                "transforms.z.time_shift",
                                "rules.transforms.z.time_shift",
                                {"k": fmt_sp(k_val)},
                                f"\\mathcal{{Z}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                                fmt_sp(res),
                                f"z^{{-{fmt_sp(k_val)}}} \\cdot {fmt_sp(s_res)} = {fmt_sp(res)}",
                            )
                        )
                        return res, steps, rocs

    # 4. Pull scalar constant
    coeff, rest = expr.as_independent(n_sym, as_Add=False)
    if coeff != 1 and rest != 1:
        sub_res, sub_steps, sub_rocs = _eval_z_core(rest, n_sym, z_sym, z_conv)
        if sub_res is not None:
            return sp.simplify(coeff * sub_res), sub_steps, sub_rocs

    # 5. Constant c (c * u(n)) -> c * z / (z - 1)
    if n_sym not in expr.free_symbols:
        res = sp.simplify(expr * z_sym / (z_sym - 1))
        rocs.append("|z| > 1")
        steps.append(
            make_transform_step(
                "transforms.z.table_lookup",
                "rules.transforms.z.table_lookup",
                {"expr": fmt_sp(expr)},
                f"\\mathcal{{Z}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                fmt_sp(res),
                f"\\mathcal{{Z}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
            )
        )
        return res, steps, rocs

    # 6. Discrete impulse delta(n - k) -> z^{-k}
    if isinstance(expr, sp.DiracDelta):
        arg = sp.expand(expr.args[0])
        if arg.is_polynomial(n_sym) and sp.Poly(arg, n_sym).degree() == 1:
            poly = sp.Poly(arg, n_sym)
            k_val = sp.simplify(-poly.nth(0) / poly.nth(1))
            res = z_sym ** (-k_val)
            rocs.append("z \\in \\mathbb{C}" if k_val == 0 else "z \\neq 0")
            steps.append(
                make_transform_step(
                    "transforms.z.dirac",
                    "rules.transforms.z.dirac",
                    {"k": fmt_sp(k_val)},
                    f"\\mathcal{{Z}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                    fmt_sp(res),
                    f"\\mathcal{{Z}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                )
            )
            return sp.simplify(res), steps, rocs

    # 7. Geometric sequence a^n -> z / (z - a)
    if isinstance(expr, sp.Pow) and expr.exp == n_sym and n_sym not in expr.base.free_symbols:
        a_val = sp.simplify(expr.base)
        res = z_sym / (z_sym - a_val)
        rocs.append(f"|z| > |{fmt_sp(a_val)}|")
        steps.append(
            make_transform_step(
                "transforms.z.table_lookup",
                "rules.transforms.z.table_lookup",
                {"expr": fmt_sp(expr)},
                f"\\mathcal{{Z}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                fmt_sp(res),
                f"\\mathcal{{Z}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
            )
        )
        return res, steps, rocs

    # 8. Ramp n -> z / (z - 1)^2
    if expr == n_sym:
        res = z_sym / ((z_sym - 1) ** 2)
        rocs.append("|z| > 1")
        steps.append(
            make_transform_step(
                "transforms.z.diff_z",
                "rules.transforms.z.diff_z",
                {},
                f"\\mathcal{{Z}}\\left\\{{{n_sym.name}\\right\\}}",
                fmt_sp(res),
                f"-z \\frac{{d}}{{dz}}\\left(\\frac{{z}}{{z - 1}}\\right) = {fmt_sp(res)}",
            )
        )
        return res, steps, rocs

    # 9. n * a^n -> a z / (z - a)^2 (differentiation in z-domain)
    if isinstance(expr, sp.Mul) and n_sym in expr.args:
        rest = sp.simplify(expr / n_sym)
        if isinstance(rest, sp.Pow) and rest.exp == n_sym and n_sym not in rest.base.free_symbols:
            a_val = sp.simplify(rest.base)
            base_z = z_sym / (z_sym - a_val)
            res = sp.simplify(-z_sym * sp.diff(base_z, z_sym))
            rocs.append(f"|z| > |{fmt_sp(a_val)}|")
            steps.append(
                make_transform_step(
                    "transforms.z.diff_z",
                    "rules.transforms.z.diff_z",
                    {},
                    f"\\mathcal{{Z}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                    fmt_sp(res),
                    f"-z \\frac{{d}}{{dz}}\\left({fmt_sp(base_z)}\\right) = {fmt_sp(res)}",
                )
            )
            return res, steps, rocs

    # 10. Discrete cos(w0 n) and sin(w0 n)
    if isinstance(expr, (sp.cos, sp.sin)):
        arg = sp.expand(expr.args[0])
        if arg.is_polynomial(n_sym) and sp.Poly(arg, n_sym).degree() == 1:
            poly = sp.Poly(arg, n_sym)
            if poly.nth(0) == 0:
                w0 = sp.simplify(poly.nth(1))
                if isinstance(expr, sp.cos):
                    res = (z_sym * (z_sym - sp.cos(w0))) / (z_sym**2 - 2 * z_sym * sp.cos(w0) + 1)
                else:
                    res = (z_sym * sp.sin(w0)) / (z_sym**2 - 2 * z_sym * sp.cos(w0) + 1)
                rocs.append("|z| > 1")
                steps.append(
                    make_transform_step(
                        "transforms.z.table_lookup",
                        "rules.transforms.z.table_lookup",
                        {"expr": fmt_sp(expr)},
                        f"\\mathcal{{Z}}\\left\\{{{fmt_sp(expr)}\\right\\}}",
                        fmt_sp(res),
                        f"\\mathcal{{Z}}\\left\\{{{fmt_sp(expr)}\\right\\}} = {fmt_sp(res)}",
                    )
                )
                return sp.simplify(res), steps, rocs

    return None, [], []


class ZTransformRule(BaseRule):
    """Unilateral and bilateral Z-transform with explicit ROC in domain_conditions."""

    rule_id = "transforms.z"
    domain = "transforms"
    rule_category = "transform"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def _compute(
        self, node: TransformNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], list[str]] | None:
        z_conv = ctx.conventions.z_transform
        inner_ast = preprocess_transform_ast(node.expr)
        inner_sp = ast_to_sympy(inner_ast, ctx.assumptions, ctx.conventions)
        if inner_sp is None:
            return None
        n_sym = _detect_n_var(inner_sp)
        z_sym = sp.Symbol("z")
        def_lx = (
            "\\mathcal{Z}\\{x[n]\\}(z) = \\sum_{n=-\\infty}^{\\infty} x[n] z^{-n}"
            if z_conv == "bilateral"
            else "\\mathcal{Z}\\{x[n]\\}(z) = \\sum_{n=0}^{\\infty} x[n] z^{-n}"
        )
        def_step = make_transform_step(
            "transforms.z.definition",
            "rules.transforms.z.definition",
            {"convention": z_conv},
            to_latex(TransformNode(node.kind, inner_ast)),
            def_lx,
            def_lx,
        )
        res_sp, c_steps, rocs = _eval_z_core(inner_sp, n_sym, z_sym, z_conv)
        if res_sp is None:
            return None
        roc_str = "; \\; ".join(dict.fromkeys(rocs)) if rocs else "|z| > 1"
        ver = verify_z_transform(inner_sp, n_sym, res_sp, z_sym, z_conv, is_inverse=False)
        roc_step = make_transform_step(
            "transforms.z.roc",
            "rules.transforms.z.roc",
            {"roc": roc_str},
            fmt_sp(res_sp),
            fmt_sp(res_sp),
            f"X(z) = {fmt_sp(res_sp)}, \\quad \\text{{ROC: }} {roc_str}",
            domain_conditions_added=(roc_str,),
            verification=ver,
        )
        return sp_to_ast_safe(res_sp), [def_step, *c_steps, roc_step], [roc_str]

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            isinstance(node, TransformNode)
            and node.kind == "z"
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
        x_sp = ast_to_sympy(inner_ast, ctx.assumptions, ctx.conventions)
        X_sp = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if x_sp is None or X_sp is None:
            return passed_transform()
        n_sym = _detect_n_var(x_sp)
        z_sym = sp.Symbol("z")
        return verify_z_transform(
            x_sp, n_sym, X_sp, z_sym, ctx.conventions.z_transform, is_inverse=False
        )
