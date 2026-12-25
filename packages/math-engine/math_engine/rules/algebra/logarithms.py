"""Logarithm rules fully respecting ConventionProfile.log_base (ln vs log10 — Decision 1A)."""

from __future__ import annotations

import math

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    ConstantNode,
    ExprNode,
    FracNode,
    FuncCallNode,
    NumberNode,
)
from math_engine.rules.algebra._helpers import extract_exact_int, int_to_node
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    replace_first_matching,
)
from math_engine.verifier.symbolic_sympy import verify_symbolic_equivalence
from shared_schemas import VerificationResult


def _effective_log_base(fn: FuncCallNode, ctx: RuleContext) -> str:
    """Return 'e', '10', or numeric base string for ln / log / log_b."""
    if fn.name == "ln":
        return "e"
    if fn.subscript:
        return fn.subscript
    return "10" if ctx.conventions.log_base == "log10" else "e"


class LogSpecialValuesRule(BaseRule):
    """Evaluate exact log values: ln(1)=0, ln(e)=1, log_10(10^k)=k, honoring log_base."""

    rule_id = "algebra.log.special_values"
    domain = "algebra"
    rule_category = "logarithms"
    phase = "evaluate"
    priority = 94
    granularity_min = "standard"

    def _rewriter(self, ctx: RuleContext):  # type: ignore[no-untyped-def]
        def _inner(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
            if not (
                isinstance(node, FuncCallNode)
                and node.name in ("ln", "log")
                and len(node.args) == 1
            ):
                return None
            base = _effective_log_base(node, ctx)
            arg = node.args[0]
            if extract_exact_int(arg) == 1:
                return (NumberNode("0"), {"expr": to_latex(node), "result": "0", "base": base})
            if base == "e" and isinstance(arg, ConstantNode) and arg.name == "e":
                return (NumberNode("1"), {"expr": to_latex(node), "result": "1", "base": "e"})
            arg_int = extract_exact_int(arg)
            if base.isdigit() and arg_int is not None and arg_int > 1:
                b_int = int(base)
                if b_int > 1:
                    val = round(math.log(arg_int, b_int))
                    if b_int**val == arg_int:
                        res = int_to_node(val)
                        return (res, {"expr": to_latex(node), "result": str(val), "base": base})
            return None

        return _inner

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, self._rewriter(ctx)) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, self._rewriter(ctx))
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.algebra.log.special_values",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class LogPowerRule(BaseRule):
    """Apply log_b(a^k) = k * log_b(a) with domain condition a > 0."""

    rule_id = "algebra.log.power_rule"
    domain = "algebra"
    rule_category = "logarithms"
    phase = "transform"
    priority = 87
    granularity_min = "standard"

    def _rewriter(self, ctx: RuleContext):  # type: ignore[no-untyped-def]
        def _inner(node: ExprNode) -> tuple[ExprNode, tuple[dict[str, str], str]] | None:
            if not (
                isinstance(node, FuncCallNode)
                and node.name in ("ln", "log")
                and len(node.args) == 1
            ):
                return None
            arg = node.args[0]
            if not (isinstance(arg, BinaryOpNode) and arg.op == "^"):
                return None
            base_expr = arg.left
            exp_expr = arg.right
            log_call = FuncCallNode(name=node.name, args=(base_expr,), subscript=node.subscript)
            new_node = BinaryOpNode("*", exp_expr, log_call)
            dom = f"{to_latex(base_expr)} > 0"
            return (
                new_node,
                (
                    {
                        "arg": to_latex(base_expr),
                        "exp": to_latex(exp_expr),
                        "base": _effective_log_base(node, ctx),
                    },
                    dom,
                ),
            )

        return _inner

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, self._rewriter(ctx)) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, self._rewriter(ctx))
        assert hit is not None
        new_node, (params, dom) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.algebra.log.power_rule",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            domain_conditions_added=(dom,),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class LogCombineRule(BaseRule):
    """Combine log_b(u) + log_b(v) = log_b(u*v) and log_b(u) - log_b(v) = log_b(u/v)."""

    rule_id = "algebra.log.product_quotient"
    domain = "algebra"
    rule_category = "logarithms"
    phase = "transform"
    priority = 83
    granularity_min = "standard"

    def _rewriter(self, ctx: RuleContext):  # type: ignore[no-untyped-def]
        def _inner(
            node: ExprNode,
        ) -> tuple[ExprNode, tuple[dict[str, str], tuple[str, ...]]] | None:
            if not (isinstance(node, BinaryOpNode) and node.op in ("+", "-")):
                return None
            left_fn, right_fn = node.left, node.right
            if not (
                isinstance(left_fn, FuncCallNode)
                and isinstance(right_fn, FuncCallNode)
                and left_fn.name in ("ln", "log")
                and right_fn.name in ("ln", "log")
                and len(left_fn.args) == 1
                and len(right_fn.args) == 1
            ):
                return None
            base_l = _effective_log_base(left_fn, ctx)
            base_r = _effective_log_base(right_fn, ctx)
            if base_l != base_r:
                return None
            u, v = left_fn.args[0], right_fn.args[0]
            combined_arg: ExprNode = BinaryOpNode("*", u, v) if node.op == "+" else FracNode(u, v)
            new_node = FuncCallNode(
                name=left_fn.name, args=(combined_arg,), subscript=left_fn.subscript
            )
            doms = (f"{to_latex(u)} > 0", f"{to_latex(v)} > 0")
            return (new_node, ({"op": node.op, "base": base_l}, doms))

        return _inner

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, self._rewriter(ctx)) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, self._rewriter(ctx))
        assert hit is not None
        new_node, (params, doms) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.algebra.log.product_quotient",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            domain_conditions_added=doms,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class LogChangeOfBaseRule(BaseRule):
    """Rewrite non-natural log_b(x) as ln(x) / ln(b) when requested via change_of_base."""

    rule_id = "algebra.log.change_of_base"
    domain = "algebra"
    rule_category = "logarithms"
    phase = "transform"
    priority = 75
    granularity_min = "standard"

    def _rewriter(self, ctx: RuleContext):  # type: ignore[no-untyped-def]
        def _inner(node: ExprNode) -> tuple[ExprNode, tuple[dict[str, str], str]] | None:
            if not (isinstance(node, FuncCallNode) and node.name == "log" and len(node.args) == 1):
                return None
            base = _effective_log_base(node, ctx)
            if base == "e":
                return None
            if not base.isdigit():
                return None
            arg = node.args[0]
            base_node = NumberNode(base)
            new_node = FracNode(
                FuncCallNode("ln", (arg,)),
                FuncCallNode("ln", (base_node,)),
            )
            dom = f"{to_latex(arg)} > 0"
            return (new_node, ({"base": base, "arg": to_latex(arg)}, dom))

        return _inner

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if ctx.operation != "change_of_base":
            # Also auto-apply for non-10 explicit bases like log_2(5)
            hit = replace_first_matching(node, self._rewriter(ctx))
            if hit is None:
                return False
            return bool(hit[1][0]["base"] != "10")
        return replace_first_matching(node, self._rewriter(ctx)) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, self._rewriter(ctx))
        assert hit is not None
        new_node, (params, dom) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.algebra.log.change_of_base",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            domain_conditions_added=(dom,),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
