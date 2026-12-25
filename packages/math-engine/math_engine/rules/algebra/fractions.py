"""Numeric and algebraic fraction simplification, cancellation, and common denominator."""

from __future__ import annotations

import math

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    DerivativeNode,
    EvalBoundsNode,
    ExprNode,
    FracNode,
    IntegralNode,
    LimitNode,
    UnaryOpNode,
)
from math_engine.rules.algebra._helpers import (
    extract_exact_int,
    format_sympy_latex,
    int_to_node,
    is_one,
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


def _find_reducible_frac(node: ExprNode) -> tuple[ExprNode, tuple[int, int, int]] | None:
    if isinstance(node, FracNode):
        num = extract_exact_int(node.numerator)
        den = extract_exact_int(node.denominator)
        if num is not None and den is not None and den != 0:
            gcd = math.gcd(abs(num), abs(den))
            if gcd > 1 or den < 0 or (num % den == 0 and den != 1):
                if den < 0:
                    num, den = -num, -den
                new_num = num // gcd
                new_den = den // gcd
                reduced = (
                    int_to_node(new_num)
                    if new_den == 1
                    else FracNode(int_to_node(new_num), int_to_node(new_den))
                )
                return (reduced, (num, den, gcd))
    return None


class SimplifyFractionRule(BaseRule):
    """Reduce a numeric fraction by gcd(numerator, denominator) with a detailed substep."""

    rule_id = "algebra.simplify_fraction"
    domain = "algebra"
    rule_category = "simplification"
    phase = "simplify"
    priority = 80
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if ctx.operation == "factor":
            return False
        return replace_first_matching(node, _find_reducible_frac) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _find_reducible_frac)
        assert hit is not None
        reduced, (num, den, gcd) = hit
        before_latex = to_latex(node)
        after_latex = to_latex(reduced)
        substeps: tuple[SubstepDraft, ...] = ()
        if gcd > 1:
            sub_before = f"\\frac{{{num}}}{{{den}}}"
            sub_mid = f"\\frac{{{num} \\div {gcd}}}{{{den} \\div {gcd}}}"
            sub_after = (
                f"\\frac{{{num // gcd}}}{{{den // gcd}}}" if den // gcd != 1 else str(num // gcd)
            )
            substeps = (
                SubstepDraft(
                    rule_id="algebra.fraction.divide_by_gcd",
                    rule_category="arithmetic",
                    granularity_min="detailed",
                    explanation_key="rules.algebra.fraction.divide_by_gcd",
                    explanation_params={"num": str(num), "den": str(den), "gcd": str(gcd)},
                    before_latex=sub_before,
                    after_latex=sub_after,
                    equation_line_latex=f"{sub_before} = {sub_mid} = {sub_after}",
                    verification=passed_symbolic(),
                ),
            )
        return RuleApplication(
            after=reduced,
            explanation_key="rules.algebra.simplify_fraction",
            explanation_params={},
            equation_line_latex=f"{before_latex} = {after_latex}",
            substeps=substeps,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class CancelAlgebraicFractionRule(BaseRule):
    """Cancel common polynomial factor in numerator and denominator with domain guard."""

    rule_id = "algebra.fraction.cancel_common_factor"
    domain = "algebra"
    rule_category = "simplification"
    phase = "simplify"
    priority = 78
    granularity_min = "standard"

    def _find(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], list[str], dict[str, str]] | None:
        if not isinstance(node, FracNode):
            return None
        num_sp = ast_to_sympy(node.numerator, ctx.assumptions, ctx.conventions)
        den_sp = ast_to_sympy(node.denominator, ctx.assumptions, ctx.conventions)
        if num_sp is None or den_sp is None:
            return None
        if not (num_sp.free_symbols or den_sp.free_symbols):
            return None
        if not (num_sp.is_polynomial() and den_sp.is_polynomial()):
            return None
        common = sp.gcd(num_sp, den_sp)
        if common == 1 or common == -1 or common.is_number:
            return None
        cancelled = sp.cancel(num_sp / den_sp)
        after_ast = sympy_to_ast(cancelled)
        if after_ast is None:
            return None
        num_fac = sp.factor(num_sp)
        den_fac = sp.factor(den_sp)
        domain_conds = [f"{format_sympy_latex(den_sp)} \\neq 0"]
        substeps = [
            SubstepDraft(
                rule_id="algebra.fraction.factor_num_den",
                rule_category="factorization",
                granularity_min="detailed",
                explanation_key="rules.algebra.fraction.factor_num_den",
                explanation_params={"factor": format_sympy_latex(common)},
                before_latex=to_latex(node),
                after_latex=f"\\frac{{{format_sympy_latex(num_fac)}}}{{{format_sympy_latex(den_fac)}}}",
                equation_line_latex=(
                    f"{to_latex(node)} = "
                    f"\\frac{{{format_sympy_latex(num_fac)}}}{{{format_sympy_latex(den_fac)}}}"
                ),
                verification=passed_symbolic(),
                domain_conditions_added=tuple(domain_conds),
            )
        ]
        return (
            after_ast,
            substeps,
            domain_conds,
            {"factor": format_sympy_latex(common)},
        )

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if ctx.operation in ("expand", "factor"):
            return False
        return self._find(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._find(node, ctx)
        assert hit is not None
        after_ast, substeps, domain_conds, params = hit
        return RuleApplication(
            after=after_ast,
            explanation_key="rules.algebra.fraction.cancel_common_factor",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(after_ast)}",
            substeps=tuple(substeps),
            domain_conditions_added=tuple(domain_conds),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class CommonDenominatorRule(BaseRule):
    """Add or subtract fractions by reducing to a common denominator step by step."""

    rule_id = "algebra.fraction.common_denominator"
    domain = "algebra"
    rule_category = "fractions"
    phase = "transform"
    priority = 76
    granularity_min = "standard"

    def _find(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], list[str], dict[str, str]] | None:
        if not (isinstance(node, BinaryOpNode) and node.op in ("+", "-")):
            return None
        if not (isinstance(node.left, FracNode) and isinstance(node.right, FracNode)):
            return None
        a = ast_to_sympy(node.left.numerator, ctx.assumptions, ctx.conventions)
        b = ast_to_sympy(node.left.denominator, ctx.assumptions, ctx.conventions)
        c = ast_to_sympy(node.right.numerator, ctx.assumptions, ctx.conventions)
        d = ast_to_sympy(node.right.denominator, ctx.assumptions, ctx.conventions)
        if a is None or b is None or c is None or d is None or b == 0 or d == 0:
            return None
        combined = sp.together(a / b + c / d) if node.op == "+" else sp.together(a / b - c / d)
        simplified = sp.simplify(combined)
        after_ast = sympy_to_ast(simplified)
        if after_ast is None:
            return None
        lcm_den = sp.lcm(b, d)
        m1 = sp.simplify(lcm_den / b)
        m2 = sp.simplify(lcm_den / d)
        combined_num = sp.expand(a * m1 + c * m2) if node.op == "+" else sp.expand(a * m1 - c * m2)
        domain_conds: list[str] = []
        if b.free_symbols:
            domain_conds.append(f"{format_sympy_latex(b)} \\neq 0")
        if d.free_symbols and d != b:
            domain_conds.append(f"{format_sympy_latex(d)} \\neq 0")
        substeps = [
            SubstepDraft(
                rule_id="algebra.fraction.combine_over_lcm",
                rule_category="fractions",
                granularity_min="detailed",
                explanation_key="rules.algebra.fraction.combine_over_lcm",
                explanation_params={"lcd": format_sympy_latex(lcm_den)},
                before_latex=to_latex(node),
                after_latex=(
                    f"\\frac{{{format_sympy_latex(combined_num)}}}{{{format_sympy_latex(lcm_den)}}}"
                ),
                equation_line_latex=(
                    f"{to_latex(node)} = "
                    f"\\frac{{{format_sympy_latex(a * m1)} {node.op} {format_sympy_latex(c * m2)}}}"
                    f"{{{format_sympy_latex(lcm_den)}}} = "
                    f"\\frac{{{format_sympy_latex(combined_num)}}}{{{format_sympy_latex(lcm_den)}}}"
                ),
                verification=passed_symbolic(),
                domain_conditions_added=tuple(domain_conds),
            )
        ]
        # Avoid returning UnaryOpNode when unnecessary
        _ = UnaryOpNode
        return (
            after_ast,
            substeps,
            domain_conds,
            {"lcd": format_sympy_latex(lcm_den)},
        )

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if ctx.operation in ("expand", "factor"):
            return False
        return self._find(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._find(node, ctx)
        assert hit is not None
        after_ast, substeps, domain_conds, params = hit
        return RuleApplication(
            after=after_ast,
            explanation_key="rules.algebra.fraction.common_denominator",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(after_ast)}",
            substeps=tuple(substeps),
            domain_conditions_added=tuple(domain_conds),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


def _contains_operator(node: ExprNode) -> bool:
    if isinstance(node, (DerivativeNode, LimitNode, IntegralNode, EvalBoundsNode)):
        return True
    if isinstance(node, BinaryOpNode):
        return _contains_operator(node.left) or _contains_operator(node.right)
    if isinstance(node, UnaryOpNode):
        return _contains_operator(node.operand)
    if isinstance(node, FracNode):
        return _contains_operator(node.numerator) or _contains_operator(node.denominator)
    return False


def _match_fraction_multiply(node: ExprNode) -> tuple[ExprNode, tuple[str, str]] | None:
    if not (isinstance(node, BinaryOpNode) and node.op == "*"):
        return None
    if (
        isinstance(node.left, FracNode)
        and is_one(node.left.numerator)
        and not _contains_operator(node.right)
    ):
        res = FracNode(node.right, node.left.denominator)
        return (res, (to_latex(node), to_latex(res)))
    if (
        isinstance(node.right, FracNode)
        and is_one(node.right.numerator)
        and not _contains_operator(node.left)
    ):
        res = FracNode(node.left, node.right.denominator)
        return (res, (to_latex(node), to_latex(res)))
    return None


class FractionMultiplyRule(BaseRule):
    """Multiply a factor into a unit fraction numerator: (1/D) * R -> R/D."""

    rule_id = "algebra.fraction_multiply"
    domain = "algebra"
    rule_category = "fractions"
    phase = "simplify"
    priority = 87
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if isinstance(node, (LimitNode, DerivativeNode, IntegralNode, EvalBoundsNode)):
            return False
        if ctx.operation == "factor":
            return False
        return replace_first_matching(node, _match_fraction_multiply) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_fraction_multiply)
        assert hit is not None
        new_node, (b_lx, a_lx) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.algebra.fraction_multiply",
            explanation_params={"before": b_lx, "after": a_lx},
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
