"""Step-by-step 3D curl operator rule with formal symbolic 3x3 determinant expansion."""

from __future__ import annotations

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
    vector_sp_to_ast,
    vector_sp_to_latex,
)
from math_engine.verifier.multivar_verifier import verify_curl
from shared_schemas import VerificationResult


def _unwrap_curl(node: ExprNode) -> tuple[ExprNode, list[str] | None] | None:
    if isinstance(node, VectorOpNode) and node.kind == "curl":
        return (node.operand, None)
    if isinstance(node, FuncCallNode) and node.name in ("curl", "rot"):
        if len(node.args) == 1:
            return (node.args[0], None)
        if len(node.args) == 2 and isinstance(node.args[1], VectorTupleNode):
            vnames = [extract_var_name(c) for c in node.args[1].components]
            if all(v is not None for v in vnames):
                return (node.args[0], [v for v in vnames if v is not None])
    return None


class CurlRule(BaseRule):
    """Compute 3D curl nabla x F via formal 3x3 determinant expanded along i-hat, j-hat, k-hat."""

    rule_id = "multivar.curl"
    domain = "multivar"
    rule_category = "multivar"
    phase = "evaluate"
    priority = 95
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        spec = _unwrap_curl(node)
        if spec is None:
            return False
        return isinstance(spec[0], VectorTupleNode)

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        spec = _unwrap_curl(node)
        assert spec is not None
        vec_node, forced_vars = spec
        extracted = extract_vector_components(vec_node, ctx)
        if extracted is None:
            raise DomainRuleError(
                code="INVALID_VECTOR_DIM",
                message_key="errors.multivar.invalid_vector_dim",
                message_params={"dim": 0},
                detail="Could not parse vector components for curl.",
            )
        raw_comps, _raw_strs = extracted
        dim = len(raw_comps)
        if dim != 3:
            raise DomainRuleError(
                code="CURL_REQUIRES_3D",
                message_key="errors.multivar.curl_requires_3d",
                message_params={"dim": dim},
                detail=f"Curl is defined for 3D vector fields, got {dim}D.",
            )

        var_names = forced_vars if forced_vars and len(forced_vars) == 3 else ["x", "y", "z"]
        x, y, z = (sp.Symbol(vn, real=True) for vn in var_names)
        vars_seq = [x, y, z]
        fx, fy, fz = make_sym_map(raw_comps, vars_seq)

        det_latex = (
            "\\begin{vmatrix} "
            "\\hat{i} & \\hat{j} & \\hat{k} \\\\ "
            f"\\frac{{\\partial}}{{\\partial {x.name}}} & "
            f"\\frac{{\\partial}}{{\\partial {y.name}}} & "
            f"\\frac{{\\partial}}{{\\partial {z.name}}} \\\\ "
            f"{fmt_sp(fx)} & {fmt_sp(fy)} & {fmt_sp(fz)} "
            "\\end{vmatrix}"
        )
        field_lx = vector_sp_to_latex([fx, fy, fz])
        minor_expand = (
            f"\\hat{{i}}\\left(\\frac{{\\partial F_{{{z.name}}}}}{{\\partial {y.name}}} "
            f"- \\frac{{\\partial F_{{{y.name}}}}}{{\\partial {z.name}}}\\right) "
            f"- \\hat{{j}}\\left(\\frac{{\\partial F_{{{z.name}}}}}{{\\partial {x.name}}} "
            f"- \\frac{{\\partial F_{{{x.name}}}}}{{\\partial {z.name}}}\\right) "
            f"+ \\hat{{k}}\\left(\\frac{{\\partial F_{{{y.name}}}}}{{\\partial {x.name}}} "
            f"- \\frac{{\\partial F_{{{x.name}}}}}{{\\partial {y.name}}}\\right)"
        )

        steps: list[SubstepDraft] = [
            make_mv_step(
                "multivar.curl.determinant_setup",
                "multivar",
                "rules.multivar.curl.determinant_setup",
                {},
                f"\\nabla \\times {field_lx}",
                det_latex,
                f"\\nabla \\times \\mathbf{{F}} = {det_latex}",
            ),
            make_mv_step(
                "multivar.curl.minor_expansion",
                "multivar",
                "rules.multivar.curl.minor_expansion",
                {},
                det_latex,
                minor_expand,
                f"\\nabla \\times \\mathbf{{F}} = {minor_expand}",
            ),
        ]

        specs = [
            ("i", "\\hat{i}", fz, y, fy, z, "x"),
            ("j", "\\hat{j}", fx, z, fz, x, "y"),
            ("k", "\\hat{k}", fy, x, fx, y, "z"),
        ]
        curl_comps: list[sp.Expr] = []
        for basis_key, basis_lx, p1, v1, p2, v2, comp_label in specs:
            d1 = sp.simplify(sp.diff(p1, v1))
            d2 = sp.simplify(sp.diff(p2, v2))
            c_val = sp.simplify(d1 - d2)
            curl_comps.append(c_val)
            substeps = (
                *build_partial_term_substeps(p1, v1, vars_seq),
                *build_partial_term_substeps(p2, v2, vars_seq),
            )
            eq_c = (
                f"(\\nabla \\times \\mathbf{{F}})_{{{comp_label}}} = "
                f"\\frac{{\\partial}}{{\\partial {v1.name}}}\\left({fmt_sp(p1)}\\right) - "
                f"\\frac{{\\partial}}{{\\partial {v2.name}}}\\left({fmt_sp(p2)}\\right) = "
                f"\\left({fmt_sp(d1)}\\right) - \\left({fmt_sp(d2)}\\right) = {fmt_sp(c_val)}"
            )
            steps.append(
                make_mv_step(
                    "multivar.curl.component",
                    "multivar",
                    "rules.multivar.curl.component",
                    {"basis": basis_lx, "component": comp_label},
                    f"(\\nabla \\times \\mathbf{{F}})_{{{basis_key}}}",
                    fmt_sp(c_val),
                    eq_c,
                    substeps=substeps,
                )
            )

        res_lx = vector_sp_to_latex(curl_comps)
        full_ver = verify_curl([fx, fy, fz], vars_seq, curl_comps)
        steps.append(
            make_mv_step(
                "multivar.curl.assemble",
                "multivar",
                "rules.multivar.curl.assemble",
                {"result": res_lx},
                f"\\nabla \\times {field_lx}",
                res_lx,
                f"\\nabla \\times \\mathbf{{F}} = {res_lx}",
                verification=full_ver,
            )
        )
        if all(c == 0 for c in curl_comps):
            steps.append(
                make_mv_step(
                    "multivar.curl.irrotational",
                    "multivar",
                    "rules.multivar.curl.irrotational",
                    {},
                    res_lx,
                    res_lx,
                    "\\nabla \\times \\mathbf{F} = \\mathbf{0}",
                    granularity_min="detailed",
                    verification=full_ver,
                )
            )

        return RuleApplication(
            after=vector_sp_to_ast(curl_comps),
            explanation_key="rules.multivar.curl.assemble",
            explanation_params={"result": res_lx},
            equation_line_latex=f"\\nabla \\times \\mathbf{{F}} = {res_lx}",
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        spec = _unwrap_curl(before)
        if spec is None or not isinstance(after, VectorTupleNode):
            return passed_multivar()
        extracted = extract_vector_components(spec[0], ctx)
        if extracted is None:
            return passed_multivar()
        from math_engine.verifier.symbolic_sympy import ast_to_sympy

        raw_comps, _ = extracted
        curl_raw = [ast_to_sympy(c, ctx.assumptions, ctx.conventions) for c in after.components]
        if len(raw_comps) != 3 or len(curl_raw) != 3 or any(c is None for c in curl_raw):
            return VerificationResult(
                method="multivar_symbolic_numeric",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        var_names = spec[1] if spec[1] and len(spec[1]) == 3 else ["x", "y", "z"]
        vars_seq = [sp.Symbol(vn, real=True) for vn in var_names]
        mapped = make_sym_map([*raw_comps, *curl_raw], vars_seq)
        return verify_curl(mapped[:3], vars_seq, mapped[3:])
