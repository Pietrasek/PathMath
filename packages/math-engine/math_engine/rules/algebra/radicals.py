"""Radical simplification and denominator rationalization rules."""

from __future__ import annotations

import math
from typing import Literal

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    ExprNode,
    FracNode,
    NumberNode,
    SqrtNode,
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
from math_engine.verifier.symbolic_sympy import (
    ast_to_sympy,
    sympy_to_ast,
    verify_symbolic_equivalence,
)
from shared_schemas import VerificationResult


def _largest_square_factor(n: int) -> tuple[int, int]:
    root = math.isqrt(n)
    for k in range(root, 1, -1):
        sq = k * k
        if n % sq == 0:
            return (k, n // sq)
    return (1, n)


def _match_radical_simplify(node: ExprNode) -> tuple[ExprNode, tuple[int, int, int]] | None:
    if isinstance(node, SqrtNode) and node.index is None:
        n = extract_exact_int(node.radicand)
        if n is not None and n >= 0:
            if n in (0, 1):
                return (NumberNode(str(n)), (n, n, 1))
            factor, rem = _largest_square_factor(n)
            if factor > 1:
                if rem == 1:
                    return (NumberNode(str(factor)), (n, factor * factor, 1))
                res = BinaryOpNode("*", NumberNode(str(factor)), SqrtNode(NumberNode(str(rem))))
                return (res, (n, factor * factor, rem))
    return None


class SimplifyRadicalRule(BaseRule):
    """Simplify sqrt(n) by pulling out the largest perfect square factor."""

    rule_id = "algebra.radical.simplify"
    domain = "algebra"
    rule_category = "simplification"
    phase = "simplify"
    priority = 84
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, _match_radical_simplify) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_radical_simplify)
        assert hit is not None
        new_node, (n, factor_sq, rem) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.algebra.radical.simplify",
            explanation_params={
                "radicand": str(n),
                "factor_sq": str(factor_sq),
                "rem": str(rem),
            },
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class RationalizeDenominatorRule(BaseRule):
    """Rationalize a/sqrt(b) or a/(sqrt(b) +/- c) by multiplying by the conjugate."""

    rule_id = "algebra.radical.rationalize"
    domain = "algebra"
    rule_category = "radicals"
    phase = "transform"
    priority = 82
    granularity_min = "standard"

    def _find(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
        if not isinstance(node, FracNode):
            return None
        num_sp = ast_to_sympy(node.numerator, ctx.assumptions, ctx.conventions)
        den_sp = ast_to_sympy(node.denominator, ctx.assumptions, ctx.conventions)
        if num_sp is None or den_sp is None:
            return None
        has_sqrt = any(
            isinstance(p, sp.Pow) and p.exp == sp.Rational(1, 2) for p in den_sp.atoms(sp.Pow)
        )
        if not has_sqrt:
            return None

        # Case 1: a / sqrt(b)
        if isinstance(node.denominator, SqrtNode) and node.denominator.index is None:
            conj = den_sp
            new_expr = sp.simplify(num_sp * conj / (den_sp * conj))
            after_ast = sympy_to_ast(new_expr)
            if after_ast is None:
                return None
            sub = SubstepDraft(
                rule_id="algebra.radical.multiply_conjugate",
                rule_category="radicals",
                granularity_min="detailed",
                explanation_key="rules.algebra.radical.multiply_conjugate",
                explanation_params={"conjugate": format_sympy_latex(conj)},
                before_latex=to_latex(node),
                after_latex=to_latex(after_ast),
                equation_line_latex=(
                    f"{to_latex(node)} \\cdot "
                    f"\\frac{{{format_sympy_latex(conj)}}}{{{format_sympy_latex(conj)}}} = "
                    f"{to_latex(after_ast)}"
                ),
                verification=passed_symbolic(),
            )
            return (after_ast, [sub], {"conjugate": format_sympy_latex(conj)})

        # Case 2: a / (sqrt(b) +/- c)
        if (
            isinstance(node.denominator, BinaryOpNode)
            and node.denominator.op in ("+", "-")
            and (
                isinstance(node.denominator.left, SqrtNode)
                or isinstance(node.denominator.right, SqrtNode)
            )
        ):
            conj_op: Literal["+", "-"] = "-" if node.denominator.op == "+" else "+"
            conj_ast = BinaryOpNode(conj_op, node.denominator.left, node.denominator.right)
            conj_sp = ast_to_sympy(conj_ast, ctx.assumptions, ctx.conventions)
            if conj_sp is None:
                return None
            new_num = sp.expand(num_sp * conj_sp)
            new_den = sp.simplify(den_sp * conj_sp)
            new_expr = sp.simplify(new_num / new_den)
            after_ast = sympy_to_ast(new_expr)
            if after_ast is None:
                return None
            sub = SubstepDraft(
                rule_id="algebra.radical.multiply_conjugate",
                rule_category="radicals",
                granularity_min="detailed",
                explanation_key="rules.algebra.radical.multiply_conjugate",
                explanation_params={"conjugate": to_latex(conj_ast)},
                before_latex=to_latex(node),
                after_latex=to_latex(after_ast),
                equation_line_latex=(
                    f"{to_latex(node)} \\cdot "
                    f"\\frac{{{to_latex(conj_ast)}}}{{{to_latex(conj_ast)}}} = "
                    f"\\frac{{{format_sympy_latex(new_num)}}}{{{format_sympy_latex(new_den)}}} = "
                    f"{to_latex(after_ast)}"
                ),
                verification=passed_symbolic(),
            )
            return (after_ast, [sub], {"conjugate": to_latex(conj_ast)})

        return None

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._find(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._find(node, ctx)
        assert hit is not None
        after_ast, substeps, params = hit
        return RuleApplication(
            after=after_ast,
            explanation_key="rules.algebra.radical.rationalize",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(after_ast)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
