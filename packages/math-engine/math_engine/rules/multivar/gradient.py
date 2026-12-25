"""Step-by-step gradient operator rule: nabla f = (df/dx, df/dy, ...)."""

from __future__ import annotations

import sympy as sp

from math_engine.ast.nodes import ExprNode, FuncCallNode, VectorOpNode, VectorTupleNode
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.multivar._helpers import (
    build_partial_term_substeps,
    extract_var_name,
    fmt_sp,
    infer_canonical_vars,
    make_mv_step,
    make_sym_map,
    passed_multivar,
    vector_sp_to_ast,
    vector_sp_to_latex,
)
from math_engine.verifier.multivar_verifier import verify_gradient, verify_partial_derivative
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import VerificationResult


def _unwrap_grad(node: ExprNode) -> tuple[ExprNode, list[str] | None] | None:
    if isinstance(node, VectorOpNode) and node.kind == "grad":
        return (node.operand, None)
    if isinstance(node, FuncCallNode) and node.name in ("grad", "gradient"):
        if len(node.args) == 1:
            return (node.args[0], None)
        if len(node.args) == 2 and isinstance(node.args[1], VectorTupleNode):
            vnames = [extract_var_name(c) for c in node.args[1].components]
            if all(v is not None for v in vnames):
                return (node.args[0], [v for v in vnames if v is not None])
    return None


class GradientRule(BaseRule):
    """Compute gradient vector nabla f step by step in Cartesian coordinates."""

    rule_id = "multivar.gradient"
    domain = "multivar"
    rule_category = "multivar"
    phase = "evaluate"
    priority = 95
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        spec = _unwrap_grad(node)
        if spec is None:
            return False
        return ast_to_sympy(spec[0], ctx.assumptions, ctx.conventions) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        spec = _unwrap_grad(node)
        assert spec is not None
        expr_node, forced_vars = spec
        raw_expr = ast_to_sympy(expr_node, ctx.assumptions, ctx.conventions)
        assert raw_expr is not None

        vars_seq = infer_canonical_vars([raw_expr], min_dim=2, force_vars=forced_vars)
        [expr_sp] = make_sym_map([raw_expr], vars_seq)

        def_parts = ", \\; ".join(f"\\frac{{\\partial f}}{{\\partial {v.name}}}" for v in vars_seq)
        steps: list[SubstepDraft] = [
            make_mv_step(
                "multivar.gradient.definition",
                "multivar",
                "rules.multivar.gradient.definition",
                {"vars": ", ".join(v.name for v in vars_seq)},
                f"\\nabla\\left({fmt_sp(expr_sp)}\\right)",
                f"\\left( {def_parts} \\right)",
                f"\\nabla f = \\left( {def_parts} \\right)",
            )
        ]

        components: list[sp.Expr] = []
        for var in vars_seq:
            held = [v.name for v in vars_seq if v.name != var.name]
            held_str = ", ".join(held) if held else "\\emptyset"
            comp = sp.simplify(sp.diff(expr_sp, var))
            components.append(comp)
            substeps = build_partial_term_substeps(expr_sp, var, vars_seq)
            ver = verify_partial_derivative(expr_sp, [var], comp, all_vars=vars_seq)
            steps.append(
                make_mv_step(
                    "multivar.gradient.component",
                    "multivar",
                    "rules.multivar.gradient.component",
                    {"var": var.name, "held": held_str},
                    f"\\frac{{\\partial}}{{\\partial {var.name}}}\\left({fmt_sp(expr_sp)}\\right)",
                    fmt_sp(comp),
                    f"\\frac{{\\partial f}}{{\\partial {var.name}}} = {fmt_sp(comp)}",
                    verification=ver,
                    substeps=substeps,
                )
            )

        vec_lx = vector_sp_to_latex(components)
        full_ver = verify_gradient(expr_sp, vars_seq, components)
        steps.append(
            make_mv_step(
                "multivar.gradient.assemble",
                "multivar",
                "rules.multivar.gradient.assemble",
                {"result": vec_lx},
                f"\\nabla\\left({fmt_sp(expr_sp)}\\right)",
                vec_lx,
                f"\\nabla f = {vec_lx}",
                verification=full_ver,
            )
        )

        return RuleApplication(
            after=vector_sp_to_ast(components),
            explanation_key="rules.multivar.gradient.assemble",
            explanation_params={"result": vec_lx},
            equation_line_latex=f"\\nabla f = {vec_lx}",
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        spec = _unwrap_grad(before)
        if spec is None or not isinstance(after, VectorTupleNode):
            return passed_multivar()
        raw_expr = ast_to_sympy(spec[0], ctx.assumptions, ctx.conventions)
        comps_raw = [ast_to_sympy(c, ctx.assumptions, ctx.conventions) for c in after.components]
        if raw_expr is None or any(c is None for c in comps_raw):
            return VerificationResult(
                method="multivar_symbolic_numeric",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        vars_seq = infer_canonical_vars([raw_expr], min_dim=2, force_vars=spec[1])
        mapped = make_sym_map([raw_expr, *comps_raw], vars_seq)
        return verify_gradient(mapped[0], vars_seq, mapped[1:])
