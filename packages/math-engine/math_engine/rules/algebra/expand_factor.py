"""Polynomial expansion and factorization rules (short multiplication, quadratic Delta)."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import BinaryOpNode, ExprNode, NumberNode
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
from math_engine.verifier.symbolic_sympy import (
    ast_to_sympy,
    sympy_to_ast,
    verify_symbolic_equivalence,
)
from shared_schemas import VerificationResult


def _match_binomial_square(node: ExprNode) -> tuple[ExprNode, tuple[str, str, str, str]] | None:
    if (
        isinstance(node, BinaryOpNode)
        and node.op == "^"
        and extract_exact_int(node.right) == 2
        and isinstance(node.left, BinaryOpNode)
        and node.left.op in ("+", "-")
    ):
        a = node.left.left
        b = node.left.right
        op = node.left.op
        a2 = BinaryOpNode("^", a, NumberNode("2"))
        b2 = BinaryOpNode("^", b, NumberNode("2"))
        two_ab = BinaryOpNode("*", BinaryOpNode("*", NumberNode("2"), a), b)
        mid = BinaryOpNode(op, a2, two_ab)
        expanded = BinaryOpNode("+", mid, b2)
        return (expanded, (to_latex(a), to_latex(b), op, to_latex(expanded)))
    return None


class BinomialSquareExpandRule(BaseRule):
    """Expand (a +/- b)^2 = a^2 +/- 2ab + b^2 with formula substep."""

    rule_id = "algebra.expand.binomial_square"
    domain = "algebra"
    rule_category = "expansion"
    phase = "transform"
    priority = 92
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if ctx.operation != "expand":
            return False
        return replace_first_matching(node, _match_binomial_square) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_binomial_square)
        assert hit is not None
        new_node, (a_lx, b_lx, op, exp_lx) = hit
        formula_lhs = f"\\left({a_lx} {op} {b_lx}\\right)^{{2}}"
        sub = SubstepDraft(
            rule_id="algebra.expand.binomial_formula",
            rule_category="expansion",
            granularity_min="detailed",
            explanation_key="rules.algebra.expand.binomial_formula",
            explanation_params={"op": op},
            before_latex=formula_lhs,
            after_latex=exp_lx,
            equation_line_latex=(
                f"{formula_lhs} = {a_lx}^{{2}} {op} 2 \\cdot {a_lx} \\cdot {b_lx} + {b_lx}^{{2}}"
            ),
            verification=passed_symbolic(),
        )
        return RuleApplication(
            after=new_node,
            explanation_key="rules.algebra.expand.binomial_square",
            explanation_params={"a": a_lx, "b": b_lx, "op": op},
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            substeps=(sub,),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


def _match_distributive(node: ExprNode) -> tuple[ExprNode, tuple[str, str]] | None:
    if isinstance(node, BinaryOpNode) and node.op == "*":
        lhs, rhs = node.left, node.right
        # (a +/- b) * (c +/- d)
        if (
            isinstance(lhs, BinaryOpNode)
            and lhs.op in ("+", "-")
            and isinstance(rhs, BinaryOpNode)
            and rhs.op in ("+", "-")
        ):
            t1 = BinaryOpNode("*", lhs.left, rhs.left)
            t2 = BinaryOpNode("*", lhs.left, rhs.right)
            t3 = BinaryOpNode("*", lhs.right, rhs.left)
            t4 = BinaryOpNode("*", lhs.right, rhs.right)
            p1 = BinaryOpNode(rhs.op, t1, t2)
            p2 = BinaryOpNode(rhs.op, t3, t4)
            res = BinaryOpNode(lhs.op, p1, p2)
            return (res, (to_latex(node), to_latex(res)))
        # a * (b +/- c)
        if isinstance(rhs, BinaryOpNode) and rhs.op in ("+", "-"):
            res = BinaryOpNode(
                rhs.op, BinaryOpNode("*", lhs, rhs.left), BinaryOpNode("*", lhs, rhs.right)
            )
            return (res, (to_latex(node), to_latex(res)))
        # (a +/- b) * c
        if isinstance(lhs, BinaryOpNode) and lhs.op in ("+", "-"):
            res = BinaryOpNode(
                lhs.op, BinaryOpNode("*", lhs.left, rhs), BinaryOpNode("*", lhs.right, rhs)
            )
            return (res, (to_latex(node), to_latex(res)))
    return None


class DistributiveExpandRule(BaseRule):
    """Apply distributive law a(b+c) or (a+b)(c+d) step by step."""

    rule_id = "algebra.expand.distributive"
    domain = "algebra"
    rule_category = "expansion"
    phase = "transform"
    priority = 85
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if ctx.operation != "expand":
            return False
        return replace_first_matching(node, _match_distributive) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_distributive)
        assert hit is not None
        new_node, (b_lx, a_lx) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.algebra.expand.distributive",
            explanation_params={"before": b_lx, "after": a_lx},
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class DifferenceOfSquaresFactorRule(BaseRule):
    """Factor a^2 - b^2 = (a - b)(a + b)."""

    rule_id = "algebra.factor.difference_of_squares"
    domain = "algebra"
    rule_category = "factorization"
    phase = "transform"
    priority = 93
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if ctx.operation != "factor":
            return False
        return self._find(node, ctx) is not None

    def _find(self, node: ExprNode, ctx: RuleContext) -> tuple[ExprNode, ExprNode, ExprNode] | None:
        if isinstance(node, BinaryOpNode) and node.op == "-":
            sl = ast_to_sympy(node.left, ctx.assumptions, ctx.conventions)
            sr = ast_to_sympy(node.right, ctx.assumptions, ctx.conventions)
            if sl is None or sr is None:
                return None
            # Detect pure difference of squares: a^2 - b^2 where sqrt is clean rational/symbol
            sq_l = sp.sqrt(sl)
            sq_r = sp.sqrt(sr)
            if (
                (
                    isinstance(node.left, BinaryOpNode)
                    and node.left.op == "^"
                    and extract_exact_int(node.left.right) == 2
                )
                or (isinstance(sq_l, sp.Integer) and sq_l > 0)
            ) and (
                (
                    isinstance(node.right, BinaryOpNode)
                    and node.right.op == "^"
                    and extract_exact_int(node.right.right) == 2
                )
                or (isinstance(sq_r, sp.Integer) and sq_r > 0)
            ):
                a_node = (
                    node.left.left
                    if isinstance(node.left, BinaryOpNode) and node.left.op == "^"
                    else sympy_to_ast(sq_l)
                )
                b_node = (
                    node.right.left
                    if isinstance(node.right, BinaryOpNode) and node.right.op == "^"
                    else sympy_to_ast(sq_r)
                )
                if a_node is not None and b_node is not None:
                    factored = BinaryOpNode(
                        "*",
                        BinaryOpNode("-", a_node, b_node),
                        BinaryOpNode("+", a_node, b_node),
                    )
                    return (factored, a_node, b_node)
        return None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._find(node, ctx)
        assert hit is not None
        factored, a_node, b_node = hit
        return RuleApplication(
            after=factored,
            explanation_key="rules.algebra.factor.difference_of_squares",
            explanation_params={"a": to_latex(a_node), "b": to_latex(b_node)},
            equation_line_latex=f"{to_latex(node)} = {to_latex(factored)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class QuadraticFactorRule(BaseRule):
    """Factor ax^2 + bx + c = a(x - x_1)(x - x_2) with Delta substeps."""

    rule_id = "algebra.factor.quadratic_trinomial"
    domain = "algebra"
    rule_category = "factorization"
    phase = "transform"
    priority = 86
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
        expr = ast_to_sympy(node, ctx.assumptions, ctx.conventions)
        if expr is None or not isinstance(expr, sp.Add):
            return None
        syms = sorted(expr.free_symbols, key=lambda s: s.name)
        if len(syms) != 1:
            return None
        var = syms[0]
        try:
            poly = sp.Poly(expr, var)
        except Exception:
            return None
        if poly.degree() != 2:
            return None
        a, b, c = poly.all_coeffs()
        if a == 0:
            return None
        delta = sp.simplify(b**2 - 4 * a * c)
        if not (delta.is_number and delta.is_real and delta >= 0):
            return None
        factored_sp = sp.factor(expr)
        if factored_sp == expr:
            return None
        factored_ast = sympy_to_ast(factored_sp)
        if factored_ast is None:
            return None
        sqrt_delta = sp.sqrt(delta)
        x1 = sp.simplify((-b - sqrt_delta) / (2 * a))
        x2 = sp.simplify((-b + sqrt_delta) / (2 * a))
        substeps = [
            SubstepDraft(
                rule_id="algebra.quadratic.discriminant",
                rule_category="algebra",
                granularity_min="detailed",
                explanation_key="rules.algebra.quadratic.discriminant",
                explanation_params={
                    "a": format_sympy_latex(a),
                    "b": format_sympy_latex(b),
                    "c": format_sympy_latex(c),
                    "delta": format_sympy_latex(delta),
                },
                before_latex="\\Delta = b^{2} - 4ac",
                after_latex=f"\\Delta = {format_sympy_latex(delta)}",
                equation_line_latex=(
                    f"\\Delta = ({format_sympy_latex(b)})^{{2}} - 4 \\cdot "
                    f"({format_sympy_latex(a)}) \\cdot ({format_sympy_latex(c)}) = "
                    f"{format_sympy_latex(delta)}"
                ),
                verification=passed_symbolic(),
            ),
            SubstepDraft(
                rule_id="algebra.quadratic.roots",
                rule_category="algebra",
                granularity_min="detailed",
                explanation_key="rules.algebra.quadratic.roots",
                explanation_params={
                    "var": var.name,
                    "x1": format_sympy_latex(x1),
                    "x2": format_sympy_latex(x2),
                },
                before_latex=f"{var.name}_{{1,2}} = \\frac{{-b \\pm \\sqrt{{\\Delta}}}}{{2a}}",
                after_latex=(
                    f"{var.name}_{{1}} = {format_sympy_latex(x1)},\\; "
                    f"{var.name}_{{2}} = {format_sympy_latex(x2)}"
                ),
                equation_line_latex=(
                    f"{var.name}_{{1}} = {format_sympy_latex(x1)},\\quad "
                    f"{var.name}_{{2}} = {format_sympy_latex(x2)}"
                ),
                verification=passed_symbolic(),
            ),
        ]
        return (
            factored_ast,
            substeps,
            {"before": to_latex(node), "after": to_latex(factored_ast)},
        )

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if ctx.operation != "factor":
            return False
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        factored_ast, substeps, params = hit
        return RuleApplication(
            after=factored_ast,
            explanation_key="rules.algebra.factor.quadratic_trinomial",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(factored_ast)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
