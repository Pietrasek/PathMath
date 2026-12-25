"""Step-by-step Riemann zeta function rules (pole at s=1, Bernoulli values, trivial zeros)."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import ExprNode, FuncCallNode
from math_engine.rules.base import (
    BaseRule,
    DomainRuleError,
    RuleApplication,
    RuleContext,
    SubstepDraft,
)
from math_engine.rules.special._helpers import (
    fmt_sp,
    make_special_step,
    passed_special,
    sp_to_ast_safe,
)
from math_engine.verifier.special_verifier import verify_special_equality
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import VerificationResult


class ZetaRule(BaseRule):
    """Evaluate Riemann zeta(s) at integers via Bernoulli numbers; reject pole s=1."""

    rule_id = "special.zeta"
    domain = "special_functions"
    rule_category = "special_function"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if not isinstance(node, FuncCallNode) or node.name != "zeta" or len(node.args) != 1:
            return False
        s_sp = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
        return s_sp is not None and s_sp.is_integer is True

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        assert isinstance(node, FuncCallNode)
        s_raw = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
        assert s_raw is not None
        s_int = int(sp.simplify(s_raw))

        if s_int == 1:
            raise DomainRuleError(
                code="ZETA_POLE",
                message_key="errors.special.zeta_pole",
                message_params={"s": "1"},
                detail=(
                    "Riemann zeta function has a simple pole at s = 1 "
                    "(Dirichlet series converges for Re(s) > 1)."
                ),
            )

        if s_int > 1 and s_int % 2 == 0:
            k = s_int // 2
            b_val = sp.bernoulli(s_int)
            val = sp.simplify(
                ((-1) ** (k + 1) * (2 * sp.pi) ** s_int * b_val) / (2 * sp.factorial(s_int))
            )
            ver = verify_special_equality(sp.zeta(s_int), val)
            formula_lx = (
                f"\\zeta({s_int}) = \\frac{{(-1)^{{{k + 1}}} B_{{{s_int}}} (2\\pi)^{{{s_int}}}}}"
                f"{{2 \\cdot {s_int}!}} = {fmt_sp(val)}"
            )
            steps: tuple[SubstepDraft, ...] = (
                make_special_step(
                    "special.zeta.series_domain",
                    "rules.special.zeta.series_domain",
                    {"s": str(s_int)},
                    to_latex(node),
                    f"\\sum_{{n=1}}^{{\\infty}} \\frac{{1}}{{n^{{{s_int}}}}}",
                    f"\\zeta({s_int}) = \\sum_{{n=1}}^{{\\infty}} \\frac{{1}}{{n^{{{s_int}}}}}, "
                    "\\quad \\operatorname{Re}(s) > 1",
                    domain_conditions_added=("\\operatorname{Re}(s) > 1",),
                ),
                make_special_step(
                    "special.zeta.even_bernoulli",
                    "rules.special.zeta.even_bernoulli",
                    {"s": str(s_int), "bernoulli": fmt_sp(b_val)},
                    f"\\zeta({s_int})",
                    fmt_sp(val),
                    formula_lx,
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.zeta.even_bernoulli",
                explanation_params={"s": str(s_int), "bernoulli": fmt_sp(b_val)},
                equation_line_latex=formula_lx,
                steps_override=steps,
                is_terminal=True,
            )

        if s_int == 0:
            val = sp.Rational(-1, 2)
            ver = verify_special_equality(sp.zeta(0), val)
            steps = (
                make_special_step(
                    "special.zeta.analytic_continuation_zero",
                    "rules.special.zeta.analytic_continuation_zero",
                    {},
                    "\\zeta(0)",
                    "-\\frac{1}{2}",
                    "\\zeta(0) = -\\frac{1}{2}",
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.zeta.analytic_continuation_zero",
                explanation_params={},
                equation_line_latex="\\zeta(0) = -\\frac{1}{2}",
                steps_override=steps,
                is_terminal=True,
            )

        if s_int < 0 and s_int % 2 == 0:
            val = sp.Integer(0)
            ver = verify_special_equality(sp.zeta(s_int), val)
            steps = (
                make_special_step(
                    "special.zeta.trivial_zero",
                    "rules.special.zeta.trivial_zero",
                    {"s": str(s_int)},
                    f"\\zeta({s_int})",
                    "0",
                    f"\\zeta({s_int}) = 0",
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.zeta.trivial_zero",
                explanation_params={"s": str(s_int)},
                equation_line_latex=f"\\zeta({s_int}) = 0",
                steps_override=steps,
                is_terminal=True,
            )

        # Negative odd integers: zeta(-n) = -B_{n+1} / (n+1)
        n_pos = -s_int
        b_next = sp.bernoulli(n_pos + 1)
        val = sp.simplify(-b_next / (n_pos + 1))
        ver = verify_special_equality(sp.zeta(s_int), val)
        eq_lx = (
            f"\\zeta({s_int}) = -\\frac{{B_{{{n_pos + 1}}}}}{{{n_pos + 1}}} = "
            f"-\\frac{{{fmt_sp(b_next)}}}{{{n_pos + 1}}} = {fmt_sp(val)}"
        )
        steps = (
            make_special_step(
                "special.zeta.negative_bernoulli",
                "rules.special.zeta.negative_bernoulli",
                {"s": str(s_int), "n": str(n_pos + 1), "bernoulli": fmt_sp(b_next)},
                f"\\zeta({s_int})",
                fmt_sp(val),
                eq_lx,
                verification=ver,
            ),
        )
        return RuleApplication(
            after=sp_to_ast_safe(val),
            explanation_key="rules.special.zeta.negative_bernoulli",
            explanation_params={"s": str(s_int), "n": str(n_pos + 1), "bernoulli": fmt_sp(b_next)},
            equation_line_latex=eq_lx,
            steps_override=steps,
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        if not isinstance(before, FuncCallNode) or len(before.args) != 1:
            return passed_special()
        s_sp = ast_to_sympy(before.args[0], ctx.assumptions, ctx.conventions)
        c_sp = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if s_sp is None or c_sp is None:
            return passed_special()
        return verify_special_equality(sp.zeta(s_sp), c_sp)
