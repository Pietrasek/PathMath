"""Trig power identities and trig substitutions (sqrt(a^2 +/- x^2), sqrt(x^2 - a^2))."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    ExprNode,
    FracNode,
    FuncCallNode,
    IntegralNode,
    NumberNode,
    SymbolNode,
)
from math_engine.rules.algebra._helpers import (
    extract_exact_int,
    format_sympy_latex,
    passed_symbolic,
)
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    SubstepDraft,
    replace_first_matching,
)
from math_engine.rules.calculus_1d.integrals.table import is_elementary_expr, wrap_bounds
from math_engine.verifier.integral_verifier import verify_integral_step
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import VerificationResult


def _match_trig_power_identity(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
    if not isinstance(node, IntegralNode):
        return None
    ig = node.integrand
    var = node.variable
    if not (
        isinstance(ig, BinaryOpNode)
        and ig.op == "^"
        and extract_exact_int(ig.right) == 2
        and isinstance(ig.left, FuncCallNode)
        and len(ig.left.args) == 1
        and isinstance(ig.left.args[0], SymbolNode)
        and ig.left.args[0].name == var
    ):
        return None
    fn_name = ig.left.name
    two_x = BinaryOpNode("*", NumberNode("2"), SymbolNode(var))
    if fn_name == "sin":
        rewritten: ExprNode = FracNode(
            BinaryOpNode("-", NumberNode("1"), FuncCallNode("cos", (two_x,))), NumberNode("2")
        )
        identity = r"\sin^2(x) = \frac{1 - \cos(2x)}{2}"
    elif fn_name == "cos":
        rewritten = FracNode(
            BinaryOpNode("+", NumberNode("1"), FuncCallNode("cos", (two_x,))), NumberNode("2")
        )
        identity = r"\cos^2(x) = \frac{1 + \cos(2x)}{2}"
    elif fn_name == "tan":
        rewritten = BinaryOpNode(
            "-",
            FracNode(
                NumberNode("1"),
                BinaryOpNode("^", FuncCallNode("cos", (SymbolNode(var),)), NumberNode("2")),
            ),
            NumberNode("1"),
        )
        identity = r"\tan^2(x) = \frac{1}{\cos^2(x)} - 1"
    else:
        return None
    return (
        IntegralNode(rewritten, var, node.lower, node.upper),
        {"fn": fn_name, "identity": identity},
    )


class TrigPowerIdentityRule(BaseRule):
    """Rewrite sin^2(x), cos^2(x), tan^2(x) using half-angle / Pythagorean identities."""

    rule_id = "calculus.integral.trig_identity"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "transform"
    priority = 121
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, _match_trig_power_identity, descend_into_limit=True)
            is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_trig_power_identity, descend_into_limit=True)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.trig_identity",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)


def _match_trig_sub(
    node: IntegralNode, ctx: RuleContext
) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
    f_sp = ast_to_sympy(node.integrand, ctx.assumptions, ctx.conventions)
    if f_sp is None:
        return None
    sq_atoms = [p for p in f_sp.atoms(sp.Pow) if p.exp in (sp.Rational(1, 2), sp.Rational(-1, 2))]
    if not sq_atoms:
        return None
    var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
    theta = sp.Symbol("theta", real=True)

    sub_expr = None
    a_val = None
    sub_kind = ""
    for pw in sorted(sq_atoms, key=str):
        rad = sp.expand(pw.base)
        if not rad.is_polynomial(var):
            continue
        poly = sp.Poly(rad, var)
        if poly.degree() != 2:
            continue
        c2, c1, c0 = poly.all_coeffs()
        if c1 != 0 or c2 == 0 or c0 == 0:
            continue
        if c2 < 0 and c0 > 0:
            # sqrt(a^2 - b^2 x^2) -> handle unit coeff b=1
            if c2 == -1:
                a_val = sp.simplify(sp.sqrt(c0))
                sub_expr = a_val * sp.sin(theta)
                sub_kind = f"{var.name} = {format_sympy_latex(a_val)}\\sin\\theta"
                break
        elif c2 > 0 and c0 > 0 and c2 == 1:
            a_val = sp.simplify(sp.sqrt(c0))
            sub_expr = a_val * sp.tan(theta)
            sub_kind = f"{var.name} = {format_sympy_latex(a_val)}\\tan\\theta"
            break
        elif c2 > 0 and c0 < 0 and c2 == 1:
            a_val = sp.simplify(sp.sqrt(-c0))
            sub_expr = a_val / sp.cos(theta)
            sub_kind = f"{var.name} = {format_sympy_latex(a_val)}\\sec\\theta"
            break

    if sub_expr is None or a_val is None:
        return None

    dx_dtheta = sp.diff(sub_expr, theta)
    integrand_theta = sp.trigsimp(f_sp.subs(var, sub_expr) * dx_dtheta)
    integrand_theta = sp.trigsimp(
        sp.powdenest(integrand_theta, force=True).replace(sp.Abs, lambda e: e)
    )
    anti_theta = sp.integrate(integrand_theta, theta)
    if not is_elementary_expr(anti_theta):
        return None
    anti_x = sp.simplify(sp.integrate(f_sp, var))
    if not is_elementary_expr(anti_x):
        return None
    anti_ast = sympy_to_ast(anti_x)
    if anti_ast is None:
        return None

    substeps = [
        SubstepDraft(
            rule_id="calculus.integral.trig_sub_choose",
            rule_category="integration",
            granularity_min="detailed",
            explanation_key="rules.calculus.integral.trig_sub_choose",
            explanation_params={"sub": sub_kind},
            before_latex=to_latex(node),
            after_latex=f"{sub_kind},\\; d{var.name} = {format_sympy_latex(dx_dtheta)}\\,d\\theta",
            equation_line_latex=(
                f"{sub_kind},\\quad d{var.name} = {format_sympy_latex(dx_dtheta)}\\,d\\theta"
            ),
            verification=passed_symbolic(),
        ),
        SubstepDraft(
            rule_id="calculus.integral.trig_sub_integrate",
            rule_category="integration",
            granularity_min="detailed",
            explanation_key="rules.calculus.integral.trig_sub_integrate",
            explanation_params={"result": format_sympy_latex(anti_theta)},
            before_latex=f"\\int {format_sympy_latex(integrand_theta)}\\,d\\theta",
            after_latex=format_sympy_latex(anti_theta),
            equation_line_latex=(
                f"\\int {format_sympy_latex(integrand_theta)}\\,d\\theta = "
                f"{format_sympy_latex(anti_theta)}"
            ),
            verification=passed_symbolic(),
        ),
        SubstepDraft(
            rule_id="calculus.integral.trig_sub_backsub",
            rule_category="integration",
            granularity_min="detailed",
            explanation_key="rules.calculus.integral.trig_sub_backsub",
            explanation_params={"var": var.name},
            before_latex=format_sympy_latex(anti_theta),
            after_latex=format_sympy_latex(anti_x),
            equation_line_latex=f"{format_sympy_latex(anti_theta)} = {format_sympy_latex(anti_x)}",
            verification=passed_symbolic(),
        ),
    ]
    return (wrap_bounds(anti_ast, node), substeps, {"sub": sub_kind})


class TrigSubstitutionRule(BaseRule):
    """Apply trigonometric substitution for sqrt(a^2 - x^2), sqrt(a^2 + x^2), sqrt(x^2 - a^2)."""

    rule_id = "calculus.integral.trig_substitution"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "transform"
    priority = 117
    granularity_min = "standard"

    def _rewriter(self, ctx: RuleContext):  # type: ignore[no-untyped-def]
        def _inner(
            node: ExprNode,
        ) -> tuple[ExprNode, tuple[list[SubstepDraft], dict[str, str]]] | None:
            if not isinstance(node, IntegralNode):
                return None
            found = _match_trig_sub(node, ctx)
            if found is None:
                return None
            return (found[0], (found[1], found[2]))

        return _inner

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, self._rewriter(ctx), descend_into_limit=True) is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, self._rewriter(ctx), descend_into_limit=True)
        assert hit is not None
        new_node, (substeps, params) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.trig_substitution",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)
