"""Table (elementary) 1D integration rules and shared helper functions."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.hashing import collect_symbols
from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    ConstantNode,
    EvalBoundsNode,
    ExprNode,
    FracNode,
    FuncCallNode,
    IntegralNode,
    NumberNode,
    SqrtNode,
    SymbolNode,
    UnaryOpNode,
)
from math_engine.rules.algebra._helpers import extract_exact_int, format_sympy_latex, is_one
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    replace_first_matching,
)
from math_engine.verifier.integral_verifier import verify_integral_step
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import VerificationResult

_NON_ELEMENTARY_NAMES = (
    sp.erf,
    sp.erfc,
    sp.erfi,
    sp.Si,
    sp.Ci,
    sp.Ei,
    sp.li,
    sp.fresnelc,
    sp.fresnels,
    sp.hyper,
    sp.meijerg,
    sp.Piecewise,
    sp.Integral,
)


def is_elementary_expr(expr: Any) -> bool:
    """Return True if SymPy expression uses only elementary functions (no erf/Si/Ei/Integral)."""
    return not expr.has(*_NON_ELEMENTARY_NAMES)


def wrap_bounds(antideriv: ExprNode, node: IntegralNode) -> ExprNode:
    """Wrap antiderivative in EvalBoundsNode when integrating with definite bounds."""
    if node.lower is not None and node.upper is not None:
        return EvalBoundsNode(
            expr=antideriv,
            variable=node.variable,
            lower=node.lower,
            upper=node.upper,
        )
    return antideriv


def _is_var(node: ExprNode, var: str) -> bool:
    return isinstance(node, SymbolNode) and node.name == var


def _match_constant_int(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
    if not isinstance(node, IntegralNode):
        return None
    if node.variable in collect_symbols(node.integrand):
        return None
    var = node.variable
    if is_one(node.integrand):
        anti: ExprNode = SymbolNode(var)
    else:
        anti = BinaryOpNode("*", node.integrand, SymbolNode(var))
    return (wrap_bounds(anti, node), {"c": to_latex(node.integrand), "var": var})


class IntegralConstantRule(BaseRule):
    """Integrate a constant expression: int c dx = c*x."""

    rule_id = "calculus.integral.constant"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "evaluate"
    priority = 123
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, _match_constant_int, descend_into_limit=True) is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_constant_int, descend_into_limit=True)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.constant",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)


def _match_power_int(ctx: RuleContext):  # type: ignore[no-untyped-def]
    def _inner(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
        if not isinstance(node, IntegralNode):
            return None
        var = node.variable
        ig = node.integrand
        exp_sp: Any = None
        if _is_var(ig, var):
            exp_sp = sp.Integer(1)
        elif (
            isinstance(ig, BinaryOpNode)
            and ig.op == "^"
            and _is_var(ig.left, var)
            and var not in collect_symbols(ig.right)
        ):
            exp_sp = ast_to_sympy(ig.right, ctx.assumptions, ctx.conventions)
        elif isinstance(ig, SqrtNode) and ig.index is None and _is_var(ig.radicand, var):
            exp_sp = sp.Rational(1, 2)
        elif isinstance(ig, SqrtNode) and ig.index is not None and _is_var(ig.radicand, var):
            idx_sp = ast_to_sympy(ig.index, ctx.assumptions, ctx.conventions)
            if idx_sp is not None and idx_sp != 0:
                exp_sp = sp.Rational(1, 1) / idx_sp
        elif isinstance(ig, FracNode) and is_one(ig.numerator):
            den = ig.denominator
            if (
                isinstance(den, BinaryOpNode)
                and den.op == "^"
                and _is_var(den.left, var)
                and var not in collect_symbols(den.right)
            ):
                d_exp = ast_to_sympy(den.right, ctx.assumptions, ctx.conventions)
                if d_exp is not None:
                    exp_sp = -d_exp
            elif isinstance(den, SqrtNode) and den.index is None and _is_var(den.radicand, var):
                exp_sp = sp.Rational(-1, 2)

        if exp_sp is None:
            return None
        if sp.simplify(exp_sp + 1) == 0:
            return None

        new_exp = sp.simplify(exp_sp + 1)
        var_sym = sp.Symbol(var, **ctx.assumptions.to_sympy_assumptions(var))
        anti_sp = sp.simplify(var_sym**new_exp / new_exp)
        # Preserve clean polynomial fraction x^(n+1)/(n+1)
        if isinstance(exp_sp, sp.Integer) and exp_sp >= 0:
            anti_ast: ExprNode | None = FracNode(
                BinaryOpNode("^", SymbolNode(var), NumberNode(str(int(new_exp)))),
                NumberNode(str(int(new_exp))),
            )
        else:
            anti_ast = sympy_to_ast(anti_sp)
        if anti_ast is None:
            return None
        return (
            wrap_bounds(anti_ast, node),
            {"var": var, "n": format_sympy_latex(exp_sp), "n1": format_sympy_latex(new_exp)},
        )

    return _inner


class IntegralPowerRule(BaseRule):
    """Integrate power functions int x^n dx = x^(n+1)/(n+1) for n != -1."""

    rule_id = "calculus.integral.power_rule"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "evaluate"
    priority = 122
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, _match_power_int(ctx), descend_into_limit=True) is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_power_int(ctx), descend_into_limit=True)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.power_rule",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)


def _match_reciprocal(node: ExprNode) -> tuple[ExprNode, tuple[dict[str, str], str]] | None:
    if not isinstance(node, IntegralNode):
        return None
    var = node.variable
    ig = node.integrand
    is_recip = (
        isinstance(ig, FracNode) and is_one(ig.numerator) and _is_var(ig.denominator, var)
    ) or (
        isinstance(ig, BinaryOpNode)
        and ig.op == "^"
        and _is_var(ig.left, var)
        and extract_exact_int(ig.right) == -1
    )
    if not is_recip:
        return None
    anti = FuncCallNode("ln", (FuncCallNode("abs", (SymbolNode(var),)),))
    dom = f"{var} \\neq 0"
    return (wrap_bounds(anti, node), ({"var": var}, dom))


class IntegralReciprocalRule(BaseRule):
    """Integrate 1/x dx = ln|x| with explicit domain condition x != 0."""

    rule_id = "calculus.integral.reciprocal"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "evaluate"
    priority = 122
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, _match_reciprocal, descend_into_limit=True) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_reciprocal, descend_into_limit=True)
        assert hit is not None
        new_node, (params, dom) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.reciprocal",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            domain_conditions_added=(dom,),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)


def _match_exponential_int(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
    if not isinstance(node, IntegralNode):
        return None
    var = node.variable
    ig = node.integrand
    if (
        isinstance(ig, FuncCallNode)
        and ig.name == "exp"
        and len(ig.args) == 1
        and _is_var(ig.args[0], var)
    ):
        anti: ExprNode = BinaryOpNode("^", ConstantNode("e"), SymbolNode(var))
        return (wrap_bounds(anti, node), {"base": "e", "var": var})
    if isinstance(ig, BinaryOpNode) and ig.op == "^" and _is_var(ig.right, var):
        base = ig.left
        if isinstance(base, ConstantNode) and base.name == "e":
            return (wrap_bounds(ig, node), {"base": "e", "var": var})
        if var not in collect_symbols(base):
            anti = FracNode(ig, FuncCallNode("ln", (base,)))
            return (wrap_bounds(anti, node), {"base": to_latex(base), "var": var})
    return None


class IntegralExponentialRule(BaseRule):
    """Integrate e^x and a^x."""

    rule_id = "calculus.integral.exponential"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "evaluate"
    priority = 122
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, _match_exponential_int, descend_into_limit=True)
            is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_exponential_int, descend_into_limit=True)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.exponential",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)


def _match_trig_int(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
    if not isinstance(node, IntegralNode):
        return None
    var = node.variable
    x = SymbolNode(var)
    ig = node.integrand
    if isinstance(ig, FuncCallNode) and len(ig.args) == 1 and _is_var(ig.args[0], var):
        if ig.name == "sin":
            return (
                wrap_bounds(UnaryOpNode("-", FuncCallNode("cos", (x,))), node),
                {"fn": "sin", "var": var},
            )
        if ig.name == "cos":
            return (wrap_bounds(FuncCallNode("sin", (x,)), node), {"fn": "cos", "var": var})
        if ig.name == "sinh":
            return (wrap_bounds(FuncCallNode("cosh", (x,)), node), {"fn": "sinh", "var": var})
        if ig.name == "cosh":
            return (wrap_bounds(FuncCallNode("sinh", (x,)), node), {"fn": "cosh", "var": var})
    if (
        isinstance(ig, BinaryOpNode)
        and ig.op == "^"
        and extract_exact_int(ig.right) == 2
        and isinstance(ig.left, FuncCallNode)
        and len(ig.left.args) == 1
        and _is_var(ig.left.args[0], var)
    ):
        if ig.left.name == "sec":
            return (wrap_bounds(FuncCallNode("tan", (x,)), node), {"fn": "sec^2", "var": var})
        if ig.left.name == "csc":
            return (
                wrap_bounds(UnaryOpNode("-", FuncCallNode("cot", (x,))), node),
                {"fn": "csc^2", "var": var},
            )
    if isinstance(ig, FracNode) and is_one(ig.numerator):
        den = ig.denominator
        if (
            isinstance(den, BinaryOpNode)
            and den.op == "^"
            and extract_exact_int(den.right) == 2
            and isinstance(den.left, FuncCallNode)
            and len(den.left.args) == 1
            and _is_var(den.left.args[0], var)
        ):
            if den.left.name == "cos":
                return (wrap_bounds(FuncCallNode("tan", (x,)), node), {"fn": "1/cos^2", "var": var})
            if den.left.name == "sin":
                return (
                    wrap_bounds(UnaryOpNode("-", FuncCallNode("cot", (x,))), node),
                    {"fn": "1/sin^2", "var": var},
                )
    return None


class IntegralTrigRule(BaseRule):
    """Integrate basic trigonometric and hyperbolic table functions."""

    rule_id = "calculus.integral.trig"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "evaluate"
    priority = 122
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, _match_trig_int, descend_into_limit=True) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_trig_int, descend_into_limit=True)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.trig",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)


def _match_inverse_trig_int(ctx: RuleContext):  # type: ignore[no-untyped-def]
    def _inner(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
        if not isinstance(node, IntegralNode):
            return None
        ig = node.integrand
        if not (isinstance(ig, FracNode) and is_one(ig.numerator)):
            return None
        var = sp.Symbol(node.variable, **ctx.assumptions.to_sympy_assumptions(node.variable))
        den_sp = ast_to_sympy(ig.denominator, ctx.assumptions, ctx.conventions)
        if den_sp is None:
            return None

        # Pattern 1: 1 / (a^2 + x^2) -> (1/a) * arctan(x/a)
        if not den_sp.has(sp.Pow) or not any(
            isinstance(p, sp.Pow) and p.exp == sp.Rational(1, 2) for p in den_sp.atoms(sp.Pow)
        ):
            a_sq = sp.simplify(den_sp - var**2)
            if var not in a_sq.free_symbols and a_sq.is_number and a_sq.is_real and a_sq > 0:
                a_val = sp.simplify(sp.sqrt(a_sq))
                anti_sp = sp.atan(var / a_val) / a_val
                anti_ast = sympy_to_ast(anti_sp)
                if anti_ast is not None:
                    return (
                        wrap_bounds(anti_ast, node),
                        {"fn": "arctan", "a": format_sympy_latex(a_val)},
                    )

        # Pattern 2: 1 / sqrt(a^2 - x^2) -> arcsin(x/a)
        if isinstance(ig.denominator, SqrtNode) and ig.denominator.index is None:
            rad_sp = ast_to_sympy(ig.denominator.radicand, ctx.assumptions, ctx.conventions)
            if rad_sp is not None:
                a_sq = sp.simplify(rad_sp + var**2)
                if var not in a_sq.free_symbols and a_sq.is_number and a_sq.is_real and a_sq > 0:
                    a_val = sp.simplify(sp.sqrt(a_sq))
                    anti_sp = sp.asin(var / a_val)
                    anti_ast = sympy_to_ast(anti_sp)
                    if anti_ast is not None:
                        return (
                            wrap_bounds(anti_ast, node),
                            {"fn": "arcsin", "a": format_sympy_latex(a_val)},
                        )
        return None

    return _inner


class IntegralInverseTrigTableRule(BaseRule):
    """Integrate 1/(a^2 + x^2) -> (1/a) arctan(x/a) and 1/sqrt(a^2 - x^2) -> arcsin(x/a)."""

    rule_id = "calculus.integral.inverse_trig"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "evaluate"
    priority = 122
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, _match_inverse_trig_int(ctx), descend_into_limit=True)
            is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_inverse_trig_int(ctx), descend_into_limit=True)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.inverse_trig",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)
