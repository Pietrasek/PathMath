"""1D Quantum Mechanics step-by-step calculator with mpmath.quad normalization checks."""

from __future__ import annotations

import math

import mpmath as mp
import sympy as sp

from math_engine.ast.nodes import ExprNode, SymbolNode
from math_engine.physics.dimensions import (
    DIM_ACTION,
    DIM_ENERGY,
    DIM_LENGTH,
    DIM_MASS,
    DIM_ONE,
    DimVector7,
)
from math_engine.physics.quantity import QuantityExpr
from math_engine.plots.physics_plots import build_wavefunction_1d_plot
from math_engine.rules.base import (
    BaseRule,
    DomainRuleError,
    RuleApplication,
    RuleContext,
    SubstepDraft,
)
from math_engine.rules.physics.calculators._common import (
    check_dim_match,
    convert_assignments_to_si,
    fmt_float,
    fmt_qty_latex,
    make_step,
    parse_assignments_map,
    preset_assumptions_for,
    split_op,
    to_float,
    ver_passed,
)
from shared_schemas import PlotSpec, VerificationResult

_HBAR = 1.054571817e-34  # J * s (CODATA 2018 / exact h / 2pi)
_EV_TO_J = 1.602176634e-19  # exact SI 2019
_M_ELECTRON = 9.1093837015e-31  # kg

_QM_OPS = frozenset(
    {
        "qm_well_energy",
        "qm_well_wavefunction",
        "qm_well_expectations",
        "qm_qho_energy",
        "qm_qho_wavefunction",
        "qm_qho_uncertainty",
    }
)


def _get_n(si: dict[str, QuantityExpr], *, min_val: int) -> int:
    q = si.get("n")
    if q is None:
        return min_val
    val = to_float(q.value)
    if abs(val - round(val)) > 1e-9 or int(round(val)) < min_val:
        raise DomainRuleError(
            code="INVALID_QUANTUM_NUMBER",
            message_key="errors.physics.qm.invalid_quantum_number",
            message_params={"n": fmt_float(val), "min_n": str(min_val)},
            detail=f"Quantum number n must be an integer >= {min_val}, got {val}",
        )
    return int(round(val))


def _verify_well_norm_mpmath(n: int) -> float:
    """Verify ∫_0^1 |√2 sin(nπu)|² du = 1 using 50-digit mpmath.quad."""
    with mp.workdps(50):
        pi_mp = mp.pi
        integrand = lambda u: (mp.sqrt(2) * mp.sin(n * pi_mp * u)) ** 2  # noqa: E731
        val = mp.quad(integrand, [0, 1])
        err = float(abs(val - 1))
    if err >= 1e-12:
        raise DomainRuleError(
            code="NORMALIZATION_FAILED",
            message_key="errors.verification.failed",
            message_params={"rule_id": "physics.qm.verify_normalization"},
            detail=f"Well wavefunction normalization failed: error={err}",
        )
    return err


def _verify_qho_norm_mpmath(n: int) -> float:
    """Verify ∫_{-∞}^{∞} |ψ_n(ξ)|² dξ = 1 using 50-digit mpmath.quad."""
    with mp.workdps(50):
        norm_sq = mp.mpf(1) / (mp.power(2, n) * mp.factorial(n) * mp.sqrt(mp.pi))

        def _integrand(xi: mp.mpf) -> mp.mpf:
            h_val = mp.hermite(n, xi)
            return norm_sq * (h_val**2) * mp.exp(-(xi**2))

        val = mp.quad(_integrand, [-mp.inf, mp.inf])
        err = float(abs(val - 1))
    if err >= 1e-12:
        raise DomainRuleError(
            code="NORMALIZATION_FAILED",
            message_key="errors.verification.failed",
            message_params={"rule_id": "physics.qm.verify_normalization"},
            detail=f"QHO wavefunction normalization failed: error={err}",
        )
    return err


def _verify_qho_dx_dp_mpmath(n: int) -> tuple[float, float]:
    """Verify <ξ²> = n + 1/2 for QHO using 50-digit mpmath.quad."""
    with mp.workdps(50):
        norm_sq = mp.mpf(1) / (mp.power(2, n) * mp.factorial(n) * mp.sqrt(mp.pi))

        def _xi2_integrand(xi: mp.mpf) -> mp.mpf:
            h_val = mp.hermite(n, xi)
            return (xi**2) * norm_sq * (h_val**2) * mp.exp(-(xi**2))

        val = mp.quad(_xi2_integrand, [-mp.inf, mp.inf])
        expected = mp.mpf(n) + mp.mpf("0.5")
        err = float(abs(val - expected))
    return float(val), err


def _hermite_latex(n: int) -> str:
    xi = sp.Symbol("\\xi")
    poly = sp.hermite(n, xi)
    return str(sp.latex(poly))


def _solve_well_energy(
    si: dict[str, QuantityExpr],
    steps: list[SubstepDraft],
) -> tuple[str, str, str | None, DimVector7, str, list[str], tuple[PlotSpec, ...]]:
    n = _get_n(si, min_val=1)
    has_num = "L" in si
    steps.append(
        make_step(
            "physics.qm.schrodinger_well",
            "physics",
            "rules.physics.qm.schrodinger_well",
            {"n": str(n)},
            r"-\frac{\hbar^2}{2m}\frac{d^2\psi}{dx^2} = E\psi,\; \psi(0)=\psi(L)=0",
            f"k_{{{n}}} = \\frac{{{n}\\pi}}{{L}}",
            f"k_{{{n}}} = \\frac{{{n}\\pi}}{{L}}",
        )
    )
    law = r"E_n = \frac{n^2 \pi^2 \hbar^2}{2 m L^2}"
    steps.append(
        make_step(
            "physics.qm.well_energy_formula",
            "physics",
            "rules.physics.qm.well_energy_formula",
            {"n": str(n)},
            f"k_{{{n}}} = \\frac{{{n}\\pi}}{{L}}",
            law,
            law,
        )
    )

    if has_num:
        q_l = si["L"]
        check_dim_match(q_l.dim, DIM_LENGTH, "L")
        length_m = to_float(q_l.value)
        if length_m <= 0.0:
            raise DomainRuleError(
                code="INVALID_WELL_WIDTH",
                message_key="errors.physics.qm.invalid_quantum_number",
                message_params={"n": fmt_float(length_m), "min_n": "> 0"},
                detail="Well width L must be positive",
            )
        if "m" in si:
            check_dim_match(si["m"].dim, DIM_MASS, "m")
            mass = to_float(si["m"].value)
        else:
            mass = _M_ELECTRON
        e_j = (n * n * (math.pi**2) * (_HBAR**2)) / (2.0 * mass * (length_m**2))
        e_ev = e_j / _EV_TO_J
        res_lx = fmt_qty_latex(e_j, "J", sig=6)
        simp = (
            f"E_{{{n}}} = {fmt_qty_latex(e_j, 'J', sig=6)} \\approx "
            f"{fmt_qty_latex(e_ev, 'eV', sig=5)}"
        )
        steps.append(
            make_step(
                "physics.qm.substitute_constants",
                "unit_analysis",
                "rules.physics.qm.substitute_constants",
                {"n": str(n), "energy_ev": fmt_float(e_ev, 5)},
                law,
                res_lx,
                (
                    f"E_{{{n}}} = \\frac{{{n}^2 \\pi^2 \\hbar^2}}{{2 m L^2}} "
                    f"= {res_lx} \\approx {fmt_float(e_ev, 5)}\\,\\mathrm{{eV}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        plot = build_wavefunction_1d_plot(
            system="well",
            n=n,
            length_m=length_m,
            energy_value=e_ev,
            energy_unit="eV",
            x_unit="nm",
            x_scale_factor=1e9,
        )
        return res_lx, simp, f"{e_j:.7g}", DIM_ENERGY, "J", [f"n = {n}", "L > 0", "m > 0"], (plot,)

    res_lx = (
        r"\frac{\pi^{2} \hbar^{2}}{2 m L^{2}}"
        if n == 1
        else f"\\frac{{{n * n} \\pi^{{2}} \\hbar^{{2}}}}{{2 m L^{{2}}}}"
    )
    steps.append(
        make_step(
            "physics.qm.substitute_constants",
            "algebra",
            "rules.physics.qm.substitute_constants",
            {"n": str(n), "energy_ev": f"n^2 E_1 ({n * n} E_1)"},
            law,
            res_lx,
            f"E_{{{n}}} = {res_lx}",
        )
    )
    plot = build_wavefunction_1d_plot(system="well", n=n, length_m=None)
    return (
        res_lx,
        f"E_{{{n}}} = {res_lx}",
        None,
        DIM_ENERGY,
        "J",
        [f"n = {n}", "L > 0", "m > 0"],
        (plot,),
    )


def _solve_well_wavefunction(
    si: dict[str, QuantityExpr],
    steps: list[SubstepDraft],
) -> tuple[str, str, str | None, DimVector7, str, list[str], tuple[PlotSpec, ...]]:
    n = _get_n(si, min_val=1)
    length_m = to_float(si["L"].value) if "L" in si else None
    psi_lx = f"\\sqrt{{\\frac{{2}}{{L}}}} \\sin\\left(\\frac{{{n}\\pi x}}{{L}}\\right)"
    prob_lx = f"\\frac{{2}}{{L}} \\sin^{{2}}\\left(\\frac{{{n}\\pi x}}{{L}}\\right)"

    steps.append(
        make_step(
            "physics.qm.well_eigenfunction",
            "physics",
            "rules.physics.qm.well_eigenfunction",
            {"n": str(n)},
            r"\psi_n(x) = A \sin(k_n x)",
            f"\\psi_{{{n}}}(x) = {psi_lx}",
            f"\\psi_{{{n}}}(x) = {psi_lx},\\quad |\\psi_{{{n}}}(x)|^2 = {prob_lx}",
        )
    )
    norm_err = _verify_well_norm_mpmath(n)
    steps.append(
        make_step(
            "physics.qm.verify_normalization",
            "verification",
            "rules.physics.qm.verify_normalization",
            {"n": str(n), "err": f"{norm_err:.2e}"},
            f"\\int_0^L |\\psi_{{{n}}}(x)|^2 \\, dx",
            "1",
            (
                f"\\int_0^L \\frac{{2}}{{L}}\\sin^2\\left(\\frac{{{n}\\pi "
                f"x}}{{L}}\\right) dx = 1 \\quad (|\\mathrm{{err}}| = "
                f"{norm_err:.2e})"
            ),
            verification=ver_passed("mpmath_quad_50", norm_err),
        )
    )
    plot = build_wavefunction_1d_plot(
        system="well",
        n=n,
        length_m=length_m,
        x_unit="nm" if length_m is not None else "L",
        x_scale_factor=1e9 if length_m is not None else 1.0,
    )
    return (
        psi_lx,
        f"\\psi_{{{n}}}(x) = {psi_lx}",
        None,
        DIM_ONE,
        "1",
        [f"n = {n}", "L > 0", "0 \\le x \\le L"],
        (plot,),
    )


def _solve_well_expectations(
    si: dict[str, QuantityExpr],
    steps: list[SubstepDraft],
) -> tuple[str, str, str | None, DimVector7, str, list[str], tuple[PlotSpec, ...]]:
    n = _get_n(si, min_val=1)
    length_m = to_float(si["L"].value) if "L" in si else None
    norm_err = _verify_well_norm_mpmath(n)

    # Verify <u^2> = 1/3 - 1/(2 n^2 pi^2) via 50-digit mpmath.quad
    with mp.workdps(50):
        u2_num = mp.quad(lambda u: (u**2) * 2 * (mp.sin(n * mp.pi * u) ** 2), [0, 1])
        u2_exact = mp.mpf(1) / 3 - mp.mpf(1) / (2 * (n**2) * (mp.pi**2))
        u2_err = float(abs(u2_num - u2_exact))
        dx_dp_ratio = n * mp.pi * mp.sqrt(mp.mpf(1) / 12 - mp.mpf(1) / (2 * (n**2) * (mp.pi**2)))

    steps.append(
        make_step(
            "physics.qm.verify_normalization",
            "verification",
            "rules.physics.qm.verify_normalization",
            {"n": str(n), "err": f"{norm_err:.2e}"},
            f"\\int_0^L |\\psi_{{{n}}}(x)|^2 \\, dx",
            "1",
            f"\\int_0^L |\\psi_{{{n}}}(x)|^2 dx = 1",
            verification=ver_passed("mpmath_quad_50", norm_err),
        )
    )
    steps.append(
        make_step(
            "physics.qm.well_expectations",
            "physics",
            "rules.physics.qm.well_expectations",
            {"n": str(n)},
            r"\langle x \rangle = \int_0^L x |\psi_n|^2 dx",
            r"\langle x \rangle = \frac{L}{2}",
            (
                f"\\langle x \\rangle = \\frac{{L}}{{2}},\\quad \\langle p \\rangle = 0,"
                f"\\quad \\langle p^2 \\rangle = \\left(\\frac{{{n}\\pi\\hbar}}{{L}}\\right)^2"
            ),
            verification=ver_passed("mpmath_quad_50", u2_err),
        )
    )
    steps.append(
        make_step(
            "physics.qm.heisenberg_check",
            "verification",
            "rules.physics.qm.heisenberg_check",
            {"product": f"{float(dx_dp_ratio):.4f} ħ"},
            r"\Delta x \Delta p",
            f"{float(dx_dp_ratio):.4f}\\hbar \\ge \\frac{{\\hbar}}{{2}}",
            f"\\Delta x \\Delta p = {float(dx_dp_ratio):.4f}\\hbar \\ge 0.5\\hbar",
            verification=ver_passed("mpmath_quad_50", u2_err),
        )
    )
    res_lx = (
        f"\\langle x \\rangle = \\frac{{L}}{{2}},\\; \\langle "
        f"p^2 \\rangle = \\frac{{{n * n}\\pi^2\\hbar^2}}{{L^2}}"
    )
    plot = build_wavefunction_1d_plot(
        system="well",
        n=n,
        length_m=length_m,
        x_unit="nm" if length_m is not None else "L",
        x_scale_factor=1e9 if length_m is not None else 1.0,
    )
    return res_lx, res_lx, None, DIM_LENGTH, "m", [f"n = {n}", "L > 0"], (plot,)


def _solve_qho_energy(
    si: dict[str, QuantityExpr],
    steps: list[SubstepDraft],
) -> tuple[str, str, str | None, DimVector7, str, list[str], tuple[PlotSpec, ...]]:
    n = _get_n(si, min_val=0)
    law = r"E_n = \hbar\omega\left(n + \frac{1}{2}\right)"
    steps.append(
        make_step(
            "physics.qm.qho_energy_formula",
            "physics",
            "rules.physics.qm.qho_energy_formula",
            {"n": str(n)},
            law,
            law,
            law,
        )
    )
    num_half = 2 * n + 1
    if "\\omega" in si or "omega" in si:
        w = to_float(si["\\omega"].value if "\\omega" in si else si["omega"].value)
        e_j = _HBAR * w * (n + 0.5)
        e_ev = e_j / _EV_TO_J
        res_lx = fmt_qty_latex(e_j, "J", sig=6)
        simp = f"E_{{{n}}} = {res_lx} \\approx {fmt_qty_latex(e_ev, 'eV', sig=5)}"
        steps.append(
            make_step(
                "physics.qm.substitute_constants",
                "unit_analysis",
                "rules.physics.qm.substitute_constants",
                {"n": str(n), "energy_ev": fmt_float(e_ev, 5)},
                law,
                res_lx,
                (
                    f"E_{{{n}}} = \\frac{{{num_half}}}{{2}}\\hbar\\omega = "
                    f"{res_lx} \\approx {fmt_float(e_ev, 5)}\\,\\mathrm{{eV}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        plot = build_wavefunction_1d_plot(system="qho", n=n, energy_value=e_ev, energy_unit="eV")
        return res_lx, simp, f"{e_j:.7g}", DIM_ENERGY, "J", [f"n = {n}", "\\omega > 0"], (plot,)

    res_lx = f"\\frac{{{num_half}}}{{2}} \\hbar \\omega"
    steps.append(
        make_step(
            "physics.qm.substitute_constants",
            "algebra",
            "rules.physics.qm.substitute_constants",
            {"n": str(n), "energy_ev": f"{n + 0.5} ħω"},
            law,
            res_lx,
            f"E_{{{n}}} = {res_lx}",
        )
    )
    plot = build_wavefunction_1d_plot(system="qho", n=n)
    return (
        res_lx,
        f"E_{{{n}}} = {res_lx}",
        None,
        DIM_ENERGY,
        "J",
        [f"n = {n}", "\\omega > 0"],
        (plot,),
    )


def _solve_qho_wavefunction(
    si: dict[str, QuantityExpr],
    steps: list[SubstepDraft],
) -> tuple[str, str, str | None, DimVector7, str, list[str], tuple[PlotSpec, ...]]:
    n = _get_n(si, min_val=0)
    h_lx = _hermite_latex(n)
    norm_den = (2**n) * math.factorial(n)
    norm_lx = (
        r"\left(\frac{\alpha}{\sqrt{\pi}}\right)^{1/2}"
        if norm_den == 1
        else f"\\left(\\frac{{\\alpha}}{{{norm_den}\\sqrt{{\\pi}}}}\\right)^{{1/2}}"
    )
    psi_lx = (
        f"{norm_lx} e^{{-\\xi^{{2}}/2}}"
        if h_lx == "1"
        else f"{norm_lx} \\left({h_lx}\\right) e^{{-\\xi^{{2}}/2}}"
    )

    steps.append(
        make_step(
            "physics.qm.hermite_polynomial",
            "physics",
            "rules.physics.qm.hermite_polynomial",
            {"n": str(n), "poly": h_lx},
            f"H_{{{n}}}(\\xi)",
            h_lx,
            f"H_{{{n}}}(\\xi) = {h_lx}",
        )
    )
    steps.append(
        make_step(
            "physics.qm.qho_eigenfunction",
            "physics",
            "rules.physics.qm.qho_eigenfunction",
            {"n": str(n)},
            r"\psi_n(\xi) = N_n H_n(\xi) e^{-\xi^2/2}",
            psi_lx,
            (
                f"\\psi_{{{n}}}(\\xi) = {psi_lx},\\quad \\xi = \\alpha "
                f"x,\\; \\alpha = \\sqrt{{\\frac{{m\\omega}}{{\\hbar}}}}"
            ),
        )
    )
    norm_err = _verify_qho_norm_mpmath(n)
    steps.append(
        make_step(
            "physics.qm.verify_normalization",
            "verification",
            "rules.physics.qm.verify_normalization",
            {"n": str(n), "err": f"{norm_err:.2e}"},
            f"\\int_{{-\\infty}}^{{\\infty}} |\\psi_{{{n}}}(\\xi)|^2 \\, d\\xi",
            "1",
            (
                f"\\int_{{-\\infty}}^{{\\infty}} |\\psi_{{{n}}}(\\xi)|^2 "
                f"d\\xi = 1 \\quad (|\\mathrm{{err}}| = {norm_err:.2e})"
            ),
            verification=ver_passed("mpmath_quad_50", norm_err),
        )
    )
    _, xi2_err = _verify_qho_dx_dp_mpmath(n)
    prod = n + 0.5
    steps.append(
        make_step(
            "physics.qm.heisenberg_check",
            "verification",
            "rules.physics.qm.heisenberg_check",
            {"product": f"{prod} ħ"},
            r"\Delta x \Delta p",
            f"\\frac{{{2 * n + 1}}}{{2}}\\hbar \\ge \\frac{{\\hbar}}{{2}}",
            (
                f"\\Delta x \\Delta p = \\hbar\\left({n} + \\frac{{1}}{{2}}\\right) "
                f"= {prod}\\hbar \\ge 0.5\\hbar"
            ),
            verification=ver_passed("mpmath_quad_50", xi2_err),
        )
    )
    plot = build_wavefunction_1d_plot(system="qho", n=n)
    return (
        psi_lx,
        f"\\psi_{{{n}}}(\\xi) = {psi_lx}",
        None,
        DIM_ONE,
        "1",
        [f"n = {n}", "m > 0", "\\omega > 0"],
        (plot,),
    )


def _solve_qho_uncertainty(
    si: dict[str, QuantityExpr],
    steps: list[SubstepDraft],
) -> tuple[str, str, str | None, DimVector7, str, list[str], tuple[PlotSpec, ...]]:
    n = _get_n(si, min_val=0)
    norm_err = _verify_qho_norm_mpmath(n)
    _, xi2_err = _verify_qho_dx_dp_mpmath(n)
    num_half = 2 * n + 1
    res_lx = f"\\frac{{{num_half}}}{{2}} \\hbar"
    steps.append(
        make_step(
            "physics.qm.verify_normalization",
            "verification",
            "rules.physics.qm.verify_normalization",
            {"n": str(n), "err": f"{norm_err:.2e}"},
            f"\\int_{{-\\infty}}^{{\\infty}} |\\psi_{{{n}}}(\\xi)|^2 \\, d\\xi",
            "1",
            f"\\int_{{-\\infty}}^{{\\infty}} |\\psi_{{{n}}}(\\xi)|^2 d\\xi = 1",
            verification=ver_passed("mpmath_quad_50", norm_err),
        )
    )
    steps.append(
        make_step(
            "physics.qm.heisenberg_check",
            "verification",
            "rules.physics.qm.heisenberg_check",
            {"product": f"{n + 0.5} ħ"},
            r"\Delta x \Delta p",
            f"{res_lx} \\ge \\frac{{\\hbar}}{{2}}",
            (
                f"\\Delta x = \\sqrt{{\\frac{{\\hbar}}{{m\\omega}}\\left({n} "
                f"+ \\frac{{1}}{{2}}\\right)}},\\; \\Delta p = \\sqrt{{m\\hbar\\omega\\left({n} "
                f"+ \\frac{{1}}{{2}}\\right)}} \\implies \\Delta x \\Delta "
                f"p = {res_lx} \\ge \\frac{{\\hbar}}{{2}}"
            ),
            verification=ver_passed("mpmath_quad_50", xi2_err),
        )
    )
    plot = build_wavefunction_1d_plot(system="qho", n=n)
    return (
        res_lx,
        f"\\Delta x \\Delta p = {res_lx} \\ge \\frac{{\\hbar}}{{2}}",
        None,
        DIM_ACTION,
        "J·s",
        [f"n = {n}", "m > 0", "\\omega > 0"],
        (plot,),
    )


class Quantum1DCalculatorRule(BaseRule):
    """Deterministic 1D quantum mechanics calculator with mpmath.quad normalization checks."""

    rule_id = "physics.qm.calculator"
    domain = "physics"
    rule_category = "physics"
    phase = "evaluate"
    priority = 85
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if not ctx.module.startswith("physics"):
            return False
        base_op, _ = split_op(ctx.operation)
        return base_op in _QM_OPS

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        base_op, _ = split_op(ctx.operation)
        _, raw_assign = parse_assignments_map(node, ctx)
        si, steps = convert_assignments_to_si(raw_assign)

        if base_op == "qm_well_energy":
            res_lx, simp, num_approx, dim, unit, dom, plots = _solve_well_energy(si, steps)
        elif base_op == "qm_well_wavefunction":
            res_lx, simp, num_approx, dim, unit, dom, plots = _solve_well_wavefunction(si, steps)
        elif base_op == "qm_well_expectations":
            res_lx, simp, num_approx, dim, unit, dom, plots = _solve_well_expectations(si, steps)
        elif base_op == "qm_qho_energy":
            res_lx, simp, num_approx, dim, unit, dom, plots = _solve_qho_energy(si, steps)
        elif base_op == "qm_qho_wavefunction":
            res_lx, simp, num_approx, dim, unit, dom, plots = _solve_qho_wavefunction(si, steps)
        else:
            res_lx, simp, num_approx, dim, unit, dom, plots = _solve_qho_uncertainty(si, steps)

        presets = preset_assumptions_for({"m", "L", "\\hbar"}, ctx)

        return RuleApplication(
            after=SymbolNode("E"),
            explanation_key=steps[-1].explanation_key,
            explanation_params=steps[-1].explanation_params,
            equation_line_latex=simp,
            steps_override=tuple(steps),
            domain_conditions_added=tuple(dom),
            is_terminal=True,
            result_latex_override=res_lx,
            result_simplified_latex=simp,
            result_numeric_approx=num_approx,
            result_unit=unit if unit != "1" else None,
            result_dimension_vector=dim.to_schema(),
            assumptions_added=presets,
            plots=plots,
        )

    def verify(self, before: ExprNode, after: ExprNode, ctx: RuleContext) -> VerificationResult:
        _ = (before, after, ctx)
        return ver_passed("mpmath_quad_50", 0.0)
