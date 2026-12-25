"""Basic 1D derivative rules: const, variable, power, exp, ln/log_base (1A), trig/inv/hyp."""

from __future__ import annotations

from math_engine.ast.hashing import collect_symbols
from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    BinaryOpNode,
    ConstantNode,
    DerivativeNode,
    ExprNode,
    FracNode,
    FuncCallNode,
    NumberNode,
    SqrtNode,
    SymbolNode,
    UnaryOpNode,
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


def _is_var(node: ExprNode, var: str) -> bool:
    return isinstance(node, SymbolNode) and node.name == var


def _match_const(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
    if (
        isinstance(node, DerivativeNode)
        and not node.partial
        and node.order == 1
        and node.variable not in collect_symbols(node.expr)
    ):
        return (NumberNode("0"), {"expr": to_latex(node.expr), "var": node.variable})
    return None


class DerivativeConstantRule(BaseRule):
    """d/dx(c) = 0 for any expression independent of the differentiation variable."""

    rule_id = "calculus.derivative.constant"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "evaluate"
    priority = 110
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, _match_const) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_const)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.derivative.constant",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


def _match_var(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
    if (
        isinstance(node, DerivativeNode)
        and not node.partial
        and node.order == 1
        and _is_var(node.expr, node.variable)
    ):
        return (NumberNode("1"), {"var": node.variable})
    return None


class DerivativeVariableRule(BaseRule):
    """d/dx(x) = 1."""

    rule_id = "calculus.derivative.variable"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "evaluate"
    priority = 109
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, _match_var) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_var)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.derivative.variable",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


def _match_power(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
    if not (isinstance(node, DerivativeNode) and not node.partial and node.order == 1):
        return None
    var = node.variable
    if (
        isinstance(node.expr, SqrtNode)
        and node.expr.index is None
        and _is_var(node.expr.radicand, var)
    ):
        sqrt_res = FracNode(
            NumberNode("1"), BinaryOpNode("*", NumberNode("2"), SqrtNode(SymbolNode(var)))
        )
        return (sqrt_res, {"var": var, "n": "\\frac{1}{2}"})
    if isinstance(node.expr, BinaryOpNode) and node.expr.op == "^":
        base, exp = node.expr.left, node.expr.right
        if _is_var(base, var) and var not in collect_symbols(exp):
            exp_int = extract_exact_int(exp)
            if exp_int is not None:
                new_exp = int_to_node(exp_int - 1)
                if exp_int == 1:
                    pow_res: ExprNode = NumberNode("1")
                elif exp_int == 2:
                    pow_res = BinaryOpNode("*", NumberNode("2"), SymbolNode(var))
                else:
                    pow_res = BinaryOpNode(
                        "*", int_to_node(exp_int), BinaryOpNode("^", SymbolNode(var), new_exp)
                    )
            else:
                pow_res = BinaryOpNode(
                    "*",
                    exp,
                    BinaryOpNode("^", SymbolNode(var), BinaryOpNode("-", exp, NumberNode("1"))),
                )
            return (pow_res, {"var": var, "n": to_latex(exp)})
    return None


class DerivativePowerRule(BaseRule):
    """d/dx(x^n) = n * x^(n-1) and d/dx(sqrt(x)) = 1 / (2*sqrt(x))."""

    rule_id = "calculus.derivative.power_rule"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "evaluate"
    priority = 108
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, _match_power) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_power)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.derivative.power_rule",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


def _match_exp(node: ExprNode) -> tuple[ExprNode, dict[str, str]] | None:
    if not (isinstance(node, DerivativeNode) and not node.partial and node.order == 1):
        return None
    var = node.variable
    if (
        isinstance(node.expr, FuncCallNode)
        and node.expr.name == "exp"
        and len(node.expr.args) == 1
        and _is_var(node.expr.args[0], var)
    ):
        return (node.expr, {"base": "e", "var": var})
    if (
        isinstance(node.expr, BinaryOpNode)
        and node.expr.op == "^"
        and _is_var(node.expr.right, var)
    ):
        base = node.expr.left
        if isinstance(base, ConstantNode) and base.name == "e":
            return (node.expr, {"base": "e", "var": var})
        if var not in collect_symbols(base):
            res = BinaryOpNode("*", node.expr, FuncCallNode("ln", (base,)))
            return (res, {"base": to_latex(base), "var": var})
    return None


class DerivativeExponentialRule(BaseRule):
    """d/dx(e^x) = e^x and d/dx(a^x) = a^x * ln(a)."""

    rule_id = "calculus.derivative.exponential"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "evaluate"
    priority = 107
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, _match_exp) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_exp)
        assert hit is not None
        new_node, params = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.derivative.exponential",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


def _effective_base_for_log(fn: FuncCallNode, ctx: RuleContext) -> str:
    if fn.name == "ln":
        return "e"
    if fn.subscript:
        return fn.subscript
    return "10" if ctx.conventions.log_base == "log10" else "e"


class DerivativeLnRule(BaseRule):
    """d/dx(ln x) = 1/x (and bare log x when log_base='ln'), honoring Decision 1A."""

    rule_id = "calculus.derivative.ln"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "evaluate"
    priority = 107
    granularity_min = "standard"

    def _rewriter(self, ctx: RuleContext):  # type: ignore[no-untyped-def]
        def _inner(node: ExprNode) -> tuple[ExprNode, tuple[dict[str, str], str]] | None:
            if not (isinstance(node, DerivativeNode) and not node.partial and node.order == 1):
                return None
            if not (
                isinstance(node.expr, FuncCallNode)
                and node.expr.name in ("ln", "log")
                and len(node.expr.args) == 1
                and _is_var(node.expr.args[0], node.variable)
            ):
                return None
            base = _effective_base_for_log(node.expr, ctx)
            if base != "e":
                return None
            var = node.variable
            res: ExprNode = FracNode(NumberNode("1"), SymbolNode(var))
            return (res, ({"var": var}, f"{var} > 0"))

        return _inner

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, self._rewriter(ctx)) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, self._rewriter(ctx))
        assert hit is not None
        new_node, (params, dom) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.derivative.ln",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            domain_conditions_added=(dom,),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class DerivativeLogBaseRule(BaseRule):
    """d/dx(log_b x) = 1/(x ln b) for b != e (including bare log x when log_base='log10')."""

    rule_id = "calculus.derivative.log_base"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "evaluate"
    priority = 107
    granularity_min = "standard"

    def _rewriter(self, ctx: RuleContext):  # type: ignore[no-untyped-def]
        def _inner(node: ExprNode) -> tuple[ExprNode, tuple[dict[str, str], str]] | None:
            if not (isinstance(node, DerivativeNode) and not node.partial and node.order == 1):
                return None
            if not (
                isinstance(node.expr, FuncCallNode)
                and node.expr.name in ("ln", "log")
                and len(node.expr.args) == 1
                and _is_var(node.expr.args[0], node.variable)
            ):
                return None
            base = _effective_base_for_log(node.expr, ctx)
            if base == "e":
                return None
            var = node.variable
            base_node: ExprNode = (
                NumberNode(base) if base.replace(".", "", 1).isdigit() else SymbolNode(base)
            )
            res: ExprNode = FracNode(
                NumberNode("1"),
                BinaryOpNode("*", SymbolNode(var), FuncCallNode("ln", (base_node,))),
            )
            return (res, ({"var": var, "base": base}, f"{var} > 0"))

        return _inner

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, self._rewriter(ctx)) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, self._rewriter(ctx))
        assert hit is not None
        new_node, (params, dom) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.derivative.log_base",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            domain_conditions_added=(dom,),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


# Backwards-compatible alias for any external import
DerivativeLogRule = DerivativeLogBaseRule


def _trig_derivative_expr(name: str, var: str) -> tuple[ExprNode, str] | None:
    x = SymbolNode(var)
    if name == "sin":
        return (FuncCallNode("cos", (x,)), "rules.calculus.derivative.trig")
    if name == "cos":
        return (UnaryOpNode("-", FuncCallNode("sin", (x,))), "rules.calculus.derivative.trig")
    if name == "tan":
        return (
            FracNode(
                NumberNode("1"), BinaryOpNode("^", FuncCallNode("cos", (x,)), NumberNode("2"))
            ),
            "rules.calculus.derivative.trig",
        )
    if name == "cot":
        return (
            UnaryOpNode(
                "-",
                FracNode(
                    NumberNode("1"), BinaryOpNode("^", FuncCallNode("sin", (x,)), NumberNode("2"))
                ),
            ),
            "rules.calculus.derivative.trig",
        )
    if name == "arcsin":
        return (
            FracNode(
                NumberNode("1"),
                SqrtNode(BinaryOpNode("-", NumberNode("1"), BinaryOpNode("^", x, NumberNode("2")))),
            ),
            "rules.calculus.derivative.inverse_trig",
        )
    if name == "arccos":
        return (
            UnaryOpNode(
                "-",
                FracNode(
                    NumberNode("1"),
                    SqrtNode(
                        BinaryOpNode("-", NumberNode("1"), BinaryOpNode("^", x, NumberNode("2")))
                    ),
                ),
            ),
            "rules.calculus.derivative.inverse_trig",
        )
    if name == "arctan":
        return (
            FracNode(
                NumberNode("1"),
                BinaryOpNode("+", NumberNode("1"), BinaryOpNode("^", x, NumberNode("2"))),
            ),
            "rules.calculus.derivative.inverse_trig",
        )
    if name == "sinh":
        return (FuncCallNode("cosh", (x,)), "rules.calculus.derivative.hyperbolic")
    if name == "cosh":
        return (FuncCallNode("sinh", (x,)), "rules.calculus.derivative.hyperbolic")
    if name == "tanh":
        return (
            FracNode(
                NumberNode("1"), BinaryOpNode("^", FuncCallNode("cosh", (x,)), NumberNode("2"))
            ),
            "rules.calculus.derivative.hyperbolic",
        )
    return None


def _match_trig_family(target_key: str):  # type: ignore[no-untyped-def]
    def _inner(node: ExprNode) -> tuple[ExprNode, tuple[str, dict[str, str]]] | None:
        if not (isinstance(node, DerivativeNode) and not node.partial and node.order == 1):
            return None
        if (
            isinstance(node.expr, FuncCallNode)
            and len(node.expr.args) == 1
            and _is_var(node.expr.args[0], node.variable)
        ):
            found = _trig_derivative_expr(node.expr.name, node.variable)
            if found is not None and found[1] == target_key:
                res, key = found
                return (res, (key, {"fn": node.expr.name, "var": node.variable}))
        return None

    return _inner


class DerivativeTrigRule(BaseRule):
    """Basic derivatives of trigonometric functions (sin, cos, tan, cot)."""

    rule_id = "calculus.derivative.trig"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "evaluate"
    priority = 107
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, _match_trig_family("rules.calculus.derivative.trig"))
            is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, _match_trig_family("rules.calculus.derivative.trig"))
        assert hit is not None
        new_node, (exp_key, params) = hit
        return RuleApplication(
            after=new_node,
            explanation_key=exp_key,
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class DerivativeInverseTrigRule(BaseRule):
    """Basic derivatives of inverse trigonometric functions (arcsin, arccos, arctan)."""

    rule_id = "calculus.derivative.inverse_trig"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "evaluate"
    priority = 107
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(
                node, _match_trig_family("rules.calculus.derivative.inverse_trig")
            )
            is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(
            node, _match_trig_family("rules.calculus.derivative.inverse_trig")
        )
        assert hit is not None
        new_node, (exp_key, params) = hit
        return RuleApplication(
            after=new_node,
            explanation_key=exp_key,
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class DerivativeHyperbolicRule(BaseRule):
    """Basic derivatives of hyperbolic functions (sinh, cosh, tanh)."""

    rule_id = "calculus.derivative.hyperbolic"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "evaluate"
    priority = 107
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, _match_trig_family("rules.calculus.derivative.hyperbolic"))
            is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(
            node, _match_trig_family("rules.calculus.derivative.hyperbolic")
        )
        assert hit is not None
        new_node, (exp_key, params) = hit
        return RuleApplication(
            after=new_node,
            explanation_key=exp_key,
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
