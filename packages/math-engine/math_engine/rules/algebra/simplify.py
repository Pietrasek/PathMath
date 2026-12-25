"""Core algebraic simplification rules: constant eval, identities, like terms."""

from __future__ import annotations

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    DerivativeNode,
    EvalBoundsNode,
    ExprNode,
    IntegralNode,
    LimitNode,
    NumberNode,
    SymbolNode,
    UnaryOpNode,
)
from math_engine.rules.algebra._helpers import (
    build_var_term,
    extract_exact_int,
    int_to_node,
    is_one,
    is_simple_var_term,
    is_zero,
)
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    replace_first_matching,
)
from math_engine.verifier.symbolic_sympy import verify_symbolic_equivalence
from shared_schemas import VerificationResult


def _eval_binary_ints(op: str, left: int, right: int) -> int | None:
    if op == "+":
        return left + right
    if op == "-":
        return left - right
    if op == "*":
        return left * right
    if op == "^" and 0 <= right <= 12 and abs(left) <= 1000:
        return int(left**right)
    return None


def _match_const_eval(node: ExprNode) -> tuple[ExprNode, tuple[str, str]] | None:
    if isinstance(node, BinaryOpNode):
        lv = extract_exact_int(node.left)
        rv = extract_exact_int(node.right)
        if lv is not None and rv is not None:
            res = _eval_binary_ints(node.op, lv, rv)
            if res is not None:
                return (int_to_node(res), (to_latex(node), str(res)))
    return None


class ConstEvalRule(BaseRule):
    """Evaluate one elementary integer operation at a time (line by line)."""

    rule_id = "algebra.const_eval"
    domain = "algebra"
    rule_category = "arithmetic"
    phase = "evaluate"
    priority = 100
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if isinstance(node, (LimitNode, DerivativeNode, IntegralNode, EvalBoundsNode)):
            return False
        if ctx.operation == "factor":
            return False
        return replace_first_matching(node, _match_const_eval) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_const_eval)
        assert hit is not None
        new_node, (expr_b, expr_a) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.algebra.const_eval",
            explanation_params={"expr": expr_b, "result": expr_a},
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


def _match_identity(node: ExprNode) -> tuple[ExprNode, tuple[str, str]] | None:
    if isinstance(node, UnaryOpNode):
        if node.op == "+":
            return (node.operand, (to_latex(node), to_latex(node.operand)))
        if node.op == "-" and isinstance(node.operand, UnaryOpNode) and node.operand.op == "-":
            return (node.operand.operand, (to_latex(node), to_latex(node.operand.operand)))
        if node.op == "-" and is_zero(node.operand):
            return (NumberNode("0"), (to_latex(node), "0"))
    if isinstance(node, BinaryOpNode):
        if node.op == "+" and is_zero(node.right):
            return (node.left, (to_latex(node), to_latex(node.left)))
        if node.op == "+" and is_zero(node.left):
            return (node.right, (to_latex(node), to_latex(node.right)))
        if node.op == "-" and is_zero(node.right):
            return (node.left, (to_latex(node), to_latex(node.left)))
        if node.op == "-" and is_zero(node.left):
            res: ExprNode = UnaryOpNode("-", node.right)
            return (res, (to_latex(node), to_latex(res)))
        if node.op == "*" and (is_zero(node.left) or is_zero(node.right)):
            return (NumberNode("0"), (to_latex(node), "0"))
        if node.op == "*" and is_one(node.left):
            return (node.right, (to_latex(node), to_latex(node.right)))
        if node.op == "*" and is_one(node.right):
            return (node.left, (to_latex(node), to_latex(node.left)))
        if node.op == "*" and extract_exact_int(node.left) == -1:
            res = UnaryOpNode("-", node.right)
            return (res, (to_latex(node), to_latex(res)))
        if node.op == "*" and extract_exact_int(node.right) == -1:
            res = UnaryOpNode("-", node.left)
            return (res, (to_latex(node), to_latex(res)))
        if node.op == "^" and is_one(node.right):
            return (node.left, (to_latex(node), to_latex(node.left)))
        if node.op == "^" and is_zero(node.right) and not is_zero(node.left):
            return (NumberNode("1"), (to_latex(node), "1"))
        if node.op == "^" and is_zero(node.left) and not is_zero(node.right):
            rv = extract_exact_int(node.right)
            if rv is not None and rv > 0:
                return (NumberNode("0"), (to_latex(node), "0"))
        if node.op == "^" and is_one(node.left):
            return (NumberNode("1"), (to_latex(node), "1"))
        if node.op == "-" and to_latex(node.left) == to_latex(node.right):
            return (NumberNode("0"), (to_latex(node), "0"))
    return None


class IdentityEliminationRule(BaseRule):
    """Eliminate additive 0, multiplicative 1/0, trivial powers, and double negation."""

    rule_id = "algebra.identity_zero_one"
    domain = "algebra"
    rule_category = "simplification"
    phase = "simplify"
    priority = 95
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if isinstance(node, (LimitNode, DerivativeNode, IntegralNode, EvalBoundsNode)):
            return False
        if ctx.operation in ("factor",):
            return False
        return replace_first_matching(node, _match_identity) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_identity)
        assert hit is not None
        new_node, (b_lx, a_lx) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.algebra.identity_zero_one",
            explanation_params={"before": b_lx, "after": a_lx},
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


def _match_like_terms(node: ExprNode) -> tuple[ExprNode, tuple[str, str]] | None:
    if isinstance(node, BinaryOpNode) and node.op in ("+", "-"):
        tl = is_simple_var_term(node.left)
        tr = is_simple_var_term(node.right)
        if tl is not None and tr is not None and tl[1] == tr[1] and tl[2] == tr[2]:
            coeff = tl[0] + tr[0] if node.op == "+" else tl[0] - tr[0]
            res = build_var_term(coeff, tl[1], tl[2])
            return (res, (to_latex(node), to_latex(res)))
    if isinstance(node, BinaryOpNode) and node.op == "*":
        # x * x -> x^2, x^a * x^b -> x^(a+b)
        tl = is_simple_var_term(node.left)
        tr = is_simple_var_term(node.right)
        if tl is not None and tr is not None and tl[1] == tr[1]:
            res = build_var_term(tl[0] * tr[0], tl[1], tl[2] + tr[2])
            return (res, (to_latex(node), to_latex(res)))
        # Fold constant factors: c * (a * expr) -> (c*a) * expr, (a * expr) * c -> (a*c) * expr
        cl = extract_exact_int(node.left)
        cr = extract_exact_int(node.right)
        if cl is not None and isinstance(node.right, BinaryOpNode) and node.right.op == "*":
            al = extract_exact_int(node.right.left)
            if al is not None:
                res = BinaryOpNode("*", int_to_node(cl * al), node.right.right)
                return (res, (to_latex(node), to_latex(res)))
        if cr is not None and isinstance(node.left, BinaryOpNode) and node.left.op == "*":
            al = extract_exact_int(node.left.left)
            if al is not None:
                res = BinaryOpNode("*", int_to_node(al * cr), node.left.right)
                return (res, (to_latex(node), to_latex(res)))
        # x * c -> c * x
        if isinstance(node.left, SymbolNode) and cr is not None:
            res = BinaryOpNode("*", node.right, node.left)
            return (res, (to_latex(node), to_latex(res)))
    return None


class CombineLikeTermsRule(BaseRule):
    """Combine like polynomial terms (e.g. 3x + 2x = 5x, x + x = 2x, x * x = x^2)."""

    rule_id = "algebra.combine_like_terms"
    domain = "algebra"
    rule_category = "simplification"
    phase = "simplify"
    priority = 88
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if isinstance(node, (LimitNode, DerivativeNode, IntegralNode, EvalBoundsNode)):
            return False
        if ctx.operation == "factor":
            return False
        return replace_first_matching(node, _match_like_terms) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_like_terms)
        assert hit is not None
        new_node, (b_lx, a_lx) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.algebra.combine_like_terms",
            explanation_params={"before": b_lx, "after": a_lx},
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
