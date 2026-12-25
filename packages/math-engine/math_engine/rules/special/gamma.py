"""Step-by-step Gamma function rules (recurrence, half-integers, Euler, Legendre, GAM-001)."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    ConstantNode,
    ExprNode,
    FracNode,
    FuncCallNode,
    IntegralNode,
    NumberNode,
)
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
    reduce_gamma_steps,
    sp_to_ast_safe,
)
from math_engine.verifier.special_verifier import (
    verify_special_equality,
    verify_special_integral,
)
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import VerificationResult


def _is_gamma_call(node: ExprNode) -> bool:
    return (
        isinstance(node, FuncCallNode) and node.name in ("Gamma", "gamma") and len(node.args) == 1
    )


def _match_euler_product(node: ExprNode, ctx: RuleContext) -> tuple[Any, Any] | None:
    if (
        isinstance(node, BinaryOpNode)
        and node.op == "*"
        and _is_gamma_call(node.left)
        and _is_gamma_call(node.right)
    ):
        assert isinstance(node.left, FuncCallNode) and isinstance(node.right, FuncCallNode)
        z1 = ast_to_sympy(node.left.args[0], ctx.assumptions, ctx.conventions)
        z2 = ast_to_sympy(node.right.args[0], ctx.assumptions, ctx.conventions)
        if z1 is not None and z2 is not None and sp.simplify(z1 + z2 - 1) == 0:
            return (z1, z2)
    return None


def _match_legendre_product(node: ExprNode, ctx: RuleContext) -> tuple[Any, Any] | None:
    if (
        isinstance(node, BinaryOpNode)
        and node.op == "*"
        and _is_gamma_call(node.left)
        and _is_gamma_call(node.right)
    ):
        assert isinstance(node.left, FuncCallNode) and isinstance(node.right, FuncCallNode)
        z1 = ast_to_sympy(node.left.args[0], ctx.assumptions, ctx.conventions)
        z2 = ast_to_sympy(node.right.args[0], ctx.assumptions, ctx.conventions)
        if z1 is not None and z2 is not None:
            if sp.simplify(z2 - z1 - sp.Rational(1, 2)) == 0:
                return (z1, z2)
            if sp.simplify(z1 - z2 - sp.Rational(1, 2)) == 0:
                return (z2, z1)
    return None


def _match_gamma_ratio(node: ExprNode, ctx: RuleContext) -> tuple[Any, int] | None:
    if (
        isinstance(node, FracNode)
        and _is_gamma_call(node.numerator)
        and _is_gamma_call(node.denominator)
    ):
        assert isinstance(node.numerator, FuncCallNode) and isinstance(
            node.denominator, FuncCallNode
        )
        z_top = ast_to_sympy(node.numerator.args[0], ctx.assumptions, ctx.conventions)
        z_bot = ast_to_sympy(node.denominator.args[0], ctx.assumptions, ctx.conventions)
        if z_top is not None and z_bot is not None:
            diff = sp.simplify(z_top - z_bot)
            if isinstance(diff, sp.Integer) and 1 <= int(diff) <= 10:
                return (z_bot, int(diff))
    return None


class GammaRule(BaseRule):
    """Evaluate Gamma(z), Euler reflection, Legendre duplication, and Gamma ratios step by step."""

    rule_id = "special.gamma"
    domain = "special_functions"
    rule_category = "special_function"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if _is_gamma_call(node):
            assert isinstance(node, FuncCallNode)
            return ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions) is not None
        if _match_euler_product(node, ctx) is not None:
            return True
        if _match_legendre_product(node, ctx) is not None:
            return True
        return _match_gamma_ratio(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        # 1. Euler reflection product Gamma(z)*Gamma(1-z) = pi/sin(pi z)
        euler_pair = _match_euler_product(node, ctx)
        if euler_pair is not None:
            z1, z2 = euler_pair
            val = sp.simplify(sp.pi / sp.sin(sp.pi * z1))
            ver = verify_special_equality(sp.gamma(z1) * sp.gamma(z2), val)
            before_lx = f"\\Gamma\\left({fmt_sp(z1)}\\right)\\Gamma\\left({fmt_sp(z2)}\\right)"
            sin_lx = f"\\frac{{\\pi}}{{\\sin\\left({fmt_sp(sp.pi * z1)}\\right)}}"
            steps = (
                make_special_step(
                    "special.gamma.euler_reflection",
                    "rules.special.gamma.euler_reflection",
                    {"z": fmt_sp(z1), "one_minus_z": fmt_sp(z2)},
                    before_lx,
                    sin_lx,
                    f"{before_lx} = {sin_lx} = {fmt_sp(val)}",
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.gamma.euler_reflection",
                explanation_params={"z": fmt_sp(z1), "one_minus_z": fmt_sp(z2)},
                equation_line_latex=steps[0].equation_line_latex,
                steps_override=steps,
                is_terminal=True,
            )

        # 2. Legendre duplication Gamma(z)*Gamma(z+1/2) = 2^{1-2z} sqrt(pi) Gamma(2z)
        leg_pair = _match_legendre_product(node, ctx)
        if leg_pair is not None:
            z, z_half = leg_pair
            val = sp.simplify(2 ** (1 - 2 * z) * sp.sqrt(sp.pi) * sp.gamma(2 * z))
            ver = verify_special_equality(sp.gamma(z) * sp.gamma(z_half), val)
            before_lx = f"\\Gamma\\left({fmt_sp(z)}\\right)\\Gamma\\left({fmt_sp(z_half)}\\right)"
            eq_lx = (
                f"{before_lx} = 2^{{1 - 2({fmt_sp(z)})}}\\sqrt{{\\pi}}"
                f"\\Gamma\\left({fmt_sp(2 * z)}\\right) = {fmt_sp(val)}"
            )
            steps = (
                make_special_step(
                    "special.gamma.legendre_duplication",
                    "rules.special.gamma.legendre_duplication",
                    {"z": fmt_sp(z)},
                    before_lx,
                    fmt_sp(val),
                    eq_lx,
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.gamma.legendre_duplication",
                explanation_params={"z": fmt_sp(z)},
                equation_line_latex=eq_lx,
                steps_override=steps,
                is_terminal=True,
            )

        # 3. Ratio Gamma(z + k) / Gamma(z)
        ratio = _match_gamma_ratio(node, ctx)
        if ratio is not None:
            z, k = ratio
            factors = [sp.simplify(z + j) for j in range(k)]
            val = sp.expand(sp.prod(factors))
            f_lx = " \\cdot ".join(f"\\left({fmt_sp(f)}\\right)" for f in factors)
            before_lx = (
                f"\\frac{{\\Gamma\\left({fmt_sp(z + k)}\\right)}}"
                f"{{\\Gamma\\left({fmt_sp(z)}\\right)}}"
            )
            ver = verify_special_equality(sp.gamma(z + k) / sp.gamma(z), val)
            steps = (
                make_special_step(
                    "special.gamma.recurrence",
                    "rules.special.gamma.recurrence",
                    {"z": fmt_sp(z)},
                    before_lx,
                    fmt_sp(val),
                    f"{before_lx} = {f_lx} = {fmt_sp(val)}",
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.gamma.recurrence",
                explanation_params={"z": fmt_sp(z)},
                equation_line_latex=steps[0].equation_line_latex,
                steps_override=steps,
                is_terminal=True,
            )

        # 4. Single Gamma(z)
        assert isinstance(node, FuncCallNode)
        z_raw = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
        assert z_raw is not None
        z_s = sp.simplify(z_raw)
        if z_s.is_integer and z_s <= 0:
            raise DomainRuleError(
                code="GAMMA_POLE",
                message_key="errors.special.gamma_pole",
                message_params={"z": fmt_sp(z_s)},
                detail=f"Gamma function has a simple pole at non-positive integer z = {z_s}.",
            )

        # Symbolic Gamma(n + 1) -> n * Gamma(n)
        if isinstance(z_s, sp.Add) and sp.Integer(1) in z_s.args and z_s.free_symbols:
            n_part = sp.simplify(z_s - 1)
            val = n_part * sp.gamma(n_part)
            eq_lx = (
                f"\\Gamma\\left({fmt_sp(z_s)}\\right) = "
                f"\\left({fmt_sp(n_part)}\\right)\\Gamma\\left({fmt_sp(n_part)}\\right)"
            )
            ver = verify_special_equality(sp.gamma(z_s), val)
            steps = (
                make_special_step(
                    "special.gamma.recurrence",
                    "rules.special.gamma.recurrence",
                    {"z": fmt_sp(n_part)},
                    to_latex(node),
                    fmt_sp(val),
                    eq_lx,
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.gamma.recurrence",
                explanation_params={"z": fmt_sp(n_part)},
                equation_line_latex=eq_lx,
                steps_override=steps,
                is_terminal=True,
            )

        val, g_steps = reduce_gamma_steps(z_s)
        return RuleApplication(
            after=sp_to_ast_safe(val),
            explanation_key=g_steps[-1].explanation_key,
            explanation_params=g_steps[-1].explanation_params,
            equation_line_latex=g_steps[-1].equation_line_latex,
            steps_override=tuple(g_steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        lhs = ast_to_sympy(before, ctx.assumptions, ctx.conventions)
        rhs = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if lhs is None or rhs is None:
            return passed_special()
        return verify_special_equality(lhs, rhs)


def _match_gamma_integral(node: ExprNode, ctx: RuleContext) -> tuple[sp.Symbol, Any, Any] | None:
    """Match int_0^oo x^p e^{-a x} dx, returning (var, p, a)."""
    if not isinstance(node, IntegralNode):
        return None
    if not (
        isinstance(node.lower, NumberNode)
        and node.lower.value == "0"
        and isinstance(node.upper, ConstantNode)
        and node.upper.name == "infty"
    ):
        return None
    ig_raw = ast_to_sympy(node.integrand, ctx.assumptions, ctx.conventions)
    if ig_raw is None:
        return None
    v = sp.Symbol(node.variable, positive=True)
    ig = sp.simplify(ig_raw.subs({s: v for s in ig_raw.free_symbols if s.name == node.variable}))
    exp_terms = list(ig.atoms(sp.exp))
    if len(exp_terms) != 1:
        return None
    exp_node = exp_terms[0]
    exp_arg = sp.expand(exp_node.args[0])
    if not exp_arg.is_polynomial(v) or sp.Poly(exp_arg, v).degree() != 1:
        return None
    poly = sp.Poly(exp_arg, v)
    if poly.nth(0) != 0:
        return None
    a_coeff = sp.simplify(-poly.nth(1))
    if v in a_coeff.free_symbols:
        return None
    # Reject negative numeric a
    if a_coeff.is_real is True and a_coeff <= 0:
        return None
    rest = sp.simplify(ig / exp_node)
    if rest == 1:
        p_val: Any = sp.Integer(0)
    elif rest == v:
        p_val = sp.Integer(1)
    elif isinstance(rest, sp.Pow) and rest.base == v and v not in rest.exp.free_symbols:
        p_val = sp.simplify(rest.exp)
    else:
        return None
    if p_val.is_real is True and p_val <= -1:
        return None
    if p_val == 0 and ctx.module != "special_functions":
        return None
    return (v, p_val, a_coeff)


class GammaIntegralRule(BaseRule):
    """Evaluate GAM-001 style integrals int_0^oo x^p e^{-ax} dx = Gamma(p+1) / a^{p+1}."""

    rule_id = "special.gamma.integral"
    domain = "special_functions"
    rule_category = "special_function"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return _match_gamma_integral(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        assert isinstance(node, IntegralNode)
        spec = _match_gamma_integral(node, ctx)
        assert spec is not None
        v, p_val, a_coeff = spec
        z_val = sp.simplify(p_val + 1)
        g_val, g_steps = reduce_gamma_steps(z_val)
        final_val = sp.simplify(g_val / (a_coeff**z_val))
        ig_sp = ast_to_sympy(node.integrand, ctx.assumptions, ctx.conventions)
        assert ig_sp is not None
        ver = verify_special_integral(ig_sp, v, sp.Integer(0), sp.oo, final_val)

        steps: list[SubstepDraft] = []
        if a_coeff != 1:
            u = sp.Symbol("u", positive=True)
            coeff_pull = sp.simplify(1 / (a_coeff**z_val))
            a_lx = fmt_sp(a_coeff)
            p_lx = fmt_sp(p_val)
            pull_lx = fmt_sp(coeff_pull)
            sub_int_lx = (
                f"\\int_{{0}}^{{\\infty}} \\left(\\frac{{u}}{{{a_lx}}}\\right)^{{{p_lx}}} "
                f"e^{{-u}} \\frac{{du}}{{{a_lx}}}"
            )
            factored_int_lx = f"{pull_lx} \\int_{{0}}^{{\\infty}} u^{{{p_lx}}} e^{{-u}} \\, du"
            sub_steps = (
                make_special_step(
                    "algebra.solve_substitution_var",
                    "rules.special.gamma.sub_var",
                    {"a": a_lx, "var": v.name},
                    f"u = {a_lx} {v.name}",
                    f"{v.name} = \\frac{{u}}{{{a_lx}}}",
                    f"u = {a_lx} {v.name} \\implies {v.name} = \\frac{{u}}{{{a_lx}}}, "
                    f"\\; d{v.name} = \\frac{{du}}{{{a_lx}}}",
                    granularity_min="detailed",
                ),
            )
            steps.append(
                make_special_step(
                    "calculus.integral.u_substitution",
                    "rules.special.gamma.u_sub",
                    {"a": a_lx, "var": v.name},
                    to_latex(node),
                    sub_int_lx,
                    f"u = {a_lx} {v.name}, \\; d{v.name} = \\frac{{du}}{{{a_lx}}}",
                    domain_conditions_added=(f"{a_lx} > 0",),
                    substeps=sub_steps,
                )
            )
            steps.append(
                make_special_step(
                    "calculus.integral.pull_constant",
                    "rules.special.gamma.pull_constant",
                    {"constant": pull_lx},
                    sub_int_lx,
                    factored_int_lx,
                    factored_int_lx,
                )
            )
            steps.append(
                make_special_step(
                    "special.gamma.definition_integral",
                    "rules.special.gamma.definition_integral",
                    {"z": fmt_sp(z_val), "exponent": p_lx},
                    factored_int_lx,
                    f"{pull_lx} \\Gamma\\left({fmt_sp(z_val)}\\right)",
                    f"{pull_lx} \\Gamma\\left({fmt_sp(z_val)}\\right)",
                    domain_conditions_added=(f"\\operatorname{{Re}}({fmt_sp(z_val)}) > 0",),
                )
            )
            _ = u
        else:
            p_lx = fmt_sp(p_val)
            z_lx = fmt_sp(z_val)
            steps.append(
                make_special_step(
                    "special.gamma.definition_integral",
                    "rules.special.gamma.definition_integral",
                    {"z": z_lx, "exponent": p_lx},
                    to_latex(node),
                    f"\\Gamma\\left({z_lx}\\right)",
                    f"\\int_{{0}}^{{\\infty}} {v.name}^{{{p_lx}}} e^{{-{v.name}}} \\, d{v.name} "
                    f"= \\Gamma\\left({z_lx}\\right)",
                    domain_conditions_added=(f"\\operatorname{{Re}}({z_lx}) > 0",),
                )
            )

        steps.extend(g_steps)
        steps.append(
            make_special_step(
                "special.gamma.simplify",
                "rules.special.gamma.simplify",
                {"val": fmt_sp(final_val)},
                steps[-1].after_latex,
                fmt_sp(final_val),
                f"{to_latex(node)} = {fmt_sp(final_val)}",
                verification=ver,
            )
        )
        return RuleApplication(
            after=sp_to_ast_safe(final_val),
            explanation_key="rules.special.gamma.simplify",
            explanation_params={"val": fmt_sp(final_val)},
            equation_line_latex=f"{to_latex(node)} = {fmt_sp(final_val)}",
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        spec = _match_gamma_integral(before, ctx)
        if spec is None:
            return passed_special()
        assert isinstance(before, IntegralNode)
        ig_sp = ast_to_sympy(before.integrand, ctx.assumptions, ctx.conventions)
        cand = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if ig_sp is None or cand is None:
            return VerificationResult(
                method="special_mpmath_50",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        return verify_special_integral(ig_sp, spec[0], sp.Integer(0), sp.oo, cand)
