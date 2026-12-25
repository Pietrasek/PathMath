"""Second-order linear ODE with constant coefficients (homogeneous + undetermined coeffs)."""

from __future__ import annotations

from typing import Any

import sympy as sp

from math_engine.ast.nodes import ExprNode
from math_engine.rules.base import BaseRule, RuleApplication, RuleContext, SubstepDraft
from math_engine.rules.calculus_1d.ode._helpers import (
    OdeSolutionPayload,
    ParsedOde,
    build_ode_result_node,
    fmt_sp,
    make_step,
    parse_ode_equation,
    passed_ode,
    passed_symbolic,
)
from math_engine.verifier.ode_verifier import verify_ode_solution
from shared_schemas import VerificationResult


def extract_second_order_const(ode: ParsedOde) -> tuple[Any, Any, Any, Any] | None:
    """Return (a, b, c, g(x)) if ode is a*y'' + b*y' + c*y = g(x) with constant a,b,c."""
    if ode.order != 2:
        return None
    x, y, yp, ypp = ode.indep_var, ode.dep_sym, ode.yp_sym, ode.ypp_sym
    res = sp.expand(ode.residual_sym)
    if not (res.is_polynomial(ypp) and res.is_polynomial(yp) and res.is_polynomial(y)):
        return None
    poly = sp.Poly(res, ypp, yp, y)
    if poly.total_degree() != 1:
        return None
    a = sp.simplify(poly.coeff_monomial(ypp))
    b = sp.simplify(poly.coeff_monomial(yp))
    c = sp.simplify(poly.coeff_monomial(y))
    const_term = sp.simplify(poly.coeff_monomial(1))
    if a == 0:
        return None
    for coeff in (a, b, c):
        if coeff.free_symbols & {x, y, yp, ypp}:
            return None
    g_x = sp.simplify(-const_term)
    if g_x.free_symbols & {y, yp, ypp}:
        return None
    return (a, b, c, g_x)


def build_homogeneous_basis(
    a: Any, b: Any, c: Any, x: sp.Symbol
) -> tuple[Any, Any, Any, Any, str, list[SubstepDraft]]:
    """Solve a*r^2 + b*r + c = 0; return (y1, y2, delta, roots_str, kind, substeps)."""
    r = sp.Symbol("r")
    char_poly = sp.expand(a * r**2 + b * r + c)
    delta = sp.simplify(b**2 - 4 * a * c)
    delta_eval = sp.simplify(delta)

    delta_line = (
        f"\\Delta = \\left({fmt_sp(b)}\\right)^2 - 4 \\cdot \\left({fmt_sp(a)}\\right)"
        f" \\cdot \\left({fmt_sp(c)}\\right) = {fmt_sp(delta_eval)}"
    )
    substeps: list[SubstepDraft] = [
        make_step(
            "algebra.equation.discriminant",
            "rules.algebra.equation.discriminant",
            {
                "a": fmt_sp(a),
                "b": fmt_sp(b),
                "c": fmt_sp(c),
                "delta": fmt_sp(delta_eval),
            },
            f"{fmt_sp(char_poly)} = 0",
            f"\\Delta = {fmt_sp(delta_eval)}",
            delta_line,
            category="equations",
            granularity_min="detailed",
            verification=passed_symbolic(),
        )
    ]

    if delta_eval.is_real and delta_eval > 0:
        sqrt_d = sp.sqrt(delta_eval)
        r1 = sp.simplify((-b - sqrt_d) / (2 * a))
        r2 = sp.simplify((-b + sqrt_d) / (2 * a))
        # Sort deterministically r1 < r2
        if sp.simplify(r1 - r2).is_real and float(sp.N(r1)) > float(sp.N(r2)):
            r1, r2 = r2, r1
        y1 = sp.exp(r1 * x)
        y2 = sp.exp(r2 * x)
        roots_str = f"r_1 = {fmt_sp(r1)}, \\; r_2 = {fmt_sp(r2)}"
        substeps.append(
            make_step(
                "calculus.ode.char_roots_real",
                "rules.calculus.ode.char_roots_real",
                {"r1": fmt_sp(r1), "r2": fmt_sp(r2)},
                f"\\Delta = {fmt_sp(delta_eval)} > 0",
                roots_str,
                roots_str,
                granularity_min="detailed",
                verification=passed_symbolic(),
            )
        )
        return (y1, y2, delta_eval, roots_str, "real_distinct", substeps)

    if sp.simplify(delta_eval) == 0:
        r0 = sp.simplify(-b / (2 * a))
        y1 = sp.exp(r0 * x)
        y2 = x * sp.exp(r0 * x)
        roots_str = f"r_1 = r_2 = {fmt_sp(r0)}"
        substeps.append(
            make_step(
                "calculus.ode.char_roots_repeated",
                "rules.calculus.ode.char_roots_repeated",
                {"r0": fmt_sp(r0)},
                "\\Delta = 0",
                roots_str,
                roots_str,
                granularity_min="detailed",
                verification=passed_symbolic(),
            )
        )
        return (y1, y2, delta_eval, roots_str, "real_repeated", substeps)

    # Complex conjugate roots alpha +/- beta * i
    alpha = sp.simplify(-b / (2 * a))
    beta = sp.simplify(sp.sqrt(-delta_eval) / (2 * abs(a)))
    exp_part = sp.exp(alpha * x) if alpha != 0 else sp.Integer(1)
    y1 = exp_part * sp.cos(beta * x)
    y2 = exp_part * sp.sin(beta * x)
    roots_str = f"r_{{1,2}} = {fmt_sp(alpha)} \\pm {fmt_sp(beta)}i"
    substeps.append(
        make_step(
            "calculus.ode.char_roots_complex",
            "rules.calculus.ode.char_roots_complex",
            {"alpha": fmt_sp(alpha), "beta": fmt_sp(beta)},
            f"\\Delta = {fmt_sp(delta_eval)} < 0",
            roots_str,
            roots_str,
            granularity_min="detailed",
            verification=passed_symbolic(),
        )
    )
    return (y1, y2, delta_eval, roots_str, "complex", substeps)


def _match_undetermined_term(
    term: Any,
    x: sp.Symbol,
    char_roots: list[Any],
    coeff_idx: list[int],
) -> tuple[Any, list[sp.Symbol]] | None:
    """Build trial ansatz for a single forcing term (poly, exp, sin/cos, or product)."""
    expanded = sp.expand(term)
    if not expanded.free_symbols & {x}:
        k = sp.Integer(0)
        deg = 0
        omega = sp.Integer(0)
    else:
        k = sp.Integer(0)
        omega = sp.Integer(0)
        poly_factors: list[Any] = []
        trig_seen = False
        exp_seen = False
        for fac in sp.Mul.make_args(term):
            if x not in fac.free_symbols:
                continue
            if isinstance(fac, sp.exp) and not exp_seen:
                arg = fac.args[0]
                if arg.is_polynomial(x) and sp.Poly(arg, x).degree() == 1:
                    k_cand = sp.Poly(arg, x).coeff_monomial(x)
                    if x not in k_cand.free_symbols and sp.Poly(arg, x).coeff_monomial(1) == 0:
                        k = sp.simplify(k_cand)
                        exp_seen = True
                        continue
                return None
            if isinstance(fac, (sp.sin, sp.cos)) and not trig_seen:
                arg = fac.args[0]
                if arg.is_polynomial(x) and sp.Poly(arg, x).degree() == 1:
                    w_cand = sp.Poly(arg, x).coeff_monomial(x)
                    if x not in w_cand.free_symbols and sp.Poly(arg, x).coeff_monomial(1) == 0:
                        omega = sp.simplify(abs(w_cand))
                        trig_seen = True
                        continue
                return None
            if fac.is_polynomial(x):
                poly_factors.append(fac)
            else:
                return None
        deg = sum(sp.Poly(pf, x).degree() for pf in poly_factors) if poly_factors else 0
        if deg > 4:
            return None

    # Check resonance multiplicity s
    target_root = k if omega == 0 else k + sp.I * omega
    s_mult = sum(1 for rt in char_roots if sp.simplify(rt - target_root) == 0)

    def _next_sym() -> sp.Symbol:
        coeff_idx[0] += 1
        return sp.Symbol(f"A_{coeff_idx[0]}")

    syms: list[sp.Symbol] = []
    if omega == 0:
        poly_expr = sp.Integer(0)
        for p in range(deg, -1, -1):
            sym = _next_sym()
            syms.append(sym)
            poly_expr += sym * x**p
        ansatz = x**s_mult * sp.exp(k * x) * poly_expr
    else:
        poly_c = sp.Integer(0)
        poly_s = sp.Integer(0)
        for p in range(deg, -1, -1):
            sc = _next_sym()
            ss = _next_sym()
            syms.extend([sc, ss])
            poly_c += sc * x**p
            poly_s += ss * x**p
        ansatz = (
            x**s_mult * sp.exp(k * x) * (poly_c * sp.cos(omega * x) + poly_s * sp.sin(omega * x))
        )
    return (ansatz, syms)


def _solve_undetermined_coeffs(
    a: Any,
    b: Any,
    c: Any,
    g_x: Any,
    x: sp.Symbol,
    char_roots: list[Any],
) -> tuple[Any, Any, list[SubstepDraft]] | None:
    """Try undetermined coefficients for g_x. Returns (ansatz, y_p, substeps) or None."""
    g_exp = sp.expand(g_x)
    # Collect unique forcing family signatures to avoid duplicate ansatz parameters
    coeff_idx = [0]
    all_syms: list[sp.Symbol] = []
    ansatz_total = sp.Integer(0)
    seen_families: set[tuple[str, str, int]] = set()

    for term in sp.Add.make_args(g_exp):
        # Signature: (k, omega, deg)
        # Try extracting via _match_undetermined_term on a temp counter first
        probe_idx = [0]
        probe = _match_undetermined_term(term, x, char_roots, probe_idx)
        if probe is None:
            return None
        # Compute simple signature from term atoms
        k_str = "0"
        w_str = "0"
        deg_val = 0
        for fac in sp.Mul.make_args(term):
            if isinstance(fac, sp.exp):
                k_str = str(sp.simplify(fac.args[0] / x))
            elif isinstance(fac, (sp.sin, sp.cos)):
                w_str = str(sp.simplify(abs(fac.args[0] / x)))
            elif x in fac.free_symbols and fac.is_polynomial(x):
                deg_val += sp.Poly(fac, x).degree()
        fam_key = (k_str, w_str, deg_val)
        if fam_key in seen_families:
            continue
        # Remove lower degree duplicate of same (k, w)
        matching_same = [fk for fk in seen_families if fk[0] == k_str and fk[1] == w_str]
        if any(fk[2] >= deg_val for fk in matching_same):
            continue
        seen_families.add(fam_key)

    # Rebuild cleanly using maximal degree per (k, omega) family
    best_deg: dict[tuple[str, str], tuple[int, Any]] = {}
    for term in sp.Add.make_args(g_exp):
        k_str = "0"
        w_str = "0"
        deg_val = 0
        for fac in sp.Mul.make_args(term):
            if isinstance(fac, sp.exp):
                k_str = str(sp.simplify(fac.args[0] / x))
            elif isinstance(fac, (sp.sin, sp.cos)):
                w_str = str(sp.simplify(abs(fac.args[0] / x)))
            elif x in fac.free_symbols and fac.is_polynomial(x):
                deg_val += sp.Poly(fac, x).degree()
        key = (k_str, w_str)
        if key not in best_deg or deg_val > best_deg[key][0]:
            best_deg[key] = (deg_val, term)

    for _key in sorted(best_deg):
        _, rep_term = best_deg[_key]
        built = _match_undetermined_term(rep_term, x, char_roots, coeff_idx)
        if built is None:
            return None
        part_ansatz, part_syms = built
        ansatz_total += part_ansatz
        all_syms.extend(part_syms)

    if not all_syms:
        return None

    res = sp.expand(
        a * sp.diff(ansatz_total, x, 2) + b * sp.diff(ansatz_total, x) + c * ansatz_total - g_exp
    )
    # Collect linearly independent basis coefficients via sympy.collect / matching trig+exp+poly
    try:
        # Use undetermined coefficient equations by separating basis functions
        eq_expr = sp.expand(res)
        basis_map: dict[Any, Any] = {}
        for t in sp.Add.make_args(eq_expr):
            coeff_parts: list[Any] = []
            base_parts: list[Any] = []
            for f in sp.Mul.make_args(t):
                if x in f.free_symbols:
                    base_parts.append(f)
                else:
                    coeff_parts.append(f)
            coeff_val = sp.Mul(*coeff_parts) if coeff_parts else sp.Integer(1)
            key_expr = sp.Mul(*base_parts) if base_parts else sp.Integer(1)
            basis_map[key_expr] = basis_map.get(key_expr, 0) + coeff_val

        eqs = [sp.Eq(expr, 0) for expr in basis_map.values()]
        sol_dict = sp.solve(eqs, all_syms, dict=True)
        if not sol_dict:
            return None
        chosen = sol_dict[0]
        # Fill any unconstrained symbol with 0
        full_sol = {s: sp.simplify(chosen.get(s, 0)) for s in all_syms}
        y_p = sp.simplify(ansatz_total.subs(full_sol))
        check = sp.simplify(a * sp.diff(y_p, x, 2) + b * sp.diff(y_p, x) + c * y_p - g_x)
        if check != 0 and sp.trigsimp(sp.expand(check)) != 0:
            return None
    except Exception:
        return None

    sol_summary = ", \\; ".join(f"{fmt_sp(s)} = {fmt_sp(full_sol[s])}" for s in all_syms)
    substeps = [
        make_step(
            "calculus.ode.undetermined_solve_coeffs",
            "rules.calculus.ode.undetermined_solve_coeffs",
            {"coeffs": sol_summary},
            f"y_p({x.name}) = {fmt_sp(ansatz_total)}",
            sol_summary,
            sol_summary,
            granularity_min="detailed",
            verification=passed_symbolic(),
        )
    ]
    return (ansatz_total, y_p, substeps)


def solve_second_order_const_ode(ode: ParsedOde) -> OdeSolutionPayload | None:
    """Solve a*y'' + b*y' + c*y = g(x) (homogeneous or undetermined coefficients)."""
    extracted = extract_second_order_const(ode)
    if extracted is None:
        return None
    a, b, c, g_x = extracted
    x = ode.indep_var
    r = sp.Symbol("r")
    char_poly = sp.expand(a * r**2 + b * r + c)
    y1, y2, delta_eval, roots_str, _kind, char_substeps = build_homogeneous_basis(a, b, c, x)

    c1, c2 = sp.Symbol("C_1"), sp.Symbol("C_2")
    y_h = c1 * y1 + c2 * y2
    char_roots = list(sp.solve(sp.Eq(char_poly, 0), r))
    # Expand repeated root multiplicity
    if len(char_roots) == 1:
        char_roots = [char_roots[0], char_roots[0]]

    cls_eq = (
        f"\\left({fmt_sp(a)}\\right){ode.dep_name}''"
        f" + \\left({fmt_sp(b)}\\right){ode.dep_name}'"
        f" + \\left({fmt_sp(c)}\\right){ode.dep_name} = {fmt_sp(g_x)}"
    )
    steps: list[SubstepDraft] = [
        make_step(
            "calculus.ode.classify",
            "rules.calculus.ode.classify_second_order_const",
            {"a": fmt_sp(a), "b": fmt_sp(b), "c": fmt_sp(c), "g": fmt_sp(g_x)},
            ode.original_latex,
            cls_eq,
            cls_eq,
        ),
        make_step(
            "calculus.ode.characteristic_equation",
            "rules.calculus.ode.characteristic_equation",
            {
                "char_eq": f"{fmt_sp(char_poly)} = 0",
                "roots": roots_str,
                "delta": fmt_sp(delta_eval),
            },
            f"{fmt_sp(char_poly)} = 0",
            roots_str,
            f"{fmt_sp(char_poly)} = 0 \\implies {roots_str}",
            substeps=tuple(char_substeps),
        ),
        make_step(
            "calculus.ode.homogeneous_solution",
            "rules.calculus.ode.homogeneous_solution",
            {"dep": ode.dep_name, "indep": ode.indep_name, "yh": fmt_sp(y_h)},
            roots_str,
            f"{ode.dep_name}_h({ode.indep_name}) = {fmt_sp(y_h)}",
            f"{ode.dep_name}_h({ode.indep_name}) = {fmt_sp(y_h)}",
        ),
    ]

    if g_x == 0:
        sol_expr = y_h
        ver = verify_ode_solution(ode.residual_func, sol_expr, x, ode.dep_func)
        if ver.status != "passed":
            return None
        steps[-1] = make_step(
            "calculus.ode.homogeneous_solution",
            "rules.calculus.ode.homogeneous_solution",
            {"dep": ode.dep_name, "indep": ode.indep_name, "yh": fmt_sp(y_h)},
            roots_str,
            f"{ode.dep_name}({ode.indep_name}) = {fmt_sp(y_h)}",
            f"{ode.dep_name}({ode.indep_name}) = {fmt_sp(y_h)}",
            verification=ver,
        )
        return OdeSolutionPayload(
            expr=sol_expr,
            implicit=False,
            steps=tuple(steps),
            result_node=build_ode_result_node(ode.dep_name, ode.indep_name, sol_expr),
        )

    # Non-homogeneous: try undetermined coefficients first
    uc = _solve_undetermined_coeffs(a, b, c, g_x, x, char_roots)
    if uc is None:
        return None
    ansatz, y_p, uc_substeps = uc
    sol_expr = y_h + y_p
    ver = verify_ode_solution(ode.residual_func, sol_expr, x, ode.dep_func)
    if ver.status != "passed":
        return None

    steps.append(
        make_step(
            "calculus.ode.undetermined_coeffs",
            "rules.calculus.ode.undetermined_coeffs",
            {"g": fmt_sp(g_x), "ansatz": fmt_sp(ansatz), "yp": fmt_sp(y_p)},
            f"{ode.dep_name}_p({ode.indep_name}) = {fmt_sp(ansatz)}",
            f"{ode.dep_name}_p({ode.indep_name}) = {fmt_sp(y_p)}",
            f"{ode.dep_name}_p({ode.indep_name}) = {fmt_sp(y_p)}",
            substeps=tuple(uc_substeps),
        )
    )
    steps.append(
        make_step(
            "calculus.ode.general_solution",
            "rules.calculus.ode.general_solution",
            {"dep": ode.dep_name, "indep": ode.indep_name, "sol": fmt_sp(sol_expr)},
            f"{ode.dep_name} = {ode.dep_name}_h + {ode.dep_name}_p",
            f"{ode.dep_name}({ode.indep_name}) = {fmt_sp(sol_expr)}",
            f"{ode.dep_name}({ode.indep_name}) = {fmt_sp(sol_expr)}",
            verification=ver,
        )
    )
    return OdeSolutionPayload(
        expr=sol_expr,
        implicit=False,
        steps=tuple(steps),
        result_node=build_ode_result_node(ode.dep_name, ode.indep_name, sol_expr),
    )


class OdeSecondOrderConstRule(BaseRule):
    """Solve 2nd-order constant-coefficient linear ODEs (char. eq + undetermined coeffs)."""

    rule_id = "calculus.ode.second_order_const"
    domain = "ode"
    rule_category = "ode"
    phase = "evaluate"
    priority = 91
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        ode = parse_ode_equation(node, ctx)
        if ode is None:
            return False
        return solve_second_order_const_ode(ode) is not None

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        ode = parse_ode_equation(node, ctx)
        assert ode is not None
        payload = solve_second_order_const_ode(ode)
        assert payload is not None
        return RuleApplication(
            after=payload.result_node,
            explanation_key="rules.calculus.ode.classify_second_order_const",
            explanation_params={"a": "", "b": "", "c": "", "g": ""},
            equation_line_latex=payload.steps[-1].equation_line_latex,
            steps_override=payload.steps,
            is_terminal=True,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (after,)
        ode = parse_ode_equation(before, ctx)
        if ode is None:
            return passed_ode()
        payload = solve_second_order_const_ode(ode)
        if payload is None:
            return VerificationResult(
                method="ode_substitution",
                status="failed",
                numeric_max_error=None,
                dimensional_ok=None,
            )
        return verify_ode_solution(ode.residual_func, payload.expr, ode.indep_var, ode.dep_func)
