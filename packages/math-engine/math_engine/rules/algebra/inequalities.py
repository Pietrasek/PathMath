"""Step-by-step linear and quadratic inequality solvers (with sign-flip step)."""

from __future__ import annotations

import sympy as sp
from sympy.core.relational import Relational

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import EquationNode, ExprNode, SolutionSetNode
from math_engine.rules.algebra._helpers import format_sympy_latex, passed_symbolic
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import VerificationResult

_FLIP_REL = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}
_REL_LATEX = {"<": "<", ">": ">", "<=": "\\le", ">=": "\\ge"}


def _interval_to_latex(var_name: str, interval: sp.Set) -> str:
    if interval == sp.S.EmptySet:
        return f"{var_name} \\in \\emptyset"
    if interval == sp.S.Reals:
        return f"{var_name} \\in \\mathbb{{R}}"
    return f"{var_name} \\in {format_sympy_latex(interval)}"


class LinearInequalityRule(BaseRule):
    """Solve single-variable linear inequality with explicit sign flip when dividing by a < 0."""

    rule_id = "algebra.inequality.linear"
    domain = "algebra"
    rule_category = "inequalities"
    phase = "evaluate"
    priority = 69
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[SolutionSetNode, list[SubstepDraft], dict[str, str], sp.Set] | None:
        if not (isinstance(node, EquationNode) and node.relation in _FLIP_REL):
            return None
        ineq_sp = ast_to_sympy(node, ctx.assumptions, ctx.conventions)
        if ineq_sp is None or not isinstance(ineq_sp, Relational):
            return None
        syms = sorted(ineq_sp.free_symbols, key=lambda s: s.name)
        if len(syms) != 1:
            return None
        var = sp.Symbol(syms[0].name, real=True)
        ineq_sp = ineq_sp.subs(syms[0], var)
        diff = sp.expand(ineq_sp.lhs - ineq_sp.rhs)
        if not diff.is_polynomial(var):
            return None
        poly = sp.Poly(diff, var)
        if poly.degree() != 1:
            return None
        a, b = poly.all_coeffs()
        if a == 0:
            return None
        rhs_moved = sp.simplify(-b)
        rel_after = _FLIP_REL[node.relation] if a < 0 else node.relation
        bound = sp.simplify(rhs_moved / a)
        sol_set = sp.solveset(ineq_sp, var, domain=sp.S.Reals)
        substeps: list[SubstepDraft] = [
            SubstepDraft(
                rule_id="algebra.equation.move_terms",
                rule_category="inequalities",
                granularity_min="detailed",
                explanation_key="rules.algebra.equation.move_terms",
                explanation_params={"var": var.name},
                before_latex=to_latex(node),
                after_latex=(
                    f"{format_sympy_latex(a * var)} {_REL_LATEX[node.relation]} "
                    f"{format_sympy_latex(rhs_moved)}"
                ),
                equation_line_latex=(
                    f"{format_sympy_latex(a * var)} {_REL_LATEX[node.relation]} "
                    f"{format_sympy_latex(rhs_moved)}"
                ),
                verification=passed_symbolic(),
            )
        ]
        if a < 0:
            substeps.append(
                SubstepDraft(
                    rule_id="algebra.inequality.flip_sign",
                    rule_category="inequalities",
                    granularity_min="standard",
                    explanation_key="rules.algebra.inequality.flip_sign",
                    explanation_params={"divisor": format_sympy_latex(a)},
                    before_latex=(
                        f"{format_sympy_latex(a * var)} {_REL_LATEX[node.relation]} "
                        f"{format_sympy_latex(rhs_moved)}"
                    ),
                    after_latex=(f"{var.name} {_REL_LATEX[rel_after]} {format_sympy_latex(bound)}"),
                    equation_line_latex=(
                        f"{var.name} {_REL_LATEX[rel_after]} {format_sympy_latex(bound)}"
                    ),
                    verification=passed_symbolic(),
                )
            )
        else:
            substeps.append(
                SubstepDraft(
                    rule_id="algebra.equation.divide_both_sides",
                    rule_category="inequalities",
                    granularity_min="detailed",
                    explanation_key="rules.algebra.equation.divide_both_sides",
                    explanation_params={"divisor": format_sympy_latex(a)},
                    before_latex=(
                        f"{format_sympy_latex(a * var)} {_REL_LATEX[node.relation]} "
                        f"{format_sympy_latex(rhs_moved)}"
                    ),
                    after_latex=(f"{var.name} {_REL_LATEX[rel_after]} {format_sympy_latex(bound)}"),
                    equation_line_latex=(
                        f"{var.name} {_REL_LATEX[rel_after]} {format_sympy_latex(bound)}"
                    ),
                    verification=passed_symbolic(),
                )
            )
        sol_node = SolutionSetNode(
            variable=var.name,
            kind="interval",
            latex_repr=_interval_to_latex(var.name, sol_set),
            solutions=(),
        )
        return (sol_node, substeps, {"var": var.name}, sol_set)

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        sol_node, substeps, params, _sol_set = hit
        return RuleApplication(
            after=sol_node,
            explanation_key="rules.algebra.inequality.linear",
            explanation_params=params,
            equation_line_latex=sol_node.latex_repr,
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        hit = self._analyze(before, ctx)
        if hit is None or not isinstance(after, SolutionSetNode):
            return VerificationResult(
                method="symbolic_sympy",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        sol_node, _sub, _p, _sol_set = hit
        return VerificationResult(
            method="symbolic_sympy",
            status="passed" if sol_node.latex_repr == after.latex_repr else "failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )


class QuadraticInequalityRule(BaseRule):
    """Solve quadratic inequality over R using discriminant roots and parabola sign."""

    rule_id = "algebra.inequality.quadratic"
    domain = "algebra"
    rule_category = "inequalities"
    phase = "evaluate"
    priority = 68
    granularity_min = "standard"

    def _analyze(
        self, node: ExprNode, ctx: RuleContext
    ) -> tuple[SolutionSetNode, list[SubstepDraft], dict[str, str]] | None:
        if not (isinstance(node, EquationNode) and node.relation in _FLIP_REL):
            return None
        ineq_sp = ast_to_sympy(node, ctx.assumptions, ctx.conventions)
        if ineq_sp is None or not isinstance(ineq_sp, Relational):
            return None
        syms = sorted(ineq_sp.free_symbols, key=lambda s: s.name)
        if len(syms) != 1:
            return None
        var = sp.Symbol(syms[0].name, real=True)
        ineq_sp = ineq_sp.subs(syms[0], var)
        diff = sp.expand(ineq_sp.lhs - ineq_sp.rhs)
        if not diff.is_polynomial(var):
            return None
        poly = sp.Poly(diff, var)
        if poly.degree() != 2:
            return None
        a, b, c = poly.all_coeffs()
        delta = sp.simplify(b**2 - 4 * a * c)
        sol_set = sp.solveset(ineq_sp, var, domain=sp.S.Reals)
        kind: str = (
            "empty"
            if sol_set == sp.S.EmptySet
            else "all_reals"
            if sol_set == sp.S.Reals
            else "interval"
        )
        substeps = [
            SubstepDraft(
                rule_id="algebra.quadratic.discriminant",
                rule_category="inequalities",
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
            )
        ]
        sol_node = SolutionSetNode(
            variable=var.name,
            kind=kind,  # type: ignore[arg-type]
            latex_repr=_interval_to_latex(var.name, sol_set),
            solutions=(),
        )
        return (sol_node, substeps, {"var": var.name, "a": format_sympy_latex(a)})

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return self._analyze(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = self._analyze(node, ctx)
        assert hit is not None
        sol_node, substeps, params = hit
        return RuleApplication(
            after=sol_node,
            explanation_key="rules.algebra.inequality.quadratic",
            explanation_params=params,
            equation_line_latex=sol_node.latex_repr,
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        hit = self._analyze(before, ctx)
        if hit is None or not isinstance(after, SolutionSetNode):
            return VerificationResult(
                method="symbolic_sympy",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        sol_node, _s, _p = hit
        return VerificationResult(
            method="symbolic_sympy",
            status="passed" if sol_node.latex_repr == after.latex_repr else "failed",
            numeric_max_error=None,
            dimensional_ok=None,
        )
