"""Step-by-step Type II (vector) line integral rule: int_C F . dr = int_a^b F(r(t)).r'(t) dt."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode, FuncCallNode, SymbolNode, VectorTupleNode
from math_engine.rules.base import (
    BaseRule,
    DomainRuleError,
    RuleApplication,
    RuleContext,
    SubstepDraft,
)
from math_engine.rules.multivar._helpers import fmt_sp, vector_sp_to_latex
from math_engine.rules.multivar.integrals._helpers import (
    ensure_positive_params,
    integrate_layer_steps,
    make_mv_int_step,
    passed_mv_int,
    sp_to_safe_ast,
    unify_symbols_real,
)
from math_engine.verifier.multivar_integral_verifier import verify_line_integral_vector
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import VerificationResult


def _unwrap_line_vector(
    node: ExprNode, ctx: RuleContext
) -> tuple[list[Any], list[Any], str, Any, Any] | None:
    if not isinstance(node, FuncCallNode):
        return None
    if node.name not in ("lineint", "lineintvec", "veclineint", "workint"):
        return None
    if len(node.args) != 5:
        return None
    if not isinstance(node.args[0], VectorTupleNode) or not isinstance(
        node.args[1], VectorTupleNode
    ):
        return None
    if not isinstance(node.args[2], SymbolNode):
        return None
    f_comps = [ast_to_sympy(c, ctx.assumptions, ctx.conventions) for c in node.args[0].components]
    r_comps = [ast_to_sympy(c, ctx.assumptions, ctx.conventions) for c in node.args[1].components]
    t_lo = ast_to_sympy(node.args[3], ctx.assumptions, ctx.conventions)
    t_hi = ast_to_sympy(node.args[4], ctx.assumptions, ctx.conventions)
    if (
        any(c is None for c in f_comps)
        or any(c is None for c in r_comps)
        or t_lo is None
        or t_hi is None
    ):
        return None
    return (f_comps, r_comps, node.args[2].name, t_lo, t_hi)


class LineIntegralVectorRule(BaseRule):
    """Compute vector line integral int_C F . dr step by step via curve parametrization r(t)."""

    rule_id = "multivar.integral.line_vector"
    domain = "multivar"
    rule_category = "multivar_integrals"
    phase = "evaluate"
    priority = 97
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return _unwrap_line_vector(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        spec = _unwrap_line_vector(node, ctx)
        assert spec is not None
        f_raw, r_raw, t_name, t_lo_r, t_hi_r = spec
        if len(f_raw) != len(r_raw) or len(r_raw) not in (2, 3):
            raise DomainRuleError(
                code="INVALID_VECTOR_DIM",
                message_key="errors.multivar.invalid_vector_dim",
                message_params={"dim": len(f_raw)},
                detail=(
                    f"Vector line integral requires matching 2D or 3D vectors, "
                    f"got {len(f_raw)}D and {len(r_raw)}D."
                ),
            )

        dim = len(r_raw)
        coord_vars = [sp.Symbol(n, real=True) for n in ("x", "y", "z")[:dim]]
        t_sym = sp.Symbol(t_name, real=True)
        mapped = unify_symbols_real([*f_raw, *r_raw, t_lo_r, t_hi_r], [*coord_vars, t_sym])
        f_vec = mapped[:dim]
        r_vec = mapped[dim : 2 * dim]
        t_lo, t_hi = mapped[-2], mapped[-1]
        pos_map = ensure_positive_params(
            [*f_vec, *r_vec, t_lo, t_hi], {v.name for v in [*coord_vars, t_sym]}
        )
        f_vec = [c.subs(pos_map) for c in f_vec]
        r_vec = [c.subs(pos_map) for c in r_vec]
        t_lo, t_hi = t_lo.subs(pos_map), t_hi.subs(pos_map)

        dr_vec = [sp.simplify(sp.diff(c, t_sym)) for c in r_vec]
        sub_map = dict(zip(coord_vars, r_vec, strict=True))
        f_sub = [sp.trigsimp(sp.simplify(c.subs(sub_map))) for c in f_vec]
        dot_terms = [
            sp.trigsimp(sp.simplify(f_i * dr_i)) for f_i, dr_i in zip(f_sub, dr_vec, strict=True)
        ]
        integrand_1d = sp.trigsimp(sp.simplify(sum(dot_terms)))

        r_lx = vector_sp_to_latex(r_vec)
        dr_lx = vector_sp_to_latex(dr_vec)
        f_sub_lx = vector_sp_to_latex(f_sub)
        dot_sum_lx = " + ".join(f"\\left({fmt_sp(term)}\\right)" for term in dot_terms)
        int_lx = (
            f"\\int_{{{fmt_sp(t_lo)}}}^{{{fmt_sp(t_hi)}}} "
            f"\\left({fmt_sp(integrand_1d)}\\right) \\, d{t_sym.name}"
        )

        steps: list[SubstepDraft] = [
            make_mv_int_step(
                "multivar.integral.line.parametrization",
                "rules.multivar.integral.line.parametrization",
                {"var": t_sym.name, "lower": fmt_sp(t_lo), "upper": fmt_sp(t_hi)},
                "C",
                r_lx,
                (
                    f"\\mathbf{{r}}({t_sym.name}) = {r_lx}, \\quad "
                    f"{fmt_sp(t_lo)} \\le {t_sym.name} \\le {fmt_sp(t_hi)}"
                ),
            ),
            make_mv_int_step(
                "multivar.integral.line.tangent",
                "rules.multivar.integral.line.tangent",
                {"var": t_sym.name},
                r_lx,
                dr_lx,
                f"\\mathbf{{r}}'({t_sym.name}) = {dr_lx}",
            ),
            make_mv_int_step(
                "multivar.integral.line.substitute_field",
                "rules.multivar.integral.line.substitute_field",
                {},
                vector_sp_to_latex(f_vec),
                f_sub_lx,
                f"\\mathbf{{F}}(\\mathbf{{r}}({t_sym.name})) = {f_sub_lx}",
            ),
            make_mv_int_step(
                "multivar.integral.line.dot_product",
                "rules.multivar.integral.line.dot_product",
                {},
                f"{f_sub_lx} \\cdot {dr_lx}",
                fmt_sp(integrand_1d),
                (
                    f"\\mathbf{{F}}(\\mathbf{{r}}({t_sym.name})) \\cdot "
                    f"\\mathbf{{r}}'({t_sym.name}) = {dot_sum_lx} = {fmt_sp(integrand_1d)}"
                ),
            ),
        ]

        final_val, eval_step = integrate_layer_steps(
            integrand_1d, t_sym, t_lo, t_hi, held_vars=[], layer_label="line"
        )
        steps.append(eval_step)
        ver = verify_line_integral_vector(f_vec, r_vec, coord_vars, t_sym, t_lo, t_hi, final_val)
        steps.append(
            make_mv_int_step(
                "multivar.integral.result",
                "rules.multivar.integral.result",
                {"val": fmt_sp(final_val)},
                int_lx,
                fmt_sp(final_val),
                f"\\int_C \\mathbf{{F}} \\cdot d\\mathbf{{r}} = {fmt_sp(final_val)}",
                verification=ver,
            )
        )

        return RuleApplication(
            after=sp_to_safe_ast(final_val),
            explanation_key="rules.multivar.integral.result",
            explanation_params={"val": fmt_sp(final_val)},
            equation_line_latex=(
                f"\\int_C \\mathbf{{F}} \\cdot d\\mathbf{{r}} = {fmt_sp(final_val)}"
            ),
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        spec = _unwrap_line_vector(before, ctx)
        if spec is None:
            return passed_mv_int()
        cand = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if cand is None:
            return VerificationResult(
                method="multivar_integral_numeric",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        f_raw, r_raw, t_name, t_lo_r, t_hi_r = spec
        dim = len(r_raw)
        if len(f_raw) != dim or dim not in (2, 3):
            return passed_mv_int()
        coord_vars = [sp.Symbol(n, real=True) for n in ("x", "y", "z")[:dim]]
        t_sym = sp.Symbol(t_name, real=True)
        mapped = unify_symbols_real([*f_raw, *r_raw, t_lo_r, t_hi_r, cand], [*coord_vars, t_sym])
        return verify_line_integral_vector(
            mapped[:dim],
            mapped[dim : 2 * dim],
            coord_vars,
            t_sym,
            mapped[-3],
            mapped[-2],
            mapped[-1],
        )
