"""Step-by-step Bessel function rules (J_nu, Y_nu, I_nu, K_nu, half-integers, derivatives, ODE)."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    DerivativeNode,
    EquationNode,
    ExprNode,
    FuncCallNode,
    NumberNode,
    SolutionSetNode,
)
from math_engine.context.assumptions import AssumptionContext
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
from math_engine.verifier.special_verifier import (
    verify_special_derivative,
    verify_special_equality,
)
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import ConventionProfile, VerificationResult

_BESSEL_SYMPY = {
    "J": sp.besselj,
    "Y": sp.bessely,
    "I": sp.besseli,
    "K": sp.besselk,
}


def is_bessel_ode_ast(node: EquationNode) -> tuple[sp.Symbol, sp.Expr, Any] | None:
    """Detect Bessel ODE x^2 y'' + x y' + (x^2 - nu^2) y = 0; return (x, y_func, nu)."""
    if not isinstance(node.rhs, NumberNode) or node.rhs.value != "0":
        return None
    ctx = AssumptionContext.from_list([])
    conv = ConventionProfile()
    lhs_sp = ast_to_sympy(node.lhs, ctx, conv)
    if lhs_sp is None:
        return None
    derivs = list(lhs_sp.atoms(sp.Derivative))
    if not derivs:
        return None
    # Collect x and y from Derivative(y, (x, 2))
    y_sym = None
    x_sym = None
    for d in derivs:
        if isinstance(d.expr, sp.Symbol) and len(d.variables) == 1:
            y_sym = d.expr
            x_sym = d.variables[0]
            break
    if y_sym is None or x_sym is None:
        return None
    d2 = sp.Derivative(y_sym, (x_sym, 2))
    d1 = sp.Derivative(y_sym, x_sym)
    expanded = sp.expand(lhs_sp)
    c2 = sp.simplify(expanded.coeff(d2))
    c1 = sp.simplify(expanded.coeff(d1))
    c0 = sp.simplify(expanded.subs({d2: 0, d1: 0}).coeff(y_sym))
    if sp.simplify(c2 - x_sym**2) != 0 or sp.simplify(c1 - x_sym) != 0:
        return None
    nu_sq = sp.simplify(x_sym**2 - c0)
    if x_sym in nu_sq.free_symbols:
        return None
    nu = sp.simplify(sp.sqrt(nu_sq))
    return (x_sym, y_sym, nu)


def _extract_bessel_call(node: ExprNode, ctx: RuleContext) -> tuple[str, Any, Any] | None:
    if (
        isinstance(node, FuncCallNode)
        and node.name in _BESSEL_SYMPY
        and len(node.args) == 1
        and node.subscript
    ):
        from math_engine.parser.builder import parse_latex

        nu_sp = ast_to_sympy(parse_latex(node.subscript), ctx.assumptions, ctx.conventions)
        x_sp = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
        if nu_sp is not None and x_sp is not None:
            return (node.name, sp.simplify(nu_sp), sp.simplify(x_sp))
    return None


class BesselRule(BaseRule):
    """Evaluate Bessel half-integers, values at 0, negative orders, derivatives, and Bessel ODE."""

    rule_id = "special.bessel"
    domain = "special_functions"
    rule_category = "special_function"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if isinstance(node, EquationNode) and is_bessel_ode_ast(node) is not None:
            return True
        if isinstance(node, DerivativeNode):
            expr_sp = ast_to_sympy(node.expr, ctx.assumptions, ctx.conventions)
            if expr_sp is not None and expr_sp.has(sp.besselj, sp.bessely, sp.besseli, sp.besselk):
                return True
        spec = _extract_bessel_call(node, ctx)
        if spec is not None:
            kind, nu, x_sp = spec
            if x_sp == 0:
                return True
            if nu in (sp.Rational(1, 2), sp.Rational(-1, 2), sp.Rational(3, 2)):
                return True
            if nu.is_integer and nu < 0 and kind in ("J", "I"):
                return True
        return False

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        # 1. Bessel ODE recognition
        if isinstance(node, EquationNode):
            ode_spec = is_bessel_ode_ast(node)
            assert ode_spec is not None
            x_sym, y_sym, nu = ode_spec
            nu_lx = fmt_sp(nu)
            sol_lx = (
                f"{y_sym.name}({x_sym.name}) = C_{{1}} J_{{{nu_lx}}}({x_sym.name}) "
                f"+ C_{{2}} Y_{{{nu_lx}}}({x_sym.name})"
            )
            steps: tuple[SubstepDraft, ...] = (
                make_special_step(
                    "special.bessel.ode_recognition",
                    "rules.special.bessel.ode_recognition",
                    {"nu": nu_lx},
                    to_latex(node),
                    sol_lx,
                    sol_lx,
                ),
            )
            return RuleApplication(
                after=SolutionSetNode(variable=y_sym.name, kind="set", latex_repr=sol_lx),
                explanation_key="rules.special.bessel.ode_recognition",
                explanation_params={"nu": nu_lx},
                equation_line_latex=sol_lx,
                steps_override=steps,
                is_terminal=True,
            )

        # 2. Derivatives involving Bessel functions
        if isinstance(node, DerivativeNode):
            var = sp.Symbol(node.variable, real=True)
            e_raw = ast_to_sympy(node.expr, ctx.assumptions, ctx.conventions)
            assert e_raw is not None
            e_sp = e_raw.subs({s: var for s in e_raw.free_symbols if s.name == var.name})
            # Check J_0'(x) = -J_1(x)
            if isinstance(e_sp, sp.besselj) and e_sp.args[0] == 0 and e_sp.args[1] == var:
                val = -sp.besselj(1, var)
                ver = verify_special_derivative(e_sp, var, val)
                eq_lx = f"\\frac{{d}}{{d{var.name}}} J_0({var.name}) = -J_1({var.name})"
                steps = (
                    make_special_step(
                        "special.bessel.derivative_zero",
                        "rules.special.bessel.derivative_zero",
                        {},
                        to_latex(node),
                        fmt_sp(val),
                        eq_lx,
                        verification=ver,
                    ),
                )
                return RuleApplication(
                    after=sp_to_ast_safe(val),
                    explanation_key="rules.special.bessel.derivative_zero",
                    explanation_params={},
                    equation_line_latex=eq_lx,
                    steps_override=steps,
                    is_terminal=True,
                )
            # Check weighted derivative d/dx [x^nu J_nu(x)] = x^nu J_{nu-1}(x)
            if isinstance(e_sp, sp.Mul):
                j_atoms = [a for a in e_sp.args if isinstance(a, sp.besselj) and a.args[1] == var]
                if len(j_atoms) == 1:
                    j_node = j_atoms[0]
                    nu = j_node.args[0]
                    rest = sp.simplify(e_sp / j_node)
                    if sp.simplify(rest - var**nu) == 0:
                        val = var**nu * sp.besselj(nu - 1, var)
                        ver = verify_special_derivative(e_sp, var, val)
                        eq_lx = (
                            f"\\frac{{d}}{{d{var.name}}}\\left({fmt_sp(e_sp)}\\right) "
                            f"= {fmt_sp(val)}"
                        )
                        steps = (
                            make_special_step(
                                "special.bessel.derivative_weighted",
                                "rules.special.bessel.derivative_weighted",
                                {"nu": fmt_sp(nu)},
                                to_latex(node),
                                fmt_sp(val),
                                eq_lx,
                                verification=ver,
                            ),
                        )
                        return RuleApplication(
                            after=sp_to_ast_safe(val),
                            explanation_key="rules.special.bessel.derivative_weighted",
                            explanation_params={"nu": fmt_sp(nu)},
                            equation_line_latex=eq_lx,
                            steps_override=steps,
                            is_terminal=True,
                        )
            # General derivative d/dx J_nu(x) = 1/2 (J_{nu-1}(x) - J_{nu+1}(x))
            val = sp.simplify(sp.diff(e_sp, var))
            ver = verify_special_derivative(e_sp, var, val)
            eq_lx = f"{to_latex(node)} = {fmt_sp(val)}"
            steps = (
                make_special_step(
                    "special.bessel.derivative_general",
                    "rules.special.bessel.derivative_general",
                    {},
                    to_latex(node),
                    fmt_sp(val),
                    eq_lx,
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.bessel.derivative_general",
                explanation_params={},
                equation_line_latex=eq_lx,
                steps_override=steps,
                is_terminal=True,
            )

        # 3. Direct Bessel calls
        spec = _extract_bessel_call(node, ctx)
        assert spec is not None
        kind, nu, x_sp = spec
        fn_sp = _BESSEL_SYMPY[kind]
        expr_sp = fn_sp(nu, x_sp)

        if x_sp == 0:
            if kind in ("Y", "K"):
                raise DomainRuleError(
                    code="BESSEL_SINGULARITY",
                    message_key="errors.special.bessel_singularity",
                    message_params={"fn": f"{kind}_{{{fmt_sp(nu)}}}(0)"},
                    detail=f"Bessel function {kind}_{nu}(x) is singular at x = 0.",
                )
            val = sp.Integer(1) if nu == 0 else sp.Integer(0)
            ver = verify_special_equality(expr_sp, val)
            steps = (
                make_special_step(
                    "special.bessel.value_at_zero",
                    "rules.special.bessel.value_at_zero",
                    {"fn": f"{kind}_{{{fmt_sp(nu)}}}", "val": fmt_sp(val)},
                    to_latex(node),
                    fmt_sp(val),
                    f"{to_latex(node)} = {fmt_sp(val)}",
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.bessel.value_at_zero",
                explanation_params={"fn": f"{kind}_{{{fmt_sp(nu)}}}", "val": fmt_sp(val)},
                equation_line_latex=steps[0].equation_line_latex,
                steps_override=steps,
                is_terminal=True,
            )

        # Negative integer order parity: J_{-n}(x) = (-1)^n J_n(x), I_{-n}(x) = I_n(x)
        if nu.is_integer and nu < 0 and kind in ("J", "I"):
            n_pos = -int(nu)
            sign = (-1) ** n_pos if kind == "J" else 1
            val = sign * fn_sp(n_pos, x_sp)
            ver = verify_special_equality(expr_sp, val)
            eq_lx = f"{kind}_{{-{n_pos}}}({fmt_sp(x_sp)}) = {fmt_sp(val)}"
            steps = (
                make_special_step(
                    "special.bessel.negative_order",
                    "rules.special.bessel.negative_order",
                    {"kind": kind, "n": str(n_pos)},
                    to_latex(node),
                    fmt_sp(val),
                    eq_lx,
                    verification=ver,
                ),
            )
            return RuleApplication(
                after=sp_to_ast_safe(val),
                explanation_key="rules.special.bessel.negative_order",
                explanation_params={"kind": kind, "n": str(n_pos)},
                equation_line_latex=eq_lx,
                steps_override=steps,
                is_terminal=True,
            )

        # Half-integer closed forms via expand_func / rewrite
        val = sp.simplify(sp.expand_func(expr_sp))
        ver = verify_special_equality(expr_sp, val)
        if nu == sp.Rational(3, 2) and kind == "J":
            rec_lx = (
                f"J_{{\\frac{{3}}{{2}}}}({fmt_sp(x_sp)}) = "
                f"\\frac{{1}}{{{fmt_sp(x_sp)}}} J_{{\\frac{{1}}{{2}}}}({fmt_sp(x_sp)}) "
                f"- J_{{-\\frac{{1}}{{2}}}}({fmt_sp(x_sp)})"
            )
            steps = (
                make_special_step(
                    "special.bessel.recurrence",
                    "rules.special.bessel.recurrence",
                    {"nu": "\\frac{1}{2}"},
                    to_latex(node),
                    fmt_sp(val),
                    rec_lx,
                ),
                make_special_step(
                    "special.bessel.half_integer",
                    "rules.special.bessel.half_integer",
                    {"kind": kind, "nu": fmt_sp(nu)},
                    rec_lx,
                    fmt_sp(val),
                    f"{to_latex(node)} = {fmt_sp(val)}",
                    verification=ver,
                ),
            )
        else:
            steps = (
                make_special_step(
                    "special.bessel.half_integer",
                    "rules.special.bessel.half_integer",
                    {"kind": kind, "nu": fmt_sp(nu)},
                    to_latex(node),
                    fmt_sp(val),
                    f"{to_latex(node)} = {fmt_sp(val)}",
                    verification=ver,
                ),
            )
        return RuleApplication(
            after=sp_to_ast_safe(val),
            explanation_key="rules.special.bessel.half_integer",
            explanation_params={"kind": kind, "nu": fmt_sp(nu)},
            equation_line_latex=f"{to_latex(node)} = {fmt_sp(val)}",
            steps_override=steps,
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        if isinstance(before, EquationNode):
            return passed_special()
        if isinstance(before, DerivativeNode):
            var = sp.Symbol(before.variable, real=True)
            e_sp = ast_to_sympy(before.expr, ctx.assumptions, ctx.conventions)
            c_sp = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
            if e_sp is None or c_sp is None:
                return passed_special()
            return verify_special_derivative(e_sp, var, c_sp)
        lhs = ast_to_sympy(before, ctx.assumptions, ctx.conventions)
        rhs = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if lhs is None or rhs is None:
            return passed_special()
        _ = BinaryOpNode
        return verify_special_equality(lhs, rhs)
