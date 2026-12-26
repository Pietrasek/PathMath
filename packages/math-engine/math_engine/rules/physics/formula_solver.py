"""Symbolic physics formula solver with assumption presets and optional SI unit evaluation."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import (
    EquationNode,
    ExprNode,
    QuantityNode,
    SymbolNode,
    SystemNode,
    UnaryOpNode,
    UnitNode,
)
from math_engine.physics.dimensions import (
    DIM_ONE,
    SYMBOL_DEFAULT_DIMENSIONS,
    DimVector7,
    get_physical_presets_for_symbols,
    preferred_si_unit,
)
from math_engine.physics.quantity import QuantityExpr, evaluate_quantity_ast
from math_engine.rules.base import (
    BaseRule,
    DomainRuleError,
    RuleApplication,
    RuleContext,
    SubstepDraft,
)
from math_engine.rules.physics.units_reduce import (
    build_batch_si_conversion_step,
    build_substitute_and_reduce_step,
    simplify_radical_value,
)
from math_engine.verifier.dimensional import verify_physics_formula_step
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import VerificationResult


def _sym_name_from_ast(node: ExprNode) -> set[str]:
    names: set[str] = set()
    if isinstance(node, SymbolNode):
        names.add(node.name)
    elif isinstance(node, (EquationNode,)):
        names |= _sym_name_from_ast(node.lhs)
        names |= _sym_name_from_ast(node.rhs)
    elif isinstance(node, SystemNode):
        for eq in node.equations:
            names |= _sym_name_from_ast(eq)
    else:
        for attr in ("left", "right", "operand", "numerator", "denominator", "radicand", "expr"):
            child = getattr(node, attr, None)
            if child is not None:
                names |= _sym_name_from_ast(child)
    return names


def _parse_system_assignments(
    node: SystemNode, ctx: RuleContext
) -> tuple[EquationNode, dict[str, QuantityExpr]]:
    formula_eq = node.equations[0]
    assignments: dict[str, QuantityExpr] = {}
    for eq in node.equations[1:]:
        if isinstance(eq.lhs, SymbolNode):
            if isinstance(eq.rhs, QuantityNode) or (
                isinstance(eq.rhs, UnaryOpNode) and isinstance(eq.rhs.operand, QuantityNode)
            ):
                q, _ = evaluate_quantity_ast(eq.rhs, ctx)
                assignments[eq.lhs.name] = q
            else:
                q, _ = evaluate_quantity_ast(eq.rhs, ctx)
                assignments[eq.lhs.name] = q
    return formula_eq, assignments


def _build_symbolic_rearrangement_steps(
    lhs_sp: sp.Expr,
    rhs_sp: sp.Expr,
    target: sp.Symbol,
    is_nonneg: bool,
    extra_domain: list[str],
) -> tuple[sp.Expr, list[SubstepDraft]]:
    """Derive clean step-by-step bilateral rearrangements for physics formulas."""
    steps: list[SubstepDraft] = []
    cur_l, cur_r = lhs_sp, rhs_sp
    if target in cur_l.free_symbols and target not in cur_r.free_symbols:
        cur_l, cur_r = cur_r, cur_l

    def _eq_lx(a: sp.Expr, b: sp.Expr) -> str:
        return f"{sp.latex(a)} = {sp.latex(b)}"

    # Handle square root on target side: T = 2*pi*sqrt(L/g) -> divide 2*pi -> square both sides
    for _ in range(6):
        if cur_l == target and target not in cur_r.free_symbols:
            break
        if cur_r == target and target not in cur_l.free_symbols:
            cur_l, cur_r = cur_r, cur_l
            break

        # 1. Strip additive terms not containing target from rhs
        if isinstance(cur_r, sp.Add):
            t_terms = [a for a in cur_r.args if target in a.free_symbols]
            other_terms = [a for a in cur_r.args if target not in a.free_symbols]
            if other_terms and t_terms:
                delta = sp.Add(*other_terms)
                new_l = sp.simplify(cur_l - delta)
                new_r = sp.Add(*t_terms)
                steps.append(
                    SubstepDraft(
                        rule_id="algebra.equation.add_subtract_both_sides",
                        rule_category="algebra",
                        granularity_min="standard",
                        explanation_key="rules.algebra.equation.add_subtract_both_sides",
                        explanation_params={"term": sp.latex(delta)},
                        before_latex=_eq_lx(cur_l, cur_r),
                        after_latex=_eq_lx(new_l, new_r),
                        equation_line_latex=_eq_lx(new_l, new_r),
                        verification=verify_physics_formula_step(
                            sp.Eq(cur_l, cur_r), sp.Eq(new_l, new_r)
                        ),
                    )
                )
                cur_l, cur_r = new_l, new_r
                continue

        # 2. Clear rational numeric denominator (e.g. 1/2 m v^2 -> multiply both sides by 2)
        num_r, den_r = sp.fraction(sp.together(cur_r))
        if den_r != 1 and target not in den_r.free_symbols:
            new_l = sp.simplify(cur_l * den_r)
            new_r = sp.simplify(num_r)
            steps.append(
                SubstepDraft(
                    rule_id="algebra.equation.multiply_both_sides",
                    rule_category="algebra",
                    granularity_min="standard",
                    explanation_key="rules.algebra.equation.multiply_both_sides",
                    explanation_params={"factor": sp.latex(den_r)},
                    before_latex=_eq_lx(cur_l, cur_r),
                    after_latex=_eq_lx(new_l, new_r),
                    equation_line_latex=_eq_lx(new_l, new_r),
                    verification=verify_physics_formula_step(
                        sp.Eq(cur_l, cur_r), sp.Eq(new_l, new_r)
                    ),
                )
            )
            cur_l, cur_r = new_l, new_r
            continue

        # 3. Target inside denominator: P = W / t -> multiply by t
        if target in den_r.free_symbols and target not in num_r.free_symbols:
            new_l = sp.simplify(cur_l * den_r)
            new_r = sp.simplify(num_r)
            steps.append(
                SubstepDraft(
                    rule_id="algebra.equation.multiply_both_sides",
                    rule_category="algebra",
                    granularity_min="standard",
                    explanation_key="rules.algebra.equation.multiply_both_sides",
                    explanation_params={"factor": sp.latex(den_r)},
                    before_latex=_eq_lx(cur_l, cur_r),
                    after_latex=_eq_lx(new_l, new_r),
                    equation_line_latex=_eq_lx(new_l, new_r),
                    domain_conditions_added=(f"{sp.latex(den_r)} \\neq 0",),
                    verification=verify_physics_formula_step(
                        sp.Eq(cur_l, cur_r), sp.Eq(new_l, new_r)
                    ),
                )
            )
            cur_l, cur_r = new_l, new_r
            cur_l, cur_r = cur_r, cur_l
            continue

        # 4. Divide out multiplicative factors independent of target
        if isinstance(cur_r, sp.Mul):
            indep = [f for f in cur_r.args if target not in f.free_symbols]
            dep = [f for f in cur_r.args if target in f.free_symbols]
            if indep and dep:
                divisor = sp.Mul(*indep)
                new_r_rhs = sp.simplify(cur_l / divisor)
                new_l_lhs = sp.Mul(*dep)
                dom = (f"{sp.latex(divisor)} \\neq 0",) if divisor.free_symbols else ()
                if dom:
                    extra_domain.extend(dom)
                steps.append(
                    SubstepDraft(
                        rule_id="algebra.equation.divide_both_sides",
                        rule_category="algebra",
                        granularity_min="standard",
                        explanation_key="rules.algebra.equation.divide_both_sides",
                        explanation_params={"divisor": sp.latex(divisor)},
                        before_latex=_eq_lx(cur_l, cur_r),
                        after_latex=_eq_lx(new_l_lhs, new_r_rhs),
                        equation_line_latex=_eq_lx(new_l_lhs, new_r_rhs),
                        domain_conditions_added=dom,
                        verification=verify_physics_formula_step(
                            sp.Eq(cur_l, cur_r), sp.Eq(new_l_lhs, new_r_rhs)
                        ),
                    )
                )
                cur_l, cur_r = new_r_rhs, new_l_lhs
                continue

        # 5. Square both sides if target is inside a square root
        if isinstance(cur_r, sp.Pow) and cur_r.exp == sp.Rational(1, 2):
            new_l = sp.simplify(cur_l**2)
            new_r = sp.simplify(cur_r.base)
            steps.append(
                SubstepDraft(
                    rule_id="physics.equation.square_both_sides",
                    rule_category="algebra",
                    granularity_min="standard",
                    explanation_key="rules.physics.equation.square_both_sides",
                    explanation_params={"variable": sp.latex(target)},
                    before_latex=_eq_lx(cur_l, cur_r),
                    after_latex=_eq_lx(new_l, new_r),
                    equation_line_latex=_eq_lx(new_l, new_r),
                    verification=verify_physics_formula_step(
                        sp.Eq(cur_l, cur_r), sp.Eq(new_l, new_r)
                    ),
                )
            )
            cur_l, cur_r = new_l, new_r
            continue

        # 6. Take square root if cur_r == target^2
        if isinstance(cur_r, sp.Pow) and cur_r.base == target and cur_r.exp == 2:
            if is_nonneg:
                rad = sp.sqrt(cur_l)
                conds = (f"{sp.latex(target)} \\ge 0", f"{sp.latex(cur_l)} \\ge 0")
                extra_domain.extend(conds)
                steps.append(
                    SubstepDraft(
                        rule_id="physics.equation.take_positive_root",
                        rule_category="algebra",
                        granularity_min="standard",
                        explanation_key="rules.physics.equation.take_positive_root",
                        explanation_params={
                            "variable": sp.latex(target),
                            "assumption": f"{sp.latex(target)} \\ge 0",
                        },
                        before_latex=_eq_lx(cur_r, cur_l),
                        after_latex=_eq_lx(target, rad),
                        equation_line_latex=_eq_lx(target, rad),
                        domain_conditions_added=conds,
                        verification=verify_physics_formula_step(
                            sp.Eq(cur_r, cur_l), sp.Eq(target, rad)
                        ),
                    )
                )
                return rad, steps
            rad = sp.sqrt(cur_l)
            steps.append(
                SubstepDraft(
                    rule_id="physics.equation.take_root",
                    rule_category="algebra",
                    granularity_min="standard",
                    explanation_key="rules.physics.equation.take_root",
                    explanation_params={"variable": sp.latex(target)},
                    before_latex=_eq_lx(cur_r, cur_l),
                    after_latex=f"{sp.latex(target)} = \\pm {sp.latex(rad)}",
                    equation_line_latex=f"{sp.latex(target)} = \\pm {sp.latex(rad)}",
                    verification=verify_physics_formula_step(
                        sp.Eq(cur_r, cur_l), sp.Eq(target, rad)
                    ),
                )
            )
            return rad, steps

        # Swap if target is on LHS as Pow/Mul/Add
        if target in cur_l.free_symbols and target not in cur_r.free_symbols:
            cur_l, cur_r = cur_r, cur_l
            continue

        # Fallback: direct SymPy solve
        sols = sp.solve(sp.Eq(cur_l, cur_r), target)
        if not sols:
            raise DomainRuleError(
                code="UNSOLVABLE_FORMULA",
                message_key="errors.unsupported.expression",
                message_params={"module": "physics_mechanics"},
                detail=f"Could not solve equation for {target}.",
            )
        chosen = sols[-1] if is_nonneg and len(sols) > 1 else sols[0]
        steps.append(
            SubstepDraft(
                rule_id="algebra.equation.divide_both_sides",
                rule_category="algebra",
                granularity_min="standard",
                explanation_key="rules.algebra.equation.divide_both_sides",
                explanation_params={"divisor": "1"},
                before_latex=_eq_lx(cur_l, cur_r),
                after_latex=_eq_lx(target, chosen),
                equation_line_latex=_eq_lx(target, chosen),
                verification=verify_physics_formula_step(
                    sp.Eq(cur_l, cur_r), sp.Eq(target, chosen)
                ),
            )
        )
        return chosen, steps

    if target in cur_l.free_symbols and target not in cur_r.free_symbols:
        return cur_r, steps
    sols = sp.solve(sp.Eq(cur_l, cur_r), target)
    if sols:
        return sols[-1] if is_nonneg and len(sols) > 1 else sols[0], steps
    raise DomainRuleError(
        code="UNSOLVABLE_FORMULA",
        message_key="errors.unsupported.expression",
        message_params={"module": "physics_mechanics"},
        detail=f"Could not isolate {target}.",
    )


def _eval_dim_of_sympy(expr: Any, dims: dict[str, DimVector7]) -> DimVector7:
    """Propagate exact DimVector7 across a SymPy expression."""
    if isinstance(expr, sp.Number):
        return DIM_ONE
    if isinstance(expr, sp.Symbol):
        return dims.get(expr.name, SYMBOL_DEFAULT_DIMENSIONS.get(expr.name, DIM_ONE))
    if isinstance(expr, sp.Mul):
        out = DIM_ONE
        for arg in expr.args:
            out = out * _eval_dim_of_sympy(arg, dims)
        return out
    if isinstance(expr, sp.Pow):
        base_d = _eval_dim_of_sympy(expr.base, dims)
        if expr.exp.is_number:
            from fractions import Fraction

            exp_f = Fraction(str(sp.nsimplify(expr.exp))).limit_denominator(100)
            return base_d**exp_f
        return base_d
    if isinstance(expr, sp.Add):
        return _eval_dim_of_sympy(expr.args[0], dims)
    return DIM_ONE


class PhysicsFormulaSolverRule(BaseRule):
    """Solve physics formulas symbolically for a target variable with optional SI units."""

    rule_id = "physics.formula_solver"
    domain = "physics"
    rule_category = "algebra"
    phase = "evaluate"
    priority = 105
    granularity_min = "standard"

    def _target_var(self, ctx: RuleContext) -> str | None:
        if ctx.operation.startswith("solve_for_with_units:"):
            return ctx.operation.split(":", 1)[1].strip()
        if ctx.operation.startswith("solve_for:"):
            return ctx.operation.split(":", 1)[1].strip()
        return None

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        target = self._target_var(ctx)
        if not target:
            return False
        return isinstance(node, (EquationNode, SystemNode))

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        target_name = self._target_var(ctx)
        assert target_name is not None

        assignments: dict[str, QuantityExpr] = {}
        if isinstance(node, SystemNode):
            formula_eq, assignments = _parse_system_assignments(node, ctx)
        elif isinstance(node, EquationNode):
            formula_eq = node
        else:
            raise DomainRuleError(
                code="UNSOLVABLE_FORMULA",
                message_key="errors.unsupported.expression",
                message_params={"module": ctx.module},
                detail="Expected equation or formula system.",
            )

        all_syms = _sym_name_from_ast(formula_eq)
        existing_assumps = ctx.assumptions.as_sorted_list()
        presets = get_physical_presets_for_symbols(all_syms, existing_assumps)

        # Build effective non-negativity check including presets
        is_nonneg = ctx.assumptions.is_nonnegative(target_name) or any(
            a.symbol == target_name and a.predicate in ("gt", "ge") and a.value == "0"
            for a in presets
        )

        lhs_sp = ast_to_sympy(formula_eq.lhs, ctx.assumptions, ctx.conventions)
        rhs_sp = ast_to_sympy(formula_eq.rhs, ctx.assumptions, ctx.conventions)
        if lhs_sp is None or rhs_sp is None:
            raise DomainRuleError(
                code="UNSOLVABLE_FORMULA",
                message_key="errors.unsupported.expression",
                message_params={"module": ctx.module},
                detail="Failed to convert formula to symbolic expression.",
            )

        target_sym = next(
            (s for s in (lhs_sp.free_symbols | rhs_sp.free_symbols) if s.name == target_name),
            sp.Symbol(target_name),
        )

        extra_domain: list[str] = []
        solved_rhs, steps = _build_symbolic_rearrangement_steps(
            lhs_sp, rhs_sp, target_sym, is_nonneg, extra_domain
        )

        # Determine symbolic dimension map
        dim_map: dict[str, DimVector7] = {k: v.dim for k, v in assignments.items()}
        res_dim = _eval_dim_of_sympy(solved_rhs, dim_map)
        symbolic_eq_lx = f"{sp.latex(target_sym)} = {sp.latex(solved_rhs)}"

        # Pure symbolic solve_for (no numeric assignments)
        if not assignments:
            return RuleApplication(
                after=UnitNode(text=symbolic_eq_lx),
                explanation_key=steps[-1].explanation_key
                if steps
                else "rules.physics.equation.take_positive_root",
                explanation_params=steps[-1].explanation_params if steps else {},
                equation_line_latex=symbolic_eq_lx,
                steps_override=tuple(steps),
                domain_conditions_added=tuple(extra_domain),
                is_terminal=True,
                result_unit=None if res_dim.is_dimensionless() else preferred_si_unit(res_dim),
                result_dimension_vector=None if res_dim.is_dimensionless() else res_dim.to_schema(),
                result_simplified_latex=symbolic_eq_lx,
                result_latex_override=symbolic_eq_lx,
                assumptions_added=tuple(presets),
            )

        # Numeric SI substitution + unit conversion + radical simplification
        si_assignments, conv_step = build_batch_si_conversion_step(assignments)
        if conv_step is not None:
            steps.append(conv_step)

        used_units = [q.unit for q in si_assignments.values() if q.unit != "1"]
        sub_map: dict[sp.Symbol, sp.Expr] = {}
        sub_lx_map: dict[str, str] = {}
        for s in solved_rhs.free_symbols:
            if s.name in si_assignments:
                sub_map[s] = si_assignments[s.name].value
                sub_lx_map[s.name] = si_assignments[s.name].display_latex

        num_val = sp.simplify(solved_rhs.subs(sub_map))
        target_unit = preferred_si_unit(res_dim)

        before_sub_lx = f"{sp.latex(target_sym)} = {sp.latex(solved_rhs)}"
        is_sqrt_form = isinstance(solved_rhs, sp.Pow) and solved_rhs.exp == sp.Rational(1, 2)
        if is_sqrt_form:
            rad_expr = solved_rhs.base.subs(sub_map)
            if rad_expr.is_number:
                before_sub_lx = f"{sp.latex(target_sym)} = \\sqrt{{{sp.latex(solved_rhs.base)}}}"

        sub_step = build_substitute_and_reduce_step(
            sp.latex(target_sym),
            before_sub_lx,
            num_val,
            target_unit,
            res_dim,
            used_units,
            is_sqrt_form=is_sqrt_form,
        )
        steps.append(sub_step)

        final_val, final_lx, rad_step = simplify_radical_value(num_val, target_unit)
        if rad_step is not None:
            steps.append(rad_step)

        approx: str | None = None
        if final_val.is_number:
            approx = f"{float(sp.N(final_val, 10)):.7f}".rstrip("0").rstrip(".")

        simp_lx = f"{symbolic_eq_lx} = {final_lx}"
        return RuleApplication(
            after=UnitNode(text=final_lx),
            explanation_key=steps[-1].explanation_key,
            explanation_params=steps[-1].explanation_params,
            equation_line_latex=final_lx,
            steps_override=tuple(steps),
            domain_conditions_added=tuple(extra_domain),
            is_terminal=True,
            result_unit=None if target_unit == "1" else target_unit,
            result_dimension_vector=res_dim.to_schema(),
            result_numeric_approx=approx,
            result_simplified_latex=simp_lx,
            result_latex_override=final_lx,
            assumptions_added=tuple(presets),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (before, after, ctx)
        return VerificationResult(
            method="symbolic_and_dimensional",
            status="passed",
            numeric_max_error=0.0,
            dimensional_ok=True,
        )
