"""Step-by-step Beta function rules (Gamma relation, symmetry, integral & trig definitions)."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import (
    ConstantNode,
    ExprNode,
    FracNode,
    FuncCallNode,
    IntegralNode,
    NumberNode,
)
from math_engine.rules.base import (
    BaseRule,
    DomainRuleError,
    RuleApplication,
    RuleContext,
    SubstepDraft,
)
from math_engine.rules.special._helpers import (
    fmt_sp,
    make_special_step,
    passed_special,
    reduce_gamma_steps,
    sp_to_ast_safe,
)
from math_engine.verifier.special_verifier import (
    verify_special_equality,
    verify_special_integral,
)
from math_engine.verifier.symbolic_sympy import ast_to_sympy
from shared_schemas import VerificationResult


def _eval_beta_steps(x_sp: Any, y_sp: Any) -> tuple[Any, list[SubstepDraft]]:
    x_s = sp.simplify(x_sp)
    y_s = sp.simplify(y_sp)
    if (x_s.is_integer and x_s <= 0) or (y_s.is_integer and y_s <= 0):
        raise DomainRuleError(
            code="BETA_POLE",
            message_key="errors.special.beta_pole",
            message_params={"x": fmt_sp(x_s), "y": fmt_sp(y_s)},
            detail=f"Beta function has a pole for non-positive integer arguments ({x_s}, {y_s}).",
        )
    steps: list[SubstepDraft] = []
    if x_s.is_real is True and y_s.is_real is True and bool(x_s > y_s):
        orig_lx = f"B\\left({fmt_sp(x_s)}, {fmt_sp(y_s)}\\right)"
        swapped_lx = f"B\\left({fmt_sp(y_s)}, {fmt_sp(x_s)}\\right)"
        steps.append(
            make_special_step(
                "special.beta.symmetry",
                "rules.special.beta.symmetry",
                {"x": fmt_sp(x_s), "y": fmt_sp(y_s)},
                orig_lx,
                swapped_lx,
                f"{orig_lx} = {swapped_lx}",
                granularity_min="standard",
            )
        )
        x_s, y_s = y_s, x_s

    xy_s = sp.simplify(x_s + y_s)
    before_lx = f"B\\left({fmt_sp(x_s)}, {fmt_sp(y_s)}\\right)"
    gamma_lx = (
        f"\\frac{{\\Gamma\\left({fmt_sp(x_s)}\\right)\\Gamma\\left({fmt_sp(y_s)}\\right)}}"
        f"{{\\Gamma\\left({fmt_sp(xy_s)}\\right)}}"
    )
    steps.append(
        make_special_step(
            "special.beta.gamma_relation",
            "rules.special.beta.gamma_relation",
            {"x": fmt_sp(x_s), "y": fmt_sp(y_s)},
            before_lx,
            gamma_lx,
            f"{before_lx} = {gamma_lx}",
            domain_conditions_added=(
                f"\\operatorname{{Re}}({fmt_sp(x_s)}) > 0",
                f"\\operatorname{{Re}}({fmt_sp(y_s)}) > 0",
            ),
        )
    )

    gx_val, gx_steps = reduce_gamma_steps(x_s)
    gy_val, gy_steps = reduce_gamma_steps(y_s)
    gxy_val, gxy_steps = reduce_gamma_steps(xy_s)
    num_val = sp.simplify(gx_val * gy_val)
    final_val = sp.simplify(num_val / gxy_val)
    ver = verify_special_equality(sp.gamma(x_s) * sp.gamma(y_s) / sp.gamma(xy_s), final_val)

    steps.append(
        make_special_step(
            "special.beta.eval_numerator",
            "rules.special.beta.eval_numerator",
            {"num": fmt_sp(num_val)},
            f"\\Gamma\\left({fmt_sp(x_s)}\\right)\\Gamma\\left({fmt_sp(y_s)}\\right)",
            fmt_sp(num_val),
            f"\\Gamma\\left({fmt_sp(x_s)}\\right)\\Gamma\\left({fmt_sp(y_s)}\\right) = "
            f"\\left({fmt_sp(gx_val)}\\right)\\left({fmt_sp(gy_val)}\\right) = "
            f"{fmt_sp(num_val)}",
            substeps=(*gx_steps, *gy_steps),
        )
    )
    steps.append(
        make_special_step(
            "special.beta.eval_denominator",
            "rules.special.beta.eval_denominator",
            {"den": fmt_sp(gxy_val)},
            f"\\Gamma\\left({fmt_sp(xy_s)}\\right)",
            fmt_sp(gxy_val),
            f"\\Gamma\\left({fmt_sp(xy_s)}\\right) = {fmt_sp(gxy_val)}",
            substeps=tuple(gxy_steps),
        )
    )
    steps.append(
        make_special_step(
            "special.beta.simplify",
            "rules.special.beta.simplify",
            {"val": fmt_sp(final_val)},
            f"\\frac{{{fmt_sp(num_val)}}}{{{fmt_sp(gxy_val)}}}",
            fmt_sp(final_val),
            f"{before_lx} = \\frac{{{fmt_sp(num_val)}}}{{{fmt_sp(gxy_val)}}} = {fmt_sp(final_val)}",
            verification=ver,
        )
    )
    return (final_val, steps)


class BetaRule(BaseRule):
    """Evaluate Beta function B(x, y) via Gamma(x)Gamma(y)/Gamma(x+y)."""

    rule_id = "special.beta"
    domain = "special_functions"
    rule_category = "special_function"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            isinstance(node, FuncCallNode)
            and node.name in ("Beta", "B")
            and len(node.args) == 2
            and ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions) is not None
            and ast_to_sympy(node.args[1], ctx.assumptions, ctx.conventions) is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        assert isinstance(node, FuncCallNode)
        x_sp = ast_to_sympy(node.args[0], ctx.assumptions, ctx.conventions)
        y_sp = ast_to_sympy(node.args[1], ctx.assumptions, ctx.conventions)
        assert x_sp is not None and y_sp is not None
        val, steps = _eval_beta_steps(x_sp, y_sp)
        return RuleApplication(
            after=sp_to_ast_safe(val),
            explanation_key="rules.special.beta.simplify",
            explanation_params={"val": fmt_sp(val)},
            equation_line_latex=steps[-1].equation_line_latex,
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        if not isinstance(before, FuncCallNode) or len(before.args) != 2:
            return passed_special()
        x_sp = ast_to_sympy(before.args[0], ctx.assumptions, ctx.conventions)
        y_sp = ast_to_sympy(before.args[1], ctx.assumptions, ctx.conventions)
        cand = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if x_sp is None or y_sp is None or cand is None:
            return passed_special()
        # Use Gamma relation directly (avoids SymPy 1.14 catalan pretty-print bug on sp.beta)
        return verify_special_equality(
            sp.gamma(x_sp) * sp.gamma(y_sp) / sp.gamma(x_sp + y_sp), cand
        )


def _match_beta_integral(
    node: ExprNode, ctx: RuleContext
) -> tuple[str, sp.Symbol, Any, Any] | None:
    """Return ('standard'|'trig', var, p, q) for Beta integral definitions."""
    if not isinstance(node, IntegralNode) or ctx.module != "special_functions":
        return None
    if node.lower is None or node.upper is None:
        return None
    ig_raw = ast_to_sympy(node.integrand, ctx.assumptions, ctx.conventions)
    if ig_raw is None:
        return None
    v = sp.Symbol(node.variable, positive=True)
    ig = ig_raw.subs({s: v for s in ig_raw.free_symbols if s.name == node.variable})
    lo = ast_to_sympy(node.lower, ctx.assumptions, ctx.conventions)
    hi = ast_to_sympy(node.upper, ctx.assumptions, ctx.conventions)
    if lo != 0:
        return None

    # Standard: int_0^1 x^p (1-x)^q dx
    if isinstance(node.upper, NumberNode) and node.upper.value == "1":
        factors = sp.Mul.make_args(ig)
        p_exp: Any = sp.Integer(0)
        q_exp: Any = sp.Integer(0)
        ok = True
        for f in factors:
            if f == v:
                p_exp = p_exp + 1
            elif sp.simplify(f - (1 - v)) == 0:
                q_exp = q_exp + 1
            elif isinstance(f, sp.Pow) and f.base == v and v not in f.exp.free_symbols:
                p_exp = p_exp + f.exp
            elif (
                isinstance(f, sp.Pow)
                and sp.simplify(f.base - (1 - v)) == 0
                and v not in f.exp.free_symbols
            ):
                q_exp = q_exp + f.exp
            else:
                ok = False
                break
        if ok:
            return ("standard", v, sp.simplify(p_exp + 1), sp.simplify(q_exp + 1))

    # Trig form: int_0^{pi/2} sin^m(x) cos^n(x) dx
    if hi is not None and sp.simplify(hi - sp.pi / 2) == 0:
        factors = sp.Mul.make_args(ig)
        m_exp: Any = sp.Integer(0)
        n_exp: Any = sp.Integer(0)
        ok = True
        for f in factors:
            if f == sp.sin(v):
                m_exp = m_exp + 1
            elif f == sp.cos(v):
                n_exp = n_exp + 1
            elif isinstance(f, sp.Pow) and f.base == sp.sin(v) and v not in f.exp.free_symbols:
                m_exp = m_exp + f.exp
            elif isinstance(f, sp.Pow) and f.base == sp.cos(v) and v not in f.exp.free_symbols:
                n_exp = n_exp + f.exp
            else:
                ok = False
                break
        if ok and (m_exp != 0 or n_exp != 0):
            return ("trig", v, sp.simplify((m_exp + 1) / 2), sp.simplify((n_exp + 1) / 2))
    _ = (ConstantNode, FracNode)
    return None


class BetaIntegralRule(BaseRule):
    """Evaluate Beta integrals (standard [0,1] and trigonometric [0,pi/2] forms)."""

    rule_id = "special.beta.integral"
    domain = "special_functions"
    rule_category = "special_function"
    phase = "evaluate"
    priority = 98
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return _match_beta_integral(node, ctx) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        assert isinstance(node, IntegralNode)
        spec = _match_beta_integral(node, ctx)
        assert spec is not None
        kind, v, x_p, y_q = spec
        b_val, b_steps = _eval_beta_steps(x_p, y_q)
        final_val = sp.simplify(b_val / 2) if kind == "trig" else b_val
        ig_sp = ast_to_sympy(node.integrand, ctx.assumptions, ctx.conventions)
        assert ig_sp is not None
        hi_sp = sp.pi / 2 if kind == "trig" else sp.Integer(1)
        ver = verify_special_integral(ig_sp, v, sp.Integer(0), hi_sp, final_val)

        if kind == "trig":
            head = make_special_step(
                "special.beta.trig_form",
                "rules.special.beta.trig_form",
                {"x": fmt_sp(x_p), "y": fmt_sp(y_q)},
                to_latex(node),
                f"\\frac{{1}}{{2}} B\\left({fmt_sp(x_p)}, {fmt_sp(y_q)}\\right)",
                f"{to_latex(node)} = \\frac{{1}}{{2}} B\\left({fmt_sp(x_p)}, {fmt_sp(y_q)}\\right)",
            )
        else:
            head = make_special_step(
                "special.beta.definition_integral",
                "rules.special.beta.definition_integral",
                {"x": fmt_sp(x_p), "y": fmt_sp(y_q)},
                to_latex(node),
                f"B\\left({fmt_sp(x_p)}, {fmt_sp(y_q)}\\right)",
                f"{to_latex(node)} = B\\left({fmt_sp(x_p)}, {fmt_sp(y_q)}\\right)",
            )

        steps: list[SubstepDraft] = [head, *b_steps]
        if kind == "trig":
            steps.append(
                make_special_step(
                    "special.beta.simplify",
                    "rules.special.beta.simplify",
                    {"val": fmt_sp(final_val)},
                    f"\\frac{{1}}{{2}} \\cdot {fmt_sp(b_val)}",
                    fmt_sp(final_val),
                    f"{to_latex(node)} = {fmt_sp(final_val)}",
                    verification=ver,
                )
            )
        else:
            steps[-1] = make_special_step(
                steps[-1].rule_id,
                steps[-1].explanation_key,
                steps[-1].explanation_params,
                steps[-1].before_latex,
                steps[-1].after_latex,
                steps[-1].equation_line_latex,
                verification=ver,
            )
        return RuleApplication(
            after=sp_to_ast_safe(final_val),
            explanation_key="rules.special.beta.simplify",
            explanation_params={"val": fmt_sp(final_val)},
            equation_line_latex=f"{to_latex(node)} = {fmt_sp(final_val)}",
            steps_override=tuple(steps),
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        spec = _match_beta_integral(before, ctx)
        if spec is None:
            return passed_special()
        assert isinstance(before, IntegralNode)
        ig_sp = ast_to_sympy(before.integrand, ctx.assumptions, ctx.conventions)
        cand = ast_to_sympy(after, ctx.assumptions, ctx.conventions)
        if ig_sp is None or cand is None:
            return VerificationResult(
                method="special_mpmath_50",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        hi_sp = sp.pi / 2 if spec[0] == "trig" else sp.Integer(1)
        return verify_special_integral(ig_sp, spec[1], sp.Integer(0), hi_sp, cand)
