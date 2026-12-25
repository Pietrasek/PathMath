"""u-Substitution integration rule with explicit differential and limit transformation substeps."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.latex_printer import to_latex
from math_engine.ast.nodes import ExprNode, IntegralNode
from math_engine.rules.algebra._helpers import format_sympy_latex, passed_symbolic
from math_engine.rules.base import (
    BaseRule,
    RuleApplication,
    RuleContext,
    SubstepDraft,
    replace_first_matching,
)
from math_engine.rules.calculus_1d.integrals.table import is_elementary_expr
from math_engine.verifier.integral_verifier import verify_integral_step
from math_engine.verifier.symbolic_sympy import ast_to_sympy, sympy_to_ast
from shared_schemas import VerificationResult


def _candidate_substitutions(f_sp: Any, var: Any) -> list[Any]:
    """Generate deterministic candidate expressions g(x) for u = g(x)."""
    cands: list[Any] = []
    seen: set[str] = set()

    def _add(expr: Any) -> None:
        if expr is None or expr == var or var not in expr.free_symbols:
            return
        if expr.is_number:
            return
        key = str(sp.srepr(expr))
        if key not in seen:
            seen.add(key)
            cands.append(expr)

    # Trigonometric tangent/cotangent classic substitutions
    if f_sp.has(sp.tan):
        for t_call in sorted(f_sp.atoms(sp.tan), key=str):
            _add(sp.cos(t_call.args[0]))
    if f_sp.has(sp.cot):
        for c_call in sorted(f_sp.atoms(sp.cot), key=str):
            _add(sp.sin(c_call.args[0]))

    # Denominators
    _num, den = sp.fraction(f_sp)
    if den != 1:
        _add(den)
        if isinstance(den, sp.Pow):
            _add(den.base)

    # Arguments of elementary functions (exp, log, sin, cos, etc.)
    for fn in sorted(f_sp.atoms(sp.Function), key=str):
        if len(fn.args) == 1:
            _add(fn.args[0])
            _add(fn)

    # Power bases (e.g. (x^2 + 1)^3 -> x^2 + 1, sqrt(2x+1) -> 2x+1)
    for pw in sorted(f_sp.atoms(sp.Pow), key=str):
        _add(pw.base)
        if pw.exp != -1:
            _add(pw.exp)

    return cands


def _is_direct_table_integrand(h_u: Any, u_sym: Any) -> bool:
    """Return True only when h(u) is a direct table integrand up to a constant factor."""
    _, core = h_u.as_independent(u_sym, as_Add=False)
    if u_sym not in core.free_symbols:
        return True
    if core == u_sym:
        return True
    if isinstance(core, sp.Pow):
        if core.base == u_sym and u_sym not in core.exp.free_symbols:
            return True
        if u_sym not in core.base.free_symbols and core.exp == u_sym:
            return True
        if core in (
            sp.sec(u_sym) ** 2,
            sp.csc(u_sym) ** 2,
            sp.cos(u_sym) ** (-2),
            sp.sin(u_sym) ** (-2),
        ):
            return True
        # 1 / (a + u^2) or (a - u^2)^(-1/2)
        if core.exp == -1 and isinstance(core.base, sp.Add):
            rem = sp.simplify(core.base - u_sym**2)
            if u_sym not in rem.free_symbols:
                return True
        if core.exp == sp.Rational(-1, 2) and isinstance(core.base, sp.Add):
            rem = sp.simplify(core.base + u_sym**2)
            if u_sym not in rem.free_symbols:
                return True
    return bool(
        isinstance(core, (sp.exp, sp.sin, sp.cos, sp.sinh, sp.cosh)) and core.args[0] == u_sym
    )


def _format_x_expr(g_sp: Any, var: Any, u_sym: Any, u_name: str) -> str:
    """Compute a clean inverse expression string for x = g^{-1}(u) without '?'."""
    try:
        sols = sp.solve(sp.Eq(g_sp, u_sym), var)
        if len(sols) == 1:
            return format_sympy_latex(sols[0])
        if len(sols) == 2 and sp.simplify(sols[0] + sols[1]) == 0:
            s1_lx = format_sympy_latex(sols[1])
            s0_lx = format_sympy_latex(sols[0])
            return s1_lx if not s1_lx.lstrip().startswith("-") else s0_lx
    except Exception:
        pass
    return f"g^{{-1}}({u_name})"


def _express_in_u(quotient_sp: Any, g_sp: Any, var: Any, u_sym: Any) -> Any | None:
    """Return h(u) if quotient_sp == h(g(x)) with no residual occurrences of var."""
    if quotient_sp == 0:
        return None
    # Direct substitution
    h = sp.simplify(quotient_sp.subs(g_sp, u_sym))
    if var not in h.free_symbols:
        return h
    # Allow inverting g(x) = u only when g is linear in var (a*x + b).
    try:
        if g_sp.is_polynomial(var) and sp.Poly(g_sp, var).degree() == 1:
            sols = sp.solve(sp.Eq(g_sp, u_sym), var)
            if len(sols) == 1:
                h_inv = sp.simplify(quotient_sp.subs(var, sols[0]))
                if var not in h_inv.free_symbols:
                    return h_inv
    except Exception:
        pass
    return None


def _find_u_sub(
    node: IntegralNode, ctx: RuleContext
) -> tuple[ExprNode, list[SubstepDraft], dict[str, str]] | None:
    var_name = node.variable
    u_name = "w" if var_name == "u" else "u"
    f_sp = ast_to_sympy(node.integrand, ctx.assumptions, ctx.conventions)
    if f_sp is None:
        return None
    var = sp.Symbol(var_name, **ctx.assumptions.to_sympy_assumptions(var_name))
    f_sp = f_sp.subs({s: var for s in f_sp.free_symbols if s.name == var_name})

    # Avoid firing on simple table integrals like sin(x), exp(x), 1/x, x^n
    if f_sp in (var, sp.sin(var), sp.cos(var), sp.exp(var), 1 / var):
        return None
    if isinstance(f_sp, sp.Pow) and f_sp.base == var and var not in f_sp.exp.free_symbols:
        return None
    if isinstance(f_sp, sp.Pow) and f_sp.base == sp.E and f_sp.exp == var:
        return None

    u_sym = sp.Symbol(u_name)
    candidates = _candidate_substitutions(f_sp, var)

    for g_sp in candidates:
        gp_sp = sp.diff(g_sp, var)
        if gp_sp == 0:
            continue
        quot = sp.simplify(f_sp / gp_sp)
        h_u = _express_in_u(quot, g_sp, var, u_sym)
        if h_u is None:
            continue
        # Ensure h(u) is simpler than original integrand (avoid trivial u = f(x) or identity)
        if h_u == f_sp.subs(var, u_sym) and sp.simplify(g_sp - var) == 0:
            continue
        if h_u.has(sp.Integral):
            continue
        # Restrict u-substitution to results that reduce directly to a table integrand.
        if not _is_direct_table_integrand(h_u, u_sym):
            continue
        # Check for elementary antiderivative in u
        big_h_u = sp.integrate(h_u, u_sym)
        if not is_elementary_expr(big_h_u):
            continue

        # Handle definite integral by transforming limits (and returning IntegralNode in u)
        if node.lower is not None and node.upper is not None:
            lo_sp = ast_to_sympy(node.lower, ctx.assumptions, ctx.conventions)
            hi_sp = ast_to_sympy(node.upper, ctx.assumptions, ctx.conventions)
            if lo_sp is None or hi_sp is None:
                continue
            new_lo_sp = sp.simplify(g_sp.subs(var, lo_sp))
            new_hi_sp = sp.simplify(g_sp.subs(var, hi_sp))
            if new_lo_sp.has(sp.zoo, sp.nan) or new_hi_sp.has(sp.zoo, sp.nan):
                continue
            h_u_ast = sympy_to_ast(h_u)
            new_lo_ast = sympy_to_ast(new_lo_sp)
            new_hi_ast = sympy_to_ast(new_hi_sp)
            if h_u_ast is None or new_lo_ast is None or new_hi_ast is None:
                continue

            new_int = IntegralNode(
                integrand=h_u_ast, variable=u_name, lower=new_lo_ast, upper=new_hi_ast
            )
            dx_expr = sp.simplify(1 / gp_sp)
            x_expr_lx = _format_x_expr(g_sp, var, u_sym, u_name)
            cond_items = [
                f"{a.symbol} {a.predicate} {a.value}" for a in ctx.assumptions.as_sorted_list()
            ]
            cond_text = ", ".join(cond_items) if cond_items else "domain"
            old_lo_lx = to_latex(node.lower)
            old_hi_lx = to_latex(node.upper)
            substeps = [
                SubstepDraft(
                    rule_id="calculus.integral.u_sub_diff",
                    rule_category="integration",
                    granularity_min="detailed",
                    explanation_key="rules.calculus.integral.u_sub_diff",
                    explanation_params={
                        "u_var": u_name,
                        "sub_expr": format_sympy_latex(g_sp),
                        "du_expr": f"{format_sympy_latex(gp_sp)}\\,d{var_name}",
                        "var": var_name,
                    },
                    before_latex=f"{u_name} = {format_sympy_latex(g_sp)}",
                    after_latex=f"d{u_name} = {format_sympy_latex(gp_sp)}\\,d{var_name}",
                    equation_line_latex=(
                        f"d{u_name} = {format_sympy_latex(gp_sp)}\\,d{var_name} "
                        f"\\implies d{var_name} = {format_sympy_latex(dx_expr)}\\,d{u_name}"
                    ),
                    verification=passed_symbolic(),
                ),
                SubstepDraft(
                    rule_id="calculus.integral.transform_limits",
                    rule_category="integration",
                    granularity_min="detailed",
                    explanation_key="rules.calculus.integral.transform_limits",
                    explanation_params={
                        "old_low": old_lo_lx,
                        "old_high": old_hi_lx,
                        "new_low": format_sympy_latex(new_lo_sp),
                        "new_high": format_sympy_latex(new_hi_sp),
                        "condition": cond_text,
                    },
                    before_latex=f"{var_name} \\in [{old_lo_lx}, {old_hi_lx}]",
                    after_latex=(
                        f"{u_name} \\in [{format_sympy_latex(new_lo_sp)}, "
                        f"{format_sympy_latex(new_hi_sp)}]"
                    ),
                    equation_line_latex=(
                        f"{var_name}={old_lo_lx} \\Rightarrow "
                        f"{u_name}={format_sympy_latex(new_lo_sp)},\\quad "
                        f"{var_name}={old_hi_lx} \\Rightarrow "
                        f"{u_name}={format_sympy_latex(new_hi_sp)}"
                    ),
                    verification=passed_symbolic(),
                ),
                SubstepDraft(
                    rule_id="calculus.integral.u_sub_rewrite",
                    rule_category="integration",
                    granularity_min="detailed",
                    explanation_key="rules.calculus.integral.u_sub_rewrite",
                    explanation_params={"u_var": u_name},
                    before_latex=to_latex(node),
                    after_latex=to_latex(new_int),
                    equation_line_latex=f"{to_latex(node)} = {to_latex(new_int)}",
                    verification=passed_symbolic(),
                ),
            ]
            params = {
                "u_var": u_name,
                "sub_expr": format_sympy_latex(g_sp),
                "x_expr": x_expr_lx,
                "dx_expr": f"{format_sympy_latex(dx_expr)}\\,d{u_name}",
            }
            return (new_int, substeps, params)

        # Indefinite integral: 4 explicit detailed substeps ending in H(g(x))
        big_h_back = big_h_u.subs(u_sym, g_sp)
        back_ast = sympy_to_ast(big_h_back)
        if back_ast is None:
            continue
        dx_expr = sp.simplify(1 / gp_sp)
        x_expr_lx = _format_x_expr(g_sp, var, u_sym, u_name)
        h_u_lx = format_sympy_latex(h_u)
        big_h_u_lx = format_sympy_latex(big_h_u)
        g_lx = format_sympy_latex(g_sp)
        gp_lx = format_sympy_latex(gp_sp)
        substeps = [
            SubstepDraft(
                rule_id="calculus.integral.u_sub_diff",
                rule_category="integration",
                granularity_min="detailed",
                explanation_key="rules.calculus.integral.u_sub_diff",
                explanation_params={
                    "u_var": u_name,
                    "sub_expr": g_lx,
                    "du_expr": f"{gp_lx}\\,d{var_name}",
                    "var": var_name,
                },
                before_latex=f"{u_name} = {g_lx}",
                after_latex=f"d{u_name} = {gp_lx}\\,d{var_name}",
                equation_line_latex=(f"{u_name} = {g_lx},\\quad d{u_name} = {gp_lx}\\,d{var_name}"),
                verification=passed_symbolic(),
            ),
            SubstepDraft(
                rule_id="calculus.integral.u_sub_rewrite",
                rule_category="integration",
                granularity_min="detailed",
                explanation_key="rules.calculus.integral.u_sub_rewrite",
                explanation_params={"u_var": u_name},
                before_latex=to_latex(node),
                after_latex=f"\\int {h_u_lx}\\,d{u_name}",
                equation_line_latex=f"{to_latex(node)} = \\int {h_u_lx}\\,d{u_name}",
                verification=passed_symbolic(),
            ),
            SubstepDraft(
                rule_id="calculus.integral.u_sub_integrate",
                rule_category="integration",
                granularity_min="detailed",
                explanation_key="rules.calculus.integral.u_sub_integrate",
                explanation_params={"u_var": u_name, "result": big_h_u_lx},
                before_latex=f"\\int {h_u_lx}\\,d{u_name}",
                after_latex=big_h_u_lx,
                equation_line_latex=f"\\int {h_u_lx}\\,d{u_name} = {big_h_u_lx}",
                verification=passed_symbolic(),
            ),
            SubstepDraft(
                rule_id="calculus.integral.u_sub_backsub",
                rule_category="integration",
                granularity_min="detailed",
                explanation_key="rules.calculus.integral.u_sub_backsub",
                explanation_params={"u_var": u_name, "sub_expr": g_lx},
                before_latex=big_h_u_lx,
                after_latex=to_latex(back_ast),
                equation_line_latex=f"{big_h_u_lx} = {to_latex(back_ast)}",
                verification=passed_symbolic(),
            ),
        ]
        params = {
            "u_var": u_name,
            "sub_expr": g_lx,
            "x_expr": x_expr_lx,
            "dx_expr": f"{format_sympy_latex(dx_expr)}\\,d{u_name}",
        }
        return (back_ast, substeps, params)

    return None


class USubstitutionRule(BaseRule):
    """Apply u-substitution with explicit differential, limit transform, and back-substitution."""

    rule_id = "calculus.integral.u_substitution"
    domain = "calculus_1d"
    rule_category = "integration"
    phase = "transform"
    priority = 120
    granularity_min = "standard"

    def _rewriter(self, ctx: RuleContext):  # type: ignore[no-untyped-def]
        def _inner(
            node: ExprNode,
        ) -> tuple[ExprNode, tuple[list[SubstepDraft], dict[str, str]]] | None:
            if not isinstance(node, IntegralNode):
                return None
            found = _find_u_sub(node, ctx)
            if found is None:
                return None
            new_node, substeps, params = found
            return (new_node, (substeps, params))

        return _inner

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        return (
            replace_first_matching(node, self._rewriter(ctx), descend_into_limit=True) is not None
        )

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        hit = replace_first_matching(node, self._rewriter(ctx), descend_into_limit=True)
        assert hit is not None
        new_node, (substeps, params) = hit
        return RuleApplication(
            after=new_node,
            explanation_key="rules.calculus.integral.u_substitution",
            explanation_params=params,
            equation_line_latex=f"{to_latex(node)} = {to_latex(new_node)}",
            substeps=tuple(substeps),
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        return verify_integral_step(before, after, ctx)
