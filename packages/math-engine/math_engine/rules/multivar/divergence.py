"""Step-by-step divergence operator rule: div F = dF_x/dx + dF_y/dy (+ dF_z/dz)."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode, FuncCallNode, VectorOpNode, VectorTupleNode
from math_engine.rules.base import (
    BaseRule,
    DomainRuleError,
    RuleApplication,
    RuleContext,
    SubstepDraft,
)
from math_engine.rules.multivar._helpers import (
    build_partial_term_substeps,
    extract_var_name,
    extract_vector_components,
    fmt_sp,
    make_mv_step,
    make_sym_map,
    passed_multivar,
    vector_sp_to_latex,
)
from math_engine.verifier.multivar_verifier import verify_divergence, verify_partial_derivative
from math_engine.verifier.symbolic_sympy import sympy_to_ast
from shared_schemas import VerificationResult


def _unwrap_div(node: ExprNode) -> tuple[ExprNode, list[str] | None] | None:
    if isinstance(node, VectorOpNode) and node.kind == "div":
        return (node.operand, None)
    if isinstance(node, FuncCallNode) and node.name in ("div", "divergence"):
        if len(node.args) == 1:
            return (node.args[0], None)
        if len(node.args) == 2 and isinstance(node.args[1], VectorTupleNode):
            vnames = [extract_var_name(c) for c in node.args[1].components]
            if all(v is not None for v in vnames):
                return (node.args[0], [v for v in vnames if v is not None])
    return None


class DivergenceRule(BaseRule):
    """Compute divergence nabla . F step by step for 2D/3D vector fields."""

    rule_id = "multivar.divergence"
    domain = "multivar"
    rule_category = "multivar"
    phase = "evaluate"
    priority = 95
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        spec = _unwrap_div(node)
        if spec is None:
            return False
        return isinstance(spec[0], VectorTupleNode)

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        spec = _unwrap_div(node)
        assert spec is not None
        vec_node, forced_vars = spec
        extracted = extract_vector_components(vec_node, ctx)
        if extracted is None:
            raise DomainRuleError(
                code="INVALID_VECTOR_DIM",
                message_key="errors.multivar.invalid_vector_dim",
                message_params={"dim": 0},
                detail="Could not parse vector components for divergence.",
            )
        raw_comps, _raw_strs = extracted
        dim = len(raw_comps)
        if dim not in (2, 3):
            raise DomainRuleError(
                code="INVALID_VECTOR_DIM",
                message_key="errors.multivar.invalid_vector_dim",
                message_params={"dim": dim},
                detail=f"Divergence supports 2D or 3D vector fields, got {dim}D.",
            )

        var_names = (
            forced_vars if forced_vars and len(forced_vars) == dim else ["x", "y", "z"][:dim]
        )
        vars_seq = [sp.Symbol(vn, real=True) for vn in var_names]
        comps = make_sym_map(raw_comps, vars_seq)

        sum_def = " + ".join(
            f"\\frac{{\\partial F_{{{v.name}}}}}{{\\partial {v.name}}}" for v in vars_seq
        )
        field_lx = vector_sp_to_latex(comps)
        steps: list[SubstepDraft] = [
            make_mv_step(
                "multivar.divergence.definition",
                "multivar",
                "rules.multivar.divergence.definition",
                {"dim": dim},
                f"\\nabla \\cdot {field_lx}",
                sum_def,
                f"\\nabla \\cdot \\mathbf{{F}} = {sum_def}",
            )
        ]

        partials: list[Any] = []
        for f_i, v_i in zip(comps, vars_seq, strict=True):
            d_i = sp.simplify(sp.diff(f_i, v_i))
            partials.append(d_i)
            held = ", ".join(v.name for v in vars_seq if v.name != v_i.name)
            substeps = build_partial_term_substeps(f_i, v_i, vars_seq)
            ver = verify_partial_derivative(f_i, [v_i], d_i, all_vars=vars_seq)
            steps.append(
                make_mv_step(
                    "multivar.divergence.component",
                    "multivar",
                    "rules.multivar.divergence.component",
                    {"var": v_i.name, "held": held},
                    f"\\frac{{\\partial}}{{\\partial {v_i.name}}}\\left({fmt_sp(f_i)}\\right)",
                    fmt_sp(d_i),
                    f"\\frac{{\\partial F_{{{v_i.name}}}}}{{\\partial {v_i.name}}} = {fmt_sp(d_i)}",
                    verification=ver,
                    substeps=substeps,
                )
            )

        total = sp.simplify(sum(partials))
        expanded_sum = " + ".join(f"\\left({fmt_sp(p)}\\right)" for p in partials)
        full_ver = verify_divergence(comps, vars_seq, total)
        steps.append(
            make_mv_step(
                "multivar.divergence.sum",
                "multivar",
                "rules.multivar.divergence.sum",
                {"result": fmt_sp(total)},
                expanded_sum,
                fmt_sp(total),
                f"\\nabla \\cdot \\mathbf{{F}} = {expanded_sum} = {fmt_sp(total)}",
                verification=full_ver,
            )
        )
        if total == 0:
            steps.append(
                make_mv_step(
                    "multivar.divergence.solenoidal",
                    "multivar",
                    "rules.multivar.divergence.solenoidal",
                    {},
                    "0",
                    "0",
                    "\\nabla \\cdot \\mathbf{F} = 0",
                    granularity_min="detailed",
                    verification=full_ver,
                )
            )

        res_ast = sympy_to_ast(total)
        assert res_ast is not None
        return RuleApplication(
            after=res_ast,
            explanation_key="rules.multivar.divergence.sum",
            explanation_params={"result": fmt_sp(total)},
            equation_line_latex=f"\\nabla \\cdot \\mathbf{{F}} = {fmt_sp(total)}",
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        spec = _unwrap_div(before)
        if spec is None:
            return passed_multivar()
        extracted = extract_vector_components(spec[0], ctx)
        if extracted is None:
            return passed_multivar()
        from math_engine.verifier.symbolic_sympy import ast_to_sympy

        raw_comps, _ = extracted
        cand = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if cand is None or len(raw_comps) not in (2, 3):
            return VerificationResult(
                method="multivar_symbolic_numeric",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        dim = len(raw_comps)
        var_names = spec[1] if spec[1] and len(spec[1]) == dim else ["x", "y", "z"][:dim]
        vars_seq = [sp.Symbol(vn, real=True) for vn in var_names]
        mapped = make_sym_map([*raw_comps, cand], vars_seq)
        return verify_divergence(mapped[:-1], vars_seq, mapped[-1])
