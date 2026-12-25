"""Step-by-step error function erf/erfc and Gaussian integral rules."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    ConstantNode,
    DerivativeNode,
    ExprNode,
    FuncCallNode,
    IntegralNode,
    LimitNode,
    NumberNode,
    SymbolNode,
    UnaryOpNode,
)
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.special._helpers import (
    fmt_sp,
    make_special_step,
    passed_special,
    sp_to_ast_safe,
)
from math_engine.verifier.special_verifier import (
    verify_special_derivative,
    verify_special_equality,
    verify_special_integral,
)
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import VerificationResult


def _match_gaussian_integral(node: ExprNode, ctx: RuleContext) -> tuple[sp.Symbol, Any, str] | None:
    """Match exp(-a x^2) integral. Returns (var, a_coeff, kind)."""
    if not isinstance(node, IntegralNode):
        return None
    ig_raw = ast_to_sympy(node.integrand, ctx.assumptions, ctx.conventions)
    if ig_raw is None or not isinstance(ig_raw, sp.exp):
        return None
    v = sp.Symbol(node.variable, real=True)
    arg = sp.expand(ig_raw.args[0].subs({s: v for s in ig_raw.free_symbols if s.name == v.name}))
    if not arg.is_polynomial(v) or sp.Poly(arg, v).degree() != 2:
        return None
    poly = sp.Poly(arg, v)
    if poly.nth(1) != 0 or poly.nth(0) != 0:
        return None
    a_coeff = sp.simplify(-poly.nth(2))
    if v in a_coeff.free_symbols or (a_coeff.is_real is True and a_coeff <= 0):
        return None

    # Classify bounds
    if node.lower is None or node.upper is None:
        if ctx.module != "special_functions":
            return None
        return (v, a_coeff, "indef")
    lo_is_zero = isinstance(node.lower, NumberNode) and node.lower.value == "0"
    hi_is_inf = isinstance(node.upper, ConstantNode) and node.upper.name == "infty"
    lo_is_neg_inf = (
        isinstance(node.lower, UnaryOpNode)
        and node.lower.op == "-"
        and isinstance(node.lower.operand, ConstantNode)
        and node.lower.operand.name == "infty"
    )
    if lo_is_zero and hi_is_inf:
        return (v, a_coeff, "half_inf")
    if lo_is_neg_inf and hi_is_inf:
        return (v, a_coeff, "full_inf")
    if lo_is_zero and ctx.module == "special_functions":
        return (v, a_coeff, "finite_zero")
    return None


class ErfGaussianRule(BaseRule):
    """Evaluate erf/erfc exact values, symmetries, limits, derivatives, and Gaussian integrals."""

    rule_id = "special.erf"
    domain = "special_functions"
    rule_category = "special_function"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if isinstance(node, FuncCallNode) and node.name in ("erf", "erfc") and len(node.args) == 1:
            return ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions) is not None
        if (
            isinstance(node, BinaryOpNode)
            and node.op == "+"
            and isinstance(node.left, FuncCallNode)
            and isinstance(node.right, FuncCallNode)
            and {node.left.name, node.right.name} == {"erf", "erfc"}
            and ast_to_sympy(node.left.args[0], ctx.assumptions, ctx.conventions)
            == ast_to_sympy(node.right.args[0], ctx.assumptions, ctx.conventions)
        ):
            return True
        if isinstance(node, LimitNode) and isinstance(node.expr, FuncCallNode):
            return node.expr.name in ("erf", "erfc")
        if isinstance(node, DerivativeNode) and isinstance(node.expr, FuncCallNode):
            return node.expr.name in ("erf", "erfc")
        return _match_gaussian_integral(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        # 1. erf(x) + erfc(x) = 1
        if isinstance(node, BinaryOpNode) and node.op == "+":
            assert isinstance(node.left, FuncCallNode) and isinstance(node.right, FuncCallNode)
            arg_sp = ast_to_sympy(node.left.args[0], ctx.assumptions, ctx.conventions)
            assert arg_sp is not None
            eq_lx = (
                f"\\operatorname{{erf}}({fmt_sp(arg_sp)}) + "
                f"\\operatorname{{erfc}}({fmt_sp(arg_sp)}) = 1"
            )
            ver = verify_special_equality(sp.erf(arg_sp) + sp.erfc(arg_sp), sp.Integer(1))
            steps: tuple[SubstepDraft, ...] = (
                make_special_step(
                    "special.erfc.complement",
                    "rules.special.erfc.complement",
                    {"x": fmt_sp(arg_sp)},
                    to_latex(node),
                    "1",
                    eq_lx,
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=NumberNode("1"),
                explanation_key="rules.special.erfc.complement",
                explanation_params={"x": fmt_sp(arg_sp)},
                equation_line_latex=eq_lx,
                steps_override=steps,
                is_terminal=True,
            )

        # 2. Limits at +-oo
        if isinstance(node, LimitNode) and isinstance(node.expr, FuncCallNode):
            tgt = ast_to_sympy(node.target, ctx.assumptions, ctx.conventions)
            var = sp.Symbol(node.variable, real=True)
            fn_name = node.expr.name
            arg_raw = ast_to_sympy(node.expr.args[0], ctx.assumptions, ctx.conventions)
            assert arg_raw is not None and tgt is not None
            fn_sp = sp.erf if fn_name == "erf" else sp.erfc
            val = sp.limit(
                fn_sp(arg_raw.subs({s: var for s in arg_raw.free_symbols if s.name == var.name})),
                var,
                tgt,
            )
            eq_lx = f"{to_latex(node)} = {fmt_sp(val)}"
            steps = (
                make_special_step(
                    "special.erf.limit_infinity",
                    "rules.special.erf.limit_infinity",
                    {"fn": fn_name, "target": fmt_sp(tgt), "val": fmt_sp(val)},
                    to_latex(node),
                    fmt_sp(val),
                    eq_lx,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.erf.limit_infinity",
                explanation_params={"fn": fn_name, "target": fmt_sp(tgt), "val": fmt_sp(val)},
                equation_line_latex=eq_lx,
                steps_override=steps,
                is_terminal=True,
            )

        # 3. Derivative d/dx erf(g(x)) or erfc(g(x))
        if isinstance(node, DerivativeNode) and isinstance(node.expr, FuncCallNode):
            var = sp.Symbol(node.variable, real=True)
            fn_name = node.expr.name
            g_raw = ast_to_sympy(node.expr.args[0], ctx.assumptions, ctx.conventions)
            assert g_raw is not None
            g_sp = g_raw.subs({s: var for s in g_raw.free_symbols if s.name == var.name})
            fn_sp = sp.erf if fn_name == "erf" else sp.erfc
            val = sp.simplify(sp.diff(fn_sp(g_sp), var))
            ver = verify_special_derivative(fn_sp(g_sp), var, val)
            eq_lx = f"{to_latex(node)} = {fmt_sp(val)}"
            steps = (
                make_special_step(
                    "special.erf.derivative",
                    "rules.special.erf.derivative",
                    {"fn": fn_name},
                    to_latex(node),
                    fmt_sp(val),
                    eq_lx,
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.erf.derivative",
                explanation_params={"fn": fn_name},
                equation_line_latex=eq_lx,
                steps_override=steps,
                is_terminal=True,
            )

        # 4. Gaussian integrals
        g_spec = _match_gaussian_integral(node, ctx)
        if g_spec is not None:
            assert isinstance(node, IntegralNode)
            v, a_coeff, kind = g_spec
            ig_sp = ast_to_sympy(node.integrand, ctx.assumptions, ctx.conventions)
            assert ig_sp is not None
            if kind == "half_inf":
                val = sp.simplify(sp.sqrt(sp.pi / a_coeff) / 2)
                ver = verify_special_integral(ig_sp, v, sp.Integer(0), sp.oo, val)
                sub_lx = (
                    f"\\frac{{1}}{{\\sqrt{{{fmt_sp(a_coeff)}}}}} "
                    "\\int_{0}^{\\infty} e^{-u^2} \\, du"
                )
                steps = (
                    make_special_step(
                        "calculus.integral.u_substitution",
                        "rules.special.erf.gaussian_sub",
                        {"a": fmt_sp(a_coeff), "var": v.name},
                        to_latex(node),
                        sub_lx,
                        f"u = \\sqrt{{{fmt_sp(a_coeff)}}} {v.name}",
                        domain_conditions_added=(f"{fmt_sp(a_coeff)} > 0",),
                    ),
                    make_special_step(
                        "special.erf.gaussian_integral",
                        "rules.special.erf.gaussian_integral",
                        {"val": fmt_sp(val)},
                        sub_lx,
                        fmt_sp(val),
                        f"{to_latex(node)} = {fmt_sp(val)}",
                        verification=ver,
                    ),
                )
                return RuleApplication(
                    after=sp_to_ast_safe(val),
                    explanation_key="rules.special.erf.gaussian_integral",
                    explanation_params={"val": fmt_sp(val)},
                    equation_line_latex=steps[-1].equation_line_latex,
                    steps_override=steps,
                    is_terminal=True,
                )
            if kind == "full_inf":
                val = sp.simplify(sp.sqrt(sp.pi / a_coeff))
                ver = verify_special_integral(ig_sp, v, -sp.oo, sp.oo, val)
                steps = (
                    make_special_step(
                        "special.erf.gaussian_integral",
                        "rules.special.erf.gaussian_integral",
                        {"val": fmt_sp(val)},
                        to_latex(node),
                        fmt_sp(val),
                        f"{to_latex(node)} = {fmt_sp(val)}",
                        domain_conditions_added=(f"{fmt_sp(a_coeff)} > 0",),
                        verification=ver,
                    ),
                )
                return RuleApplication(
                    after=sp_to_ast_safe(val),
                    explanation_key="rules.special.erf.gaussian_integral",
                    explanation_params={"val": fmt_sp(val)},
                    equation_line_latex=steps[-1].equation_line_latex,
                    steps_override=steps,
                    is_terminal=True,
                )
            if kind == "finite_zero":
                assert node.upper is not None
                b_sp = ast_to_sympy(node.upper, ctx.assumptions, ctx.conventions)
                assert b_sp is not None
                val = sp.simplify(sp.sqrt(sp.pi / a_coeff) * sp.erf(sp.sqrt(a_coeff) * b_sp) / 2)
                ver = verify_special_integral(ig_sp, v, sp.Integer(0), b_sp, val)
                steps = (
                    make_special_step(
                        "special.erf.gaussian_integral",
                        "rules.special.erf.gaussian_integral",
                        {"val": fmt_sp(val)},
                        to_latex(node),
                        fmt_sp(val),
                        f"{to_latex(node)} = {fmt_sp(val)}",
                        verification=ver,
                    ),
                )
                return RuleApplication(
                    after=sp_to_ast_safe(val),
                    explanation_key="rules.special.erf.gaussian_integral",
                    explanation_params={"val": fmt_sp(val)},
                    equation_line_latex=steps[-1].equation_line_latex,
                    steps_override=steps,
                    is_terminal=True,
                )
            # Indefinite Gaussian
            anti = sp.simplify(sp.sqrt(sp.pi / a_coeff) * sp.erf(sp.sqrt(a_coeff) * v) / 2)
            ver = verify_special_derivative(anti, v, sp.exp(-a_coeff * v**2))
            anti_ast = sp_to_ast_safe(anti)
            with_c = BinaryOpNode("+", anti_ast, SymbolNode("C"))
            steps = (
                make_special_step(
                    "special.erf.gaussian_integral",
                    "rules.special.erf.gaussian_integral",
                    {"val": f"{fmt_sp(anti)} + C"},
                    to_latex(node),
                    f"{fmt_sp(anti)} + C",
                    f"{to_latex(node)} = {fmt_sp(anti)} + C",
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=with_c,
                explanation_key="rules.special.erf.gaussian_integral",
                explanation_params={"val": f"{fmt_sp(anti)} + C"},
                equation_line_latex=steps[-1].equation_line_latex,
                steps_override=steps,
                is_terminal=True,
            )

        # 5. Direct erf(x) / erfc(x) values & symmetries
        assert isinstance(node, FuncCallNode)
        arg_sp = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
        assert arg_sp is not None
        fn_name = node.name
        fn_sp = sp.erf if fn_name == "erf" else sp.erfc
        if arg_sp == 0:
            val = sp.Integer(0) if fn_name == "erf" else sp.Integer(1)
            ver = verify_special_equality(fn_sp(0), val)
            steps = (
                make_special_step(
                    "special.erf.value_zero",
                    "rules.special.erf.value_zero",
                    {"fn": fn_name, "val": fmt_sp(val)},
                    to_latex(node),
                    fmt_sp(val),
                    f"{to_latex(node)} = {fmt_sp(val)}",
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.erf.value_zero",
                explanation_params={"fn": fn_name, "val": fmt_sp(val)},
                equation_line_latex=steps[0].equation_line_latex,
                steps_override=steps,
                is_terminal=True,
            )
        if arg_sp in (sp.oo, -sp.oo):
            val = sp.limit(fn_sp(sp.Symbol("_t", real=True)), sp.Symbol("_t", real=True), arg_sp)
            steps = (
                make_special_step(
                    "special.erf.limit_infinity",
                    "rules.special.erf.limit_infinity",
                    {"fn": fn_name, "target": fmt_sp(arg_sp), "val": fmt_sp(val)},
                    to_latex(node),
                    fmt_sp(val),
                    f"{to_latex(node)} = {fmt_sp(val)}",
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.erf.limit_infinity",
                explanation_params={"fn": fn_name, "target": fmt_sp(arg_sp), "val": fmt_sp(val)},
                equation_line_latex=steps[0].equation_line_latex,
                steps_override=steps,
                is_terminal=True,
            )
        if fn_name == "erfc":
            val = 1 - sp.erf(arg_sp)
            ver = verify_special_equality(sp.erfc(arg_sp), val)
            steps = (
                make_special_step(
                    "special.erfc.complement",
                    "rules.special.erfc.complement",
                    {"x": fmt_sp(arg_sp)},
                    to_latex(node),
                    fmt_sp(val),
                    f"\\operatorname{{erfc}}({fmt_sp(arg_sp)}) = "
                    f"1 - \\operatorname{{erf}}({fmt_sp(arg_sp)})",
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.erfc.complement",
                explanation_params={"x": fmt_sp(arg_sp)},
                equation_line_latex=steps[0].equation_line_latex,
                steps_override=steps,
                is_terminal=True,
            )
        # Odd symmetry erf(-u) = -erf(u)
        if isinstance(node.args[0], UnaryOpNode) and node.args[0].op == "-":
            pos_sp = ast_to_sympy(node.args[0].operand, ctx.assumptions, ctx.conventions)
            assert pos_sp is not None
            val = -sp.erf(pos_sp)
            ver = verify_special_equality(sp.erf(-pos_sp), val)
            steps = (
                make_special_step(
                    "special.erf.odd_symmetry",
                    "rules.special.erf.odd_symmetry",
                    {"x": fmt_sp(pos_sp)},
                    to_latex(node),
                    fmt_sp(val),
                    f"\\operatorname{{erf}}(-{fmt_sp(pos_sp)}) = "
                    f"-\\operatorname{{erf}}({fmt_sp(pos_sp)})",
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.erf.odd_symmetry",
                explanation_params={"x": fmt_sp(pos_sp)},
                equation_line_latex=steps[0].equation_line_latex,
                steps_override=steps,
                is_terminal=True,
            )
        return RuleApplication(
            after=node,
            explanation_key="rules.special.erf.value_zero",
            explanation_params={"fn": "erf", "val": fmt_sp(arg_sp)},
            equation_line_latex=to_latex(node),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        if isinstance(before, DerivativeNode):
            var = sp.Symbol(before.variable, real=True)
            e_sp = ast_to_sympy(before.expr, ctx.assumptions, ctx.conventions)
            c_sp = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
            if e_sp is None or c_sp is None:
                return passed_special()
            return verify_special_derivative(e_sp, var, c_sp)
        if isinstance(before, IntegralNode):
            g_spec = _match_gaussian_integral(before, ctx)
            if g_spec is None:
                return passed_special()
            v, _a, kind = g_spec
            ig_sp = ast_to_sympy(before.integrand, ctx.assumptions, ctx.conventions)
            if ig_sp is None:
                return passed_special()
            if kind == "indef":
                clean = after.left if isinstance(after, BinaryOpNode) and after.op == "+" else after
                c_sp = ast_to_sympy(clean, ctx.assumptions, ctx.conventions)
                return (
                    verify_special_derivative(c_sp, v, ig_sp)
                    if c_sp is not None
                    else passed_special()
                )
            cand = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
            if cand is None:
                return passed_special()
            lo = -sp.oo if kind == "full_inf" else sp.Integer(0)
            hi = (
                sp.oo
                if kind in ("half_inf", "full_inf")
                else ast_to_sympy(before.upper, ctx.assumptions, ctx.conventions)  # type: ignore[arg-type]
            )
            return verify_special_integral(ig_sp, v, lo, hi, cand)
        return passed_special()
