"""Implicit differentiation rule for equations F(x, y) = G(x, y)."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import EquationNode, ExprNode
from math_engine.rules.algebra._helpers import format_sympy_latex, passed_symbolic
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import VerificationResult


def _parse_implicit_vars(operation: str) -> tuple[str, str]:
    # Format: implicit_derivative or implicit_derivative:y:x
    parts = operation.split(":")
    if len(parts) == 3:
        return (parts[1], parts[2])
    return ("y", "x")


class ImplicitDerivativeRule(BaseRule):
    """Compute dy/dx for F(x, y) = G(x, y) when operation starts with implicit_derivative."""

    rule_id = "calculus.derivative.implicit"
    domain = "calculus_1d"
    rule_category = "differentiation"
    phase = "evaluate"
    priority = 114
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[ExprNode, list[SubstepDraft], dict[str, str], str] | None:
        if not ctx.operation.startswith("implicit_derivative"):
            return None
        if not (isinstance(node, EquationNode) and node.relation == "="):
            return None
        dep_name, ind_name = _parse_implicit_vars(ctx.operation)
        eq_sp = ast_to_sympy(node, ctx.assumptions, ctx.conventions)
        if not isinstance(eq_sp, sp.Equality):
            return None
        x = sp.Symbol(ind_name)
        y = sp.Symbol(dep_name)
        f_expr = sp.simplify(eq_sp.lhs - eq_sp.rhs)
        df_dx = sp.diff(f_expr, x)
        df_dy = sp.diff(f_expr, y)
        if df_dy == 0:
            return None
        dy_dx = sp.simplify(-df_dx / df_dy)
        after_ast = sympy_to_ast(dy_dx)
        if after_ast is None:
            return None
        dom = f"{format_sympy_latex(df_dy)} \\neq 0"
        substeps = [
            SubstepDraft(
                rule_id="calculus.derivative.implicit_diff_both",
                rule_category="differentiation",
                granularity_min="detailed",
                explanation_key="rules.calculus.derivative.implicit_diff_both",
                explanation_params={"ind": ind_name, "dep": dep_name},
                before_latex=to_latex(node),
                after_latex=(
                    f"{format_sympy_latex(df_dx)} + "
                    f"({format_sympy_latex(df_dy)}) \\frac{{d{dep_name}}}{{d{ind_name}}} = 0"
                ),
                equation_line_latex=(
                    f"\\frac{{d}}{{d{ind_name}}}\\left({format_sympy_latex(f_expr)}\\right) = "
                    f"{format_sympy_latex(df_dx)} + ({format_sympy_latex(df_dy)}) "
                    f"\\frac{{d{dep_name}}}{{d{ind_name}}} = 0"
                ),
                verification=passed_symbolic(),
            ),
            SubstepDraft(
                rule_id="calculus.derivative.implicit_isolate",
                rule_category="differentiation",
                granularity_min="detailed",
                explanation_key="rules.calculus.derivative.implicit_isolate",
                explanation_params={"ind": ind_name, "dep": dep_name},
                before_latex=(
                    f"({format_sympy_latex(df_dy)}) \\frac{{d{dep_name}}}{{d{ind_name}}} = "
                    f"{format_sympy_latex(-df_dx)}"
                ),
                after_latex=f"\\frac{{d{dep_name}}}{{d{ind_name}}} = {format_sympy_latex(dy_dx)}",
                equation_line_latex=(
                    f"\\frac{{d{dep_name}}}{{d{ind_name}}} = "
                    f"-\\frac{{{format_sympy_latex(df_dx)}}}{{{format_sympy_latex(df_dy)}}} = "
                    f"{format_sympy_latex(dy_dx)}"
                ),
                verification=passed_symbolic(),
                domain_conditions_added=(dom,),
            ),
        ]
        return (after_ast, substeps, {"dep": dep_name, "ind": ind_name}, dom)

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        after_ast, substeps, params, dom = hit
        dep, ind = params["dep"], params["ind"]
        return RuleApplication(
            after=after_ast,
            explanation_key="rules.calculus.derivative.implicit",
            explanation_params=params,
            equation_line_latex=f"\\frac{{d{dep}}}{{d{ind}}} = {to_latex(after_ast)}",
            substeps=tuple(substeps),
            domain_conditions_added=(dom,),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        hit = self._analyze(before, ctx)
        if hit is None:
            return VerificationResult(
                method="symbolic_sympy",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        expected_ast = hit[0]
        eq_sp = ast_to_sympy(before, ctx.assumptions, ctx.conventions)
        ans_sp = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        exp_sp = ast_to_sympy(expected_ast, ctx.assumptions, ctx.conventions)
        if eq_sp is None or ans_sp is None or exp_sp is None:
            return VerificationResult(
                method="symbolic_sympy",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        passed = bool(sp.simplify(ans_sp - exp_sp) == 0)
        return VerificationResult(
            method="symbolic_sympy",
            status="passed" if passed else "failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )
