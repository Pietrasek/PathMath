"""Chain rule for composite functions with explicit u = g(x) substeps (Decision 2A & 1A)."""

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
from math_engine.rules.algebra._helpers import extract_exact_int, int_to_node, passed_symbolic
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    SubstepDraft,
    replace_first_matching,
)
from math_engine.verifier.symbolic_sympy import verify_symbolic_equivalence
from shared_schemas import VerificationResult


def _outer_deriv_for_func(
    fn: FuncCallNode,
    inner: ExprNode,
    ctx: RuleContext,
) -> tuple[ExprNode, str, str, tuple[str, ...]] | None:
    """Return (df/du substituted with inner, outer_expr_u_latex, df_du_latex, domain_conds)."""
    u = SymbolNode("u")
    name = fn.name
    doms: tuple[str, ...] = ()

    if name == "ln":
        df_du = FracNode(NumberNode("1"), u)
        df_g: ExprNode = FracNode(NumberNode("1"), inner)
        doms = (f"{to_latex(inner)} > 0",)
        return (df_g, "\\ln(u)", to_latex(df_du), doms)
    if name == "log":
        base = fn.subscript or ("10" if ctx.conventions.log_base == "log10" else "e")
        doms = (f"{to_latex(inner)} > 0",)
        if base == "e":
            return (FracNode(NumberNode("1"), inner), "\\log(u)", "\\frac{1}{u}", doms)
        base_node: ExprNode = (
            NumberNode(base) if base.replace(".", "", 1).isdigit() else SymbolNode(base)
        )
        ln_b = FuncCallNode("ln", (base_node,))
        return (
            FracNode(NumberNode("1"), BinaryOpNode("*", inner, ln_b)),
            f"\\log_{{{base}}}(u)",
            to_latex(FracNode(NumberNode("1"), BinaryOpNode("*", u, ln_b))),
            doms,
        )
    if name == "exp":
        return (FuncCallNode("exp", (inner,)), "\\exp(u)", "\\exp(u)", ())
    if name == "sin":
        return (FuncCallNode("cos", (inner,)), "\\sin(u)", "\\cos(u)", ())
    if name == "cos":
        return (UnaryOpNode("-", FuncCallNode("sin", (inner,))), "\\cos(u)", "-\\sin(u)", ())
    if name == "tan":
        return (
            FracNode(
                NumberNode("1"), BinaryOpNode("^", FuncCallNode("cos", (inner,)), NumberNode("2"))
            ),
            "\\tan(u)",
            "\\frac{1}{\\cos^{2}(u)}",
            (),
        )
    if name == "cot":
        return (
            UnaryOpNode(
                "-",
                FracNode(
                    NumberNode("1"),
                    BinaryOpNode("^", FuncCallNode("sin", (inner,)), NumberNode("2")),
                ),
            ),
            "\\cot(u)",
            "-\\frac{1}{\\sin^{2}(u)}",
            (),
        )
    if name == "arcsin":
        return (
            FracNode(
                NumberNode("1"),
                SqrtNode(
                    BinaryOpNode("-", NumberNode("1"), BinaryOpNode("^", inner, NumberNode("2")))
                ),
            ),
            "\\arcsin(u)",
            "\\frac{1}{\\sqrt{1 - u^{2}}}",
            (),
        )
    if name == "arccos":
        return (
            UnaryOpNode(
                "-",
                FracNode(
                    NumberNode("1"),
                    SqrtNode(
                        BinaryOpNode(
                            "-", NumberNode("1"), BinaryOpNode("^", inner, NumberNode("2"))
                        )
                    ),
                ),
            ),
            "\\arccos(u)",
            "-\\frac{1}{\\sqrt{1 - u^{2}}}",
            (),
        )
    if name == "arctan":
        return (
            FracNode(
                NumberNode("1"),
                BinaryOpNode("+", NumberNode("1"), BinaryOpNode("^", inner, NumberNode("2"))),
            ),
            "\\arctan(u)",
            "\\frac{1}{1 + u^{2}}",
            (),
        )
    if name == "sinh":
        return (FuncCallNode("cosh", (inner,)), "\\sinh(u)", "\\cosh(u)", ())
    if name == "cosh":
        return (FuncCallNode("sinh", (inner,)), "\\cosh(u)", "\\sinh(u)", ())
    if name == "tanh":
        return (
            FracNode(
                NumberNode("1"), BinaryOpNode("^", FuncCallNode("cosh", (inner,)), NumberNode("2"))
            ),
            "\\tanh(u)",
            "\\frac{1}{\\cosh^{2}(u)}",
            (),
        )
    return None


class DerivativeChainRule(BaseRule):
    """Differentiate f(g(x)) = f'(g(x)) * d/dx(g(x)) with explicit u = g(x) substeps."""

    rule_id = "calculus.derivative.chain_rule"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "transform"
    priority = 104
    granularity_min = "standard"

    def _rewriter(self, ctx: RuleContext):  # type: ignore[no-untyped-def]
        def _inner(
            node: ExprNode,
        ) -> tuple[ExprNode, tuple[list[SubstepDraft], dict[str, str], tuple[str, ...]]] | None:
            if not (isinstance(node, DerivativeNode) and not node.partial and node.order == 1):
                return None
            var = node.variable
            expr = node.expr

            # Case 1: FuncCallNode(g(x)) where g(x) is not bare var
            if isinstance(expr, FuncCallNode) and len(expr.args) == 1:
                arg = expr.args[0]
                if isinstance(arg, SymbolNode) and arg.name == var:
                    return None
                if var not in collect_symbols(arg):
                    return None
                found = _outer_deriv_for_func(expr, arg, ctx)
                if found is None:
                    return None
                df_g, outer_u_lx, df_du_lx, doms = found
                inner_deriv = DerivativeNode(expr=arg, variable=var, order=1)
                new_node = BinaryOpNode("*", df_g, inner_deriv)
                substeps = self._build_substeps(outer_u_lx, to_latex(arg), df_du_lx, var, doms)
                return (
                    new_node,
                    (substeps, {"outer": outer_u_lx, "inner": to_latex(arg)}, doms),
                )

            # Case 2: (g(x))^n where g(x) is composite and n is const wrt var
            if isinstance(expr, BinaryOpNode) and expr.op == "^":
                base, exp = expr.left, expr.right
                if (
                    var in collect_symbols(base)
                    and not (isinstance(base, SymbolNode) and base.name == var)
                    and var not in collect_symbols(exp)
                ):
                    exp_int = extract_exact_int(exp)
                    new_exp = (
                        int_to_node(exp_int - 1)
                        if exp_int is not None
                        else BinaryOpNode("-", exp, NumberNode("1"))
                    )
                    outer_g = (
                        BinaryOpNode("*", exp, base)
                        if exp_int == 2
                        else BinaryOpNode("*", exp, BinaryOpNode("^", base, new_exp))
                    )
                    inner_deriv = DerivativeNode(expr=base, variable=var, order=1)
                    new_node = BinaryOpNode("*", outer_g, inner_deriv)
                    outer_u_lx = f"u^{{{to_latex(exp)}}}"
                    df_du_lx = f"{to_latex(exp)} \\cdot u^{{{to_latex(new_exp)}}}"
                    substeps = self._build_substeps(outer_u_lx, to_latex(base), df_du_lx, var, ())
                    return (
                        new_node,
                        (substeps, {"outer": outer_u_lx, "inner": to_latex(base)}, ()),
                    )

                # Case 3: e^{g(x)} or a^{g(x)} where g(x) depends on var and is not bare var
                if (
                    var not in collect_symbols(base)
                    and var in collect_symbols(exp)
                    and not (isinstance(exp, SymbolNode) and exp.name == var)
                ):
                    inner_deriv = DerivativeNode(expr=exp, variable=var, order=1)
                    if isinstance(base, ConstantNode) and base.name == "e":
                        new_node = BinaryOpNode("*", expr, inner_deriv)
                        substeps = self._build_substeps("e^{u}", to_latex(exp), "e^{u}", var, ())
                        return (
                            new_node,
                            (substeps, {"outer": "e^{u}", "inner": to_latex(exp)}, ()),
                        )
                    factor = BinaryOpNode("*", expr, FuncCallNode("ln", (base,)))
                    new_node = BinaryOpNode("*", factor, inner_deriv)
                    outer_u_lx = f"{to_latex(base)}^{{u}}"
                    df_du_lx = f"{to_latex(base)}^{{u}} \\cdot \\ln({to_latex(base)})"
                    substeps = self._build_substeps(outer_u_lx, to_latex(exp), df_du_lx, var, ())
                    return (new_node, (substeps, {"outer": outer_u_lx, "inner": to_latex(exp)}, ()))

            # Case 4: sqrt(g(x)) where g(x) is not bare var
            if isinstance(expr, SqrtNode) and expr.index is None:
                rad = expr.radicand
                if var in collect_symbols(rad) and not (
                    isinstance(rad, SymbolNode) and rad.name == var
                ):
                    df_g = FracNode(NumberNode("1"), BinaryOpNode("*", NumberNode("2"), expr))
                    inner_deriv = DerivativeNode(expr=rad, variable=var, order=1)
                    new_node = BinaryOpNode("*", df_g, inner_deriv)
                    doms = (f"{to_latex(rad)} > 0",)
                    substeps = self._build_substeps(
                        "\\sqrt{u}", to_latex(rad), "\\frac{1}{2\\sqrt{u}}", var, doms
                    )
                    return (
                        new_node,
                        (substeps, {"outer": "\\sqrt{u}", "inner": to_latex(rad)}, doms),
                    )

            return None

        return _inner

    def _build_substeps(
        self,
        outer_u_lx: str,
        inner_lx: str,
        df_du_lx: str,
        var: str,
        doms: tuple[str, ...],
    ) -> list[SubstepDraft]:
        return [
            SubstepDraft(
                rule_id="calculus.derivative.chain_identify",
                rule_category="differentiation",
                granularity_min="detailed",
                explanation_key="rules.calculus.derivative.chain_identify",
                explanation_params={"outer": outer_u_lx, "inner": inner_lx},
                before_latex=f"f(u) = {outer_u_lx}",
                after_latex=f"u = {inner_lx}",
                equation_line_latex=f"f(u) = {outer_u_lx},\\quad u = {inner_lx}",
                verification=passed_symbolic(),
                domain_conditions_added=doms,
            ),
            SubstepDraft(
                rule_id="calculus.derivative.chain_outer",
                rule_category="differentiation",
                granularity_min="detailed",
                explanation_key="rules.calculus.derivative.chain_outer",
                explanation_params={"df_du": df_du_lx, "var": var},
                before_latex=f"\\frac{{d}}{{du}} {outer_u_lx}",
                after_latex=df_du_lx,
                equation_line_latex=f"\\frac{{df}}{{du}} = {df_du_lx}",
                verification=passed_symbolic(),
            ),
        ]

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return replace_first_matching(node, self._rewriter(ctx)) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, self._rewriter(ctx))
        assert hit is not None
        new_node, (substeps, params, doms) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.derivative.chain_rule",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            substeps=tuple(substeps),
            domain_conditions_added=doms,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
