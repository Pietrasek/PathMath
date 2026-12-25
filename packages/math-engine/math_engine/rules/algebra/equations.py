"""Step-by-step equation solvers: linear, quadratic (Delta substeps), and rational."""

from __future__ import annotations

import contextlib
from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import EquationNode, ExprNode, SolutionSetNode
from math_engine.rules.algebra._helpers import format_sympy_latex, passed_symbolic
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.verifier.symbolic_sympy import (
    ast_to_sympy,
    sympy_to_ast,
    verify_symbolic_equivalence,
)
from shared_schemas import VerificationResult


class LinearEquationRule(BaseRule):
    """Solve single-variable linear equation ax + b = c step by step."""

    rule_id = "algebra.equation.linear"
    domain = "algebra"
    rule_category = "equations"
    phase = "evaluate"
    priority = 72
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[SolutionSetNode, list[SubstepDraft], dict[str, str]] | None:
        if not (isinstance(node, EquationNode) and node.relation == "="):
            return None
        eq_sp = ast_to_sympy(node, ctx.assumptions, ctx.conventions)
        if not isinstance(eq_sp, sp.Equality):
            return None
        if eq_sp.has(sp.Derivative, sp.Limit, sp.Integral):
            return None
        syms = sorted(eq_sp.free_symbols, key=lambda s: s.name)
        if len(syms) != 1:
            return None
        var = syms[0]
        diff = sp.expand(eq_sp.lhs - eq_sp.rhs)
        if not diff.is_polynomial(var):
            return None
        poly = sp.Poly(diff, var)
        if poly.degree() != 1:
            return None
        a, b = poly.all_coeffs()
        if a == 0:
            return None
        root = sp.simplify(-b / a)
        root_ast = sympy_to_ast(root)
        if root_ast is None:
            return None

        rhs_moved = sp.simplify(-b)
        substeps = [
            SubstepDraft(
                rule_id="algebra.equation.move_terms",
                rule_category="equations",
                granularity_min="detailed",
                explanation_key="rules.algebra.equation.move_terms",
                explanation_params={"var": var.name},
                before_latex=to_latex(node),
                after_latex=f"{format_sympy_latex(a * var)} = {format_sympy_latex(rhs_moved)}",
                equation_line_latex=(
                    f"{format_sympy_latex(a * var)} = {format_sympy_latex(rhs_moved)}"
                ),
                verification=passed_symbolic(),
            ),
            SubstepDraft(
                rule_id="algebra.equation.divide_both_sides",
                rule_category="equations",
                granularity_min="detailed",
                explanation_key="rules.algebra.equation.divide_both_sides",
                explanation_params={"divisor": format_sympy_latex(a)},
                before_latex=f"{format_sympy_latex(a * var)} = {format_sympy_latex(rhs_moved)}",
                after_latex=f"{var.name} = {format_sympy_latex(root)}",
                equation_line_latex=(
                    f"{var.name} = \\frac{{{format_sympy_latex(rhs_moved)}}}"
                    f"{{{format_sympy_latex(a)}}} = {format_sympy_latex(root)}"
                ),
                verification=passed_symbolic(),
            ),
        ]
        sol_node = SolutionSetNode(
            variable=var.name,
            kind="set",
            latex_repr=f"{var.name} = {format_sympy_latex(root)}",
            solutions=(root_ast,),
        )
        return (sol_node, substeps, {"var": var.name, "solution": format_sympy_latex(root)})

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        sol_node, substeps, params = hit
        return RuleApplication(
            after=sol_node,
            explanation_key="rules.algebra.equation.linear",
            explanation_params=params,
            equation_line_latex=sol_node.latex_repr,
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class QuadraticEquationRule(BaseRule):
    """Solve ax^2 + bx + c = 0 over R with explicit discriminant (Delta) substeps."""

    rule_id = "algebra.equation.quadratic"
    domain = "algebra"
    rule_category = "equations"
    phase = "evaluate"
    priority = 71
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[SolutionSetNode, list[SubstepDraft], dict[str, str]] | None:
        if not (isinstance(node, EquationNode) and node.relation == "="):
            return None
        eq_sp = ast_to_sympy(node, ctx.assumptions, ctx.conventions)
        if not isinstance(eq_sp, sp.Equality):
            return None
        if eq_sp.has(sp.Derivative, sp.Limit, sp.Integral):
            return None
        syms = sorted(eq_sp.free_symbols, key=lambda s: s.name)
        if len(syms) != 1:
            return None
        var = syms[0]
        diff = sp.expand(eq_sp.lhs - eq_sp.rhs)
        if not diff.is_polynomial(var):
            return None
        poly = sp.Poly(diff, var)
        if poly.degree() != 2:
            return None
        a, b, c = poly.all_coeffs()
        if a == 0:
            return None
        b_sq = sp.simplify(b**2)
        four_ac = sp.simplify(4 * a * c)
        delta = sp.simplify(b_sq - four_ac)
        four_ac_lx = (
            f"({format_sympy_latex(four_ac)})"
            if four_ac.is_number and four_ac.is_real and four_ac < 0
            else format_sympy_latex(four_ac)
        )
        substeps: list[SubstepDraft] = [
            SubstepDraft(
                rule_id="algebra.equation.standard_form",
                rule_category="equations",
                granularity_min="detailed",
                explanation_key="rules.algebra.equation.standard_form",
                explanation_params={
                    "a": format_sympy_latex(a),
                    "b": format_sympy_latex(b),
                    "c": format_sympy_latex(c),
                },
                before_latex=to_latex(node),
                after_latex=f"{format_sympy_latex(diff)} = 0",
                equation_line_latex=f"{format_sympy_latex(diff)} = 0",
                verification=passed_symbolic(),
            ),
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
                    f"{format_sympy_latex(b_sq)} - {four_ac_lx} = "
                    f"{format_sympy_latex(delta)}"
                ),
                verification=passed_symbolic(),
            ),
        ]

        if delta.is_number and delta.is_real and delta < 0:
            sol_node = SolutionSetNode(
                variable=var.name,
                kind="empty",
                latex_repr=f"{var.name} \\in \\emptyset",
                solutions=(),
            )
            return (sol_node, substeps, {"var": var.name, "delta": format_sympy_latex(delta)})

        if delta == 0:
            x0 = sp.simplify(-b / (2 * a))
            x0_ast = sympy_to_ast(x0)
            if x0_ast is None:
                return None
            substeps.append(
                SubstepDraft(
                    rule_id="algebra.quadratic.double_root",
                    rule_category="equations",
                    granularity_min="detailed",
                    explanation_key="rules.algebra.quadratic.double_root",
                    explanation_params={"var": var.name, "x0": format_sympy_latex(x0)},
                    before_latex=f"{var.name}_{{0}} = -\\frac{{b}}{{2a}}",
                    after_latex=f"{var.name}_{{0}} = {format_sympy_latex(x0)}",
                    equation_line_latex=(
                        f"{var.name}_{{0}} = \\frac{{-{format_sympy_latex(b)}}}"
                        f"{{2 \\cdot ({format_sympy_latex(a)})}} = {format_sympy_latex(x0)}"
                    ),
                    verification=passed_symbolic(),
                )
            )
            sol_node = SolutionSetNode(
                variable=var.name,
                kind="set",
                latex_repr=f"{var.name} = {format_sympy_latex(x0)}",
                solutions=(x0_ast,),
            )
            return (sol_node, substeps, {"var": var.name, "delta": "0"})

        sqrt_d = sp.sqrt(delta)
        substeps.append(
            SubstepDraft(
                rule_id="algebra.quadratic.sqrt_discriminant",
                rule_category="algebra",
                granularity_min="detailed",
                explanation_key="rules.algebra.quadratic.sqrt_discriminant",
                explanation_params={
                    "delta": format_sympy_latex(delta),
                    "sqrt_delta": format_sympy_latex(sqrt_d),
                },
                before_latex="\\sqrt{\\Delta}",
                after_latex=f"\\sqrt{{\\Delta}} = {format_sympy_latex(sqrt_d)}",
                equation_line_latex=(
                    f"\\sqrt{{\\Delta}} = \\sqrt{{{format_sympy_latex(delta)}}} = "
                    f"{format_sympy_latex(sqrt_d)}"
                ),
                verification=passed_symbolic(),
            )
        )
        r_minus = sp.simplify((-b - sqrt_d) / (2 * a))
        r_plus = sp.simplify((-b + sqrt_d) / (2 * a))
        root_entries: list[tuple[Any, str, Any]] = [
            (r_minus, "-", sp.simplify(-b - sqrt_d)),
            (r_plus, "+", sp.simplify(-b + sqrt_d)),
        ]
        # Sort deterministically for real numbers
        with contextlib.suppress(Exception):
            root_entries.sort(key=lambda item: float(item[0].evalf()))
        roots_sorted = [item[0] for item in root_entries]
        r1_ast = sympy_to_ast(roots_sorted[0])
        r2_ast = sympy_to_ast(roots_sorted[1])
        if r1_ast is None or r2_ast is None:
            return None
        b_lx = format_sympy_latex(b)
        b_neg_term = f"-({b_lx})" if b.is_number and b.is_real and b < 0 else f"-{b_lx}"
        a_lx = format_sympy_latex(a)
        a_term = f"({a_lx})" if a.is_number and a.is_real and a < 0 else a_lx
        den_val = sp.simplify(2 * a)
        den_lx = format_sympy_latex(den_val)
        sqrt_lx = format_sympy_latex(sqrt_d)

        def _root_line(idx: int, root_val: Any, sign: str, num_val: Any) -> str:
            r_lx = format_sympy_latex(root_val)
            num_lx = format_sympy_latex(num_val)
            return (
                f"{var.name}_{{{idx}}} = \\frac{{{b_neg_term} {sign} {sqrt_lx}}}"
                f"{{2 \\cdot {a_term}}} = \\frac{{{num_lx}}}{{{den_lx}}} = {r_lx}"
            )

        substeps.append(
            SubstepDraft(
                rule_id="algebra.quadratic.roots",
                rule_category="equations",
                granularity_min="detailed",
                explanation_key="rules.algebra.quadratic.roots",
                explanation_params={
                    "var": var.name,
                    "x1": format_sympy_latex(roots_sorted[0]),
                    "x2": format_sympy_latex(roots_sorted[1]),
                },
                before_latex=f"{var.name}_{{1,2}} = \\frac{{-b \\pm \\sqrt{{\\Delta}}}}{{2a}}",
                after_latex=(
                    f"{var.name}_{{1}} = {format_sympy_latex(roots_sorted[0])},\\; "
                    f"{var.name}_{{2}} = {format_sympy_latex(roots_sorted[1])}"
                ),
                equation_line_latex=(
                    f"{_root_line(1, *root_entries[0])},\\quad {_root_line(2, *root_entries[1])}"
                ),
                verification=passed_symbolic(),
            )
        )
        sol_node = SolutionSetNode(
            variable=var.name,
            kind="set",
            latex_repr=(
                f"{var.name} \\in \\left\\{{{format_sympy_latex(roots_sorted[0])}, "
                f"{format_sympy_latex(roots_sorted[1])}\\right\\}}"
            ),
            solutions=(r1_ast, r2_ast),
        )
        return (sol_node, substeps, {"var": var.name, "delta": format_sympy_latex(delta)})

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        sol_node, substeps, params = hit
        return RuleApplication(
            after=sol_node,
            explanation_key="rules.algebra.equation.quadratic",
            explanation_params=params,
            equation_line_latex=sol_node.latex_repr,
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)


class RationalEquationRule(BaseRule):
    """Solve single-variable rational equation tracking domain exclusions (den != 0)."""

    rule_id = "algebra.equation.rational"
    domain = "algebra"
    rule_category = "equations"
    phase = "evaluate"
    priority = 70
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[SolutionSetNode, list[SubstepDraft], tuple[str, ...], dict[str, str]] | None:
        if not (isinstance(node, EquationNode) and node.relation == "="):
            return None
        eq_sp = ast_to_sympy(node, ctx.assumptions, ctx.conventions)
        if not isinstance(eq_sp, sp.Equality):
            return None
        syms = sorted(eq_sp.free_symbols, key=lambda s: s.name)
        if len(syms) != 1:
            return None
        var = sp.Symbol(syms[0].name, real=True)
        eq_sp = eq_sp.subs(syms[0], var)
        diff = sp.together(eq_sp.lhs - eq_sp.rhs)
        num, den = sp.fraction(diff)
        if not den.free_symbols:
            return None
        excluded = sp.solveset(sp.Eq(den, 0), var, domain=sp.S.Reals)
        domain_conds = tuple(
            f"{var.name} \\neq {format_sympy_latex(val)}"
            for val in (excluded if isinstance(excluded, sp.FiniteSet) else [])
        ) or (f"{format_sympy_latex(den)} \\neq 0",)

        sol_set = sp.solveset(eq_sp, var, domain=sp.S.Reals)
        if isinstance(sol_set, sp.FiniteSet):
            ordered = sorted(list(sol_set), key=lambda v: str(v))
            sol_asts: list[ExprNode] = []
            for item in ordered:
                ast_item = sympy_to_ast(sp.simplify(item))
                if ast_item is None:
                    return None
                sol_asts.append(ast_item)
            if len(sol_asts) == 1:
                lx = f"{var.name} = {format_sympy_latex(ordered[0])}"
            else:
                vals = ", ".join(format_sympy_latex(v) for v in ordered)
                lx = f"{var.name} \\in \\left\\{{{vals}\\right\\}}"
            sol_node = SolutionSetNode(
                variable=var.name,
                kind="set",
                latex_repr=lx,
                solutions=tuple(sol_asts),
            )
        elif sol_set == sp.S.EmptySet:
            sol_node = SolutionSetNode(
                variable=var.name,
                kind="empty",
                latex_repr=f"{var.name} \\in \\emptyset",
                solutions=(),
            )
        else:
            return None

        substeps = [
            SubstepDraft(
                rule_id="algebra.equation.domain_restriction",
                rule_category="domain",
                granularity_min="detailed",
                explanation_key="rules.algebra.equation.domain_restriction",
                explanation_params={"condition": ", ".join(domain_conds)},
                before_latex=format_sympy_latex(den),
                after_latex=", ".join(domain_conds),
                equation_line_latex=",\\quad ".join(domain_conds),
                verification=passed_symbolic(),
                domain_conditions_added=domain_conds,
            ),
            SubstepDraft(
                rule_id="algebra.equation.clear_denominator",
                rule_category="equations",
                granularity_min="detailed",
                explanation_key="rules.algebra.equation.clear_denominator",
                explanation_params={"denominator": format_sympy_latex(den)},
                before_latex=to_latex(node),
                after_latex=f"{format_sympy_latex(sp.expand(num))} = 0",
                equation_line_latex=f"{format_sympy_latex(sp.expand(num))} = 0",
                verification=passed_symbolic(),
            ),
        ]
        return (
            sol_node,
            substeps,
            domain_conds,
            {"var": var.name, "domain": ", ".join(domain_conds)},
        )

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        sol_node, substeps, domain_conds, params = hit
        return RuleApplication(
            after=sol_node,
            explanation_key="rules.algebra.equation.rational",
            explanation_params=params,
            equation_line_latex=sol_node.latex_repr,
            substeps=tuple(substeps),
            domain_conditions_added=domain_conds,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_symbolic_equivalence(before, after, ctx.assumptions, ctx.conventions)
