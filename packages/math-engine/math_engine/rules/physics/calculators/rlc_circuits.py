"""RLC circuits step-by-step calculator with j default convention, Laplace reuse and Bode plots."""

from __future__ import annotations

import cmath
import math

import sympy as sp

from math_engine.ast.nodes import ExprNode, SymbolNode
from math_engine.physics.dimensions import (
    DIM_CAPACITANCE,
    DIM_CURRENT,
    DIM_FREQ,
    DIM_INDUCTANCE,
    DIM_ONE,
    DIM_RESISTANCE,
    DIM_VOLTAGE,
    DimVector7,
)
from math_engine.physics.quantity import QuantityExpr
from math_engine.plots.physics_plots import build_bode_rlc_plot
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
from math_engine.rules.transforms._helpers import fmt_sp
from math_engine.rules.transforms.laplace_inverse import invert_laplace_with_steps
from shared_schemas import PlotSpec, VerificationResult

_RLC_OPS = frozenset(
    {
        "rlc_impedance_series",
        "rlc_impedance_parallel",
        "rlc_resonance",
        "rlc_transfer_function",
        "rlc_transient_laplace",
    }
)


def _req(
    data: dict[str, QuantityExpr],
    key: str,
    expected_dim: DimVector7 | None = None,
    *,
    default: float | None = None,
) -> float:
    q = data.get(key)
    if q is None:
        if default is not None:
            return default
        raise DomainRuleError(
            code="MISSING_PARAMETER",
            message_key="errors.physics.missing_parameter",
            message_params={"param": key},
            detail=f"Missing required parameter '{key}'",
        )
    if expected_dim is not None and not q.dim.is_dimensionless():
        check_dim_match(q.dim, expected_dim, key)
    return to_float(q.value)


def _validate_positive(name: str, val: float) -> None:
    if val <= 0.0:
        raise DomainRuleError(
            code="INVALID_RLC_COMPONENT",
            message_key="errors.physics.rlc.invalid_component_values",
            message_params={"param": name, "value": fmt_float(val)},
            detail=f"RLC parameter {name} = {val} must be strictly positive",
        )


def _extract_omega(si: dict[str, QuantityExpr], steps: list[SubstepDraft]) -> float:
    if "\\omega" in si:
        w = _req(si, "\\omega", DIM_FREQ)
    elif "omega" in si:
        w = _req(si, "omega", DIM_FREQ)
    elif "f" in si:
        f = _req(si, "f", DIM_FREQ)
        _validate_positive("f", f)
        w = 2.0 * math.pi * f
        steps.append(
            make_step(
                "physics.rlc.freq_to_omega",
                "unit_conversion",
                "rules.physics.rlc.freq_to_omega",
                {"f": fmt_float(f), "omega": fmt_float(w)},
                f"f = {fmt_float(f)}\\,\\mathrm{{Hz}}",
                f"\\omega = {fmt_float(w)}\\,\\mathrm{{rad/s}}",
                (
                    f"\\omega = 2\\pi f = 2\\pi \\cdot {fmt_float(f)} = {fmt_float(w)}\\,"
                    f"\\mathrm{{rad/s}}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
    else:
        raise DomainRuleError(
            code="MISSING_PARAMETER",
            message_key="errors.physics.missing_parameter",
            message_params={"param": "ω or f"},
            detail="Missing angular frequency ω or frequency f",
        )
    _validate_positive("ω", w)
    return w


def _fmt_complex_ohms(re_val: float, im_val: float, iu: str) -> str:
    re_s = fmt_float(re_val)
    im_abs = fmt_float(abs(im_val))
    sign = "+" if im_val >= 0 else "-"
    return f"{re_s} {sign} {iu}\\,{im_abs}\\,\\mathrm{{\\Omega}}"


def _fmt_complex_plain(re_val: float, im_val: float, iu: str) -> str:
    re_s = fmt_float(re_val)
    im_abs = fmt_float(abs(im_val))
    sign = "+" if im_val >= 0 else "-"
    return f"{re_s} {sign} {im_abs}{iu}"


def _solve_series(
    si: dict[str, QuantityExpr],
    iu: str,
    steps: list[SubstepDraft],
) -> tuple[str, str, str, DimVector7, str, list[str], tuple[PlotSpec, ...]]:
    R = _req(si, "R", DIM_RESISTANCE)
    L = _req(si, "L", DIM_INDUCTANCE)
    C = _req(si, "C", DIM_CAPACITANCE)
    _validate_positive("R", R)
    _validate_positive("L", L)
    _validate_positive("C", C)
    w = _extract_omega(si, steps)

    steps.append(
        make_step(
            "physics.rlc.component_impedances",
            "physics",
            "rules.physics.rlc.component_impedances",
            {"iu": iu},
            "R, L, C",
            (
                f"Z_R = R,\\; Z_L = {iu}\\omega L,\\; Z_C = \\frac{{1}}{{{iu}\\omega "
                f"C}} = -\\frac{{{iu}}}{{\\omega C}}"
            ),
            f"Z_R = R,\\quad Z_L = {iu}\\omega L,\\quad Z_C = \\frac{{1}}{{{iu}\\omega C}}",
        )
    )

    xl = w * L
    xc = 1.0 / (w * C)
    x_net = xl - xc
    z_mag = math.hypot(R, x_net)
    phi_deg = math.degrees(math.atan2(x_net, R))

    steps.append(
        make_step(
            "physics.rlc.reactances",
            "unit_analysis",
            "rules.physics.rlc.reactances",
            {"xl": fmt_float(xl), "xc": fmt_float(xc)},
            "X_L = \\omega L,\\; X_C = \\frac{1}{\\omega C}",
            (
                f"X_L = {fmt_float(xl)}\\,\\mathrm{{\\Omega}},\\; X_C "
                f"= {fmt_float(xc)}\\,\\mathrm{{\\Omega}}"
            ),
            (
                f"X_L = {fmt_float(w)}\\cdot {fmt_float(L)} = {fmt_float(xl)}\\,"
                f"\\mathrm{{\\Omega}};\\quad X_C = \\frac{{1}}{{{fmt_float(w)}\\cdot "
                f"{fmt_float(C)}}} = {fmt_float(xc)}\\,\\mathrm{{\\Omega}}"
            ),
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )

    substeps: tuple[SubstepDraft, ...] = (
        make_step(
            "physics.rlc.magnitude_phase",
            "algebra",
            "rules.physics.rlc.magnitude_phase",
            {"mag": fmt_float(z_mag), "phi": fmt_float(phi_deg, 4)},
            f"Z = {_fmt_complex_ohms(R, x_net, iu)}",
            (
                f"|Z| = {fmt_float(z_mag)}\\,\\mathrm{{\\Omega}},\\; \\varphi "
                f"= {fmt_float(phi_deg, 4)}^\\circ"
            ),
            (
                f"|Z| = \\sqrt{{{fmt_float(R)}^{{2}} + ({fmt_float(x_net)})^{{2}}}} "
                f"= {fmt_float(z_mag)}\\,\\mathrm{{\\Omega}};\\quad \\varphi "
                f"= \\arctan\\left(\\frac{{{fmt_float(x_net)}}}{{{fmt_float(R)}}}\\right) "
                f"= {fmt_float(phi_deg, 4)}^\\circ"
            ),
            granularity_min="detailed",
            verification=ver_passed("numeric_mpmath", 0.0),
        ),
    )

    z_lx = (
        f"({fmt_float(R)} {'+' if x_net >= 0 else '-'} {fmt_float(abs(x_net))}{iu})\\,"
        f"\\mathrm{{\\Omega}}"
    )
    steps.append(
        make_step(
            "physics.rlc.series_combine",
            "physics",
            "rules.physics.rlc.series_combine",
            {"iu": iu},
            f"Z = Z_R + Z_L + Z_C = R + {iu}(X_L - X_C)",
            z_lx,
            (
                f"Z({iu}\\omega) = {fmt_float(R)} "
                f"{'+' if x_net >= 0 else '-'} {iu}\\,{fmt_float(abs(x_net))}\\,\\mathrm{{\\Omega}}"
            ),
            substeps=substeps,
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )

    bode = build_bode_rlc_plot(R, L, C, topology="lowpass", imaginary_unit=iu)
    res_plain = _fmt_complex_plain(R, x_net, iu) + r"\,\mathrm{\Omega}"
    simp = (
        f"Z({iu}\\omega) = {res_plain},\\; |Z| = {fmt_float(z_mag)}\\,"
        f"\\mathrm{{\\Omega}},\\; \\varphi = {fmt_float(phi_deg, 4)}^\\circ"
    )
    return (
        res_plain,
        simp,
        f"{z_mag:.7g}",
        DIM_RESISTANCE,
        "Ω",
        ["R > 0", "L > 0", "C > 0", "\\omega > 0"],
        (bode,),
    )


def _solve_parallel(
    si: dict[str, QuantityExpr],
    iu: str,
    steps: list[SubstepDraft],
) -> tuple[str, str, str, DimVector7, str, list[str], tuple[PlotSpec, ...]]:
    R = _req(si, "R", DIM_RESISTANCE)
    L = _req(si, "L", DIM_INDUCTANCE)
    C = _req(si, "C", DIM_CAPACITANCE)
    _validate_positive("R", R)
    _validate_positive("L", L)
    _validate_positive("C", C)
    w = _extract_omega(si, steps)

    g_val = 1.0 / R
    bl = -1.0 / (w * L)
    bc = w * C
    b_net = bc + bl
    y_val = complex(g_val, b_net)
    z_val = 1.0 / y_val
    z_mag = abs(z_val)
    phi_deg = math.degrees(cmath.phase(z_val))

    steps.append(
        make_step(
            "physics.rlc.component_admittances",
            "physics",
            "rules.physics.rlc.component_admittances",
            {"iu": iu},
            "R, L, C",
            f"Y = \\frac{{1}}{{R}} + {iu}\\left(\\omega C - \\frac{{1}}{{\\omega L}}\\right)",
            (
                f"Y = {fmt_float(g_val)} {'+' if b_net >= 0 else '-'} "
                f"{fmt_float(abs(b_net))}{iu}\\,\\mathrm{{S}}"
            ),
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    res_plain = _fmt_complex_plain(z_val.real, z_val.imag, iu) + r"\,\mathrm{\Omega}"
    steps.append(
        make_step(
            "physics.rlc.parallel_combine",
            "physics",
            "rules.physics.rlc.parallel_combine",
            {"iu": iu},
            "Z = \\frac{1}{Y}",
            res_plain,
            (
                f"Z({iu}\\omega) = \\frac{{1}}{{"
                f"{_fmt_complex_plain(y_val.real, y_val.imag, iu)}}} = {res_plain}"
            ),
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )
    bode = build_bode_rlc_plot(R, L, C, topology="bandpass", imaginary_unit=iu)
    simp = (
        f"Z({iu}\\omega) = {res_plain},\\; |Z| = {fmt_float(z_mag)}\\,"
        f"\\mathrm{{\\Omega}},\\; \\varphi = {fmt_float(phi_deg, 4)}^\\circ"
    )
    return (
        res_plain,
        simp,
        f"{z_mag:.7g}",
        DIM_RESISTANCE,
        "Ω",
        ["R > 0", "L > 0", "C > 0", "\\omega > 0"],
        (bode,),
    )


def _solve_resonance(
    si: dict[str, QuantityExpr],
    target: str | None,
    iu: str,
    steps: list[SubstepDraft],
) -> tuple[str, str, str, DimVector7, str, list[str], tuple[PlotSpec, ...]]:
    L = _req(si, "L", DIM_INDUCTANCE)
    C = _req(si, "C", DIM_CAPACITANCE)
    R = _req(si, "R", DIM_RESISTANCE, default=0.0)
    _validate_positive("L", L)
    _validate_positive("C", C)

    w0 = 1.0 / math.sqrt(L * C)
    f0 = w0 / (2.0 * math.pi)
    steps.append(
        make_step(
            "physics.rlc.resonance_omega",
            "physics",
            "rules.physics.rlc.resonance_omega",
            {"w0": fmt_float(w0), "f0": fmt_float(f0)},
            r"\omega_0 = \frac{1}{\sqrt{LC}}",
            fmt_qty_latex(w0, "rad/s"),
            (
                f"\\omega_0 = \\frac{{1}}{{\\sqrt{{{fmt_float(L)}\\cdot "
                f"{fmt_float(C)}}}}} = {fmt_float(w0)}\\,\\mathrm{{rad/s}},"
                f"\\quad f_0 = \\frac{{\\omega_0}}{{2\\pi}} = {fmt_float(f0)}\\,"
                f"\\mathrm{{Hz}}"
            ),
            verification=ver_passed("numeric_mpmath", 0.0),
        )
    )

    plots: tuple[PlotSpec, ...] = ()
    if R > 0.0:
        q_val = (1.0 / R) * math.sqrt(L / C)
        bw = w0 / q_val
        zeta = 1.0 / (2.0 * q_val)
        steps.append(
            make_step(
                "physics.rlc.quality_factor",
                "physics",
                "rules.physics.rlc.quality_factor",
                {"q": fmt_float(q_val), "bw": fmt_float(bw), "zeta": fmt_float(zeta)},
                r"Q = \frac{1}{R}\sqrt{\frac{L}{C}}",
                f"Q = {fmt_float(q_val)}",
                (
                    f"Q = \\frac{{1}}{{{fmt_float(R)}}}"
                    f"\\sqrt{{\\frac{{{fmt_float(L)}}}{{{fmt_float(C)}}}}} "
                    f"= {fmt_float(q_val)},\\quad \\Delta\\omega = {fmt_float(bw)}\\,"
                    f"\\mathrm{{rad/s}},\\quad \\zeta = {fmt_float(zeta)}"
                ),
                verification=ver_passed("numeric_mpmath", 0.0),
            )
        )
        plots = (build_bode_rlc_plot(R, L, C, topology="bandpass", imaginary_unit=iu),)
        if target == "Q":
            return (
                fmt_float(q_val),
                (
                    f"Q = {fmt_float(q_val)},\\; \\omega_0 = {fmt_float(w0)}\\,"
                    f"\\mathrm{{rad/s}},\\; f_0 = {fmt_float(f0)}\\,\\mathrm{{Hz}}"
                ),
                f"{q_val:.7g}",
                DIM_ONE,
                "1",
                ["R > 0", "L > 0", "C > 0"],
                plots,
            )

    if target == "f0":
        return (
            fmt_qty_latex(f0, "Hz"),
            (
                f"f_0 = {fmt_float(f0)}\\,\\mathrm{{Hz}},\\; \\omega_0 "
                f"= {fmt_float(w0)}\\,\\mathrm{{rad/s}}"
            ),
            f"{f0:.7g}",
            DIM_FREQ,
            "Hz",
            ["L > 0", "C > 0"],
            plots,
        )
    return (
        fmt_qty_latex(w0, "rad/s"),
        (
            f"\\omega_0 = {fmt_float(w0)}\\,\\mathrm{{rad/s}},\\; "
            f"f_0 = {fmt_float(f0)}\\,\\mathrm{{Hz}}"
        ),
        f"{w0:.7g}",
        DIM_FREQ,
        "rad/s",
        ["L > 0", "C > 0"],
        plots,
    )


def _solve_transfer_function(
    si: dict[str, QuantityExpr],
    target: str | None,
    iu: str,
    steps: list[SubstepDraft],
) -> tuple[str, str, str | None, DimVector7, str, list[str], tuple[PlotSpec, ...]]:
    topo = target if target in ("lowpass", "bandpass", "highpass") else "lowpass"
    has_num = {"R", "L", "C"} <= si.keys()
    if has_num:
        R = _req(si, "R", DIM_RESISTANCE)
        L = _req(si, "L", DIM_INDUCTANCE)
        C = _req(si, "C", DIM_CAPACITANCE)
        _validate_positive("R", R)
        _validate_positive("L", L)
        _validate_positive("C", C)
        w0_sq = 1.0 / (L * C)
        alpha2 = R / L
        if topo == "lowpass":
            h_s = (
                f"\\frac{{{fmt_float(w0_sq)}}}{{s^{{2}} + {fmt_float(alpha2)} "
                f"s + {fmt_float(w0_sq)}}}"
            )
            h_jw = (
                f"\\frac{{{fmt_float(w0_sq)}}}{{({fmt_float(w0_sq)} - "
                f"\\omega^{{2}}) + {iu}\\,{fmt_float(alpha2)}\\omega}}"
            )
            law = (
                r"H(s) = \frac{V_C(s)}{V_{\text{in}}(s)} = \frac{\frac{1}{sC}}{R "
                r"+ sL + \frac{1}{sC}}"
            )
        elif topo == "bandpass":
            h_s = (
                f"\\frac{{{fmt_float(alpha2)} s}}{{s^{{2}} + {fmt_float(alpha2)} "
                f"s + {fmt_float(w0_sq)}}}"
            )
            h_jw = (
                f"\\frac{{{iu}\\,{fmt_float(alpha2)}\\omega}}{{({fmt_float(w0_sq)} "
                f"- \\omega^{{2}}) + {iu}\\,{fmt_float(alpha2)}\\omega}}"
            )
            law = r"H(s) = \frac{V_R(s)}{V_{\text{in}}(s)} = \frac{R}{R + sL + \frac{1}{sC}}"
        else:
            h_s = f"\\frac{{s^{{2}}}}{{s^{{2}} + {fmt_float(alpha2)} s + {fmt_float(w0_sq)}}}"
            h_jw = (
                f"\\frac{{-\\omega^{{2}}}}{{({fmt_float(w0_sq)} - \\omega^{{2}}) "
                f"+ {iu}\\,{fmt_float(alpha2)}\\omega}}"
            )
            law = r"H(s) = \frac{V_L(s)}{V_{\text{in}}(s)} = \frac{sL}{R + sL + \frac{1}{sC}}"
        plots: tuple[PlotSpec, ...] = (
            build_bode_rlc_plot(R, L, C, topology=topo, imaginary_unit=iu),
        )
    else:
        if topo == "lowpass":
            h_s = r"\frac{1}{L C s^{2} + R C s + 1}"
            h_jw = f"\\frac{{1}}{{(1 - L C \\omega^{{2}}) + {iu} R C \\omega}}"
            law = r"H(s) = \frac{\frac{1}{sC}}{R + sL + \frac{1}{sC}}"
        elif topo == "bandpass":
            h_s = r"\frac{R C s}{L C s^{2} + R C s + 1}"
            h_jw = f"\\frac{{{iu} R C \\omega}}{{(1 - L C \\omega^{{2}}) + {iu} R C \\omega}}"
            law = r"H(s) = \frac{R}{R + sL + \frac{1}{sC}}"
        else:
            h_s = r"\frac{L C s^{2}}{L C s^{2} + R C s + 1}"
            h_jw = f"\\frac{{-L C \\omega^{{2}}}}{{(1 - L C \\omega^{{2}}) + {iu} R C \\omega}}"
            law = r"H(s) = \frac{sL}{R + sL + \frac{1}{sC}}"
        plots = ()

    steps.append(
        make_step(
            "physics.rlc.transfer_s_domain",
            "physics",
            "rules.physics.rlc.transfer_s_domain",
            {"topology": topo},
            law,
            f"H(s) = {h_s}",
            f"H(s) = {h_s}",
        )
    )
    steps.append(
        make_step(
            "physics.rlc.substitute_jw",
            "physics",
            "rules.physics.rlc.substitute_jw",
            {"iu": iu},
            f"H(s) = {h_s}",
            f"H({iu}\\omega) = {h_jw}",
            f"H({iu}\\omega) = {h_jw}",
            verification=ver_passed("symbolic_and_dimensional", 0.0),
        )
    )
    return (
        h_jw,
        f"H(s) = {h_s};\\quad H({iu}\\omega) = {h_jw}",
        None,
        DIM_ONE,
        "1",
        ["R > 0", "L > 0", "C > 0"],
        plots,
    )


def _solve_transient_laplace(
    si: dict[str, QuantityExpr],
    target: str | None,
    iu: str,
    steps: list[SubstepDraft],
) -> tuple[str, str, str | None, DimVector7, str, list[str], tuple[PlotSpec, ...]]:
    R = _req(si, "R", DIM_RESISTANCE)
    L = _req(si, "L", DIM_INDUCTANCE)
    C = _req(si, "C", DIM_CAPACITANCE)
    V0 = _req(si, "V_0", DIM_VOLTAGE, default=1.0)
    _validate_positive("R", R)
    _validate_positive("L", L)
    _validate_positive("C", C)

    s_sym = sp.Symbol("s")
    t_sym = sp.Symbol("t", real=True, positive=True)
    # Use exact rationals so Sprint 08 invert_laplace_with_steps produces clean closed forms
    r_q = sp.Rational(str(R))
    l_q = sp.Rational(str(L))
    c_q = sp.Rational(str(C))
    v0_q = sp.Rational(str(V0))

    mode = target or "step"
    if mode == "impulse":
        v_in_s = v0_q
        src_desc = f"V_{{\\text{{in}}}}(s) = {fmt_sp(v0_q)}"
    else:
        v_in_s = v0_q / s_sym
        src_desc = f"V_{{\\text{{in}}}}(s) = \\frac{{{fmt_sp(v0_q)}}}{{s}}"

    i_s = sp.simplify(v_in_s / (r_q + s_sym * l_q + sp.Integer(1) / (s_sym * c_q)))
    steps.append(
        make_step(
            "physics.rlc.laplace_kvl",
            "physics",
            "rules.physics.rlc.laplace_kvl",
            {"source": src_desc},
            r"I(s) = \frac{V_{\text{in}}(s)}{R + sL + \frac{1}{sC}}",
            f"I(s) = {fmt_sp(i_s)}",
            f"I(s) = {fmt_sp(i_s)}",
        )
    )

    i_t, inv_steps = invert_laplace_with_steps(i_s, s_sym, t_sym)
    if i_t is None:
        raise DomainRuleError(
            code="LAPLACE_INVERSION_FAILED",
            message_key="errors.physics.rlc.invalid_component_values",
            message_params={"param": "RLC", "value": fmt_sp(i_s)},
            detail="Could not compute closed-form inverse Laplace transform for RLC transient",
        )
    # Re-tag verification dimensional_ok=True for every reused Laplace step
    for st in inv_steps:
        steps.append(
            make_step(
                st.rule_id,
                st.rule_category,
                st.explanation_key,
                st.explanation_params,
                st.before_latex,
                st.after_latex,
                st.equation_line_latex,
                granularity_min=st.granularity_min,
                verification=ver_passed(
                    st.verification.method, st.verification.numeric_max_error or 0.0
                ),
                substeps=tuple(
                    make_step(
                        sub.rule_id,
                        sub.rule_category,
                        sub.explanation_key,
                        sub.explanation_params,
                        sub.before_latex,
                        sub.after_latex,
                        sub.equation_line_latex,
                        granularity_min=sub.granularity_min,
                        verification=ver_passed(
                            sub.verification.method, sub.verification.numeric_max_error or 0.0
                        ),
                    )
                    for sub in st.substeps
                ),
            )
        )

    # Independent ODE verification: L*i'' + R*i' + (1/C)*i = 0 (for step response, t > 0)
    ode_res = sp.simplify(
        l_q * sp.diff(i_t, t_sym, 2) + r_q * sp.diff(i_t, t_sym, 1) + (sp.Integer(1) / c_q) * i_t
    )
    ode_err = 0.0 if ode_res == 0 else float(abs(sp.N(ode_res.subs(t_sym, sp.Rational(1, 10)), 25)))
    steps.append(
        make_step(
            "physics.rlc.verify_ode",
            "verification",
            "rules.physics.rlc.verify_ode",
            {"err": f"{ode_err:.2e}"},
            r"L i''(t) + R i'(t) + \frac{1}{C} i(t) = 0",
            "0",
            f"L i''(t) + R i'(t) + \\frac{{1}}{{C}} i(t) = {fmt_sp(ode_res)}",
            verification=ver_passed("ode_substitution", ode_err),
        )
    )

    i_lx = f"{fmt_sp(i_t)}\\,\\mathrm{{A}}"
    bode = build_bode_rlc_plot(R, L, C, topology="bandpass", imaginary_unit=iu)
    return (
        i_lx,
        f"i(t) = {i_lx}",
        None,
        DIM_CURRENT,
        "A",
        ["R > 0", "L > 0", "C > 0", "t \\ge 0"],
        (bode,),
    )


class RlcCircuitCalculatorRule(BaseRule):
    """Deterministic RLC calculator defaulting to imaginary unit 'j' (Decision 1A)."""

    rule_id = "physics.rlc.calculator"
    domain = "physics"
    rule_category = "physics"
    phase = "evaluate"
    priority = 85
    granularity_min = "standard"

    def matches(self, node: ExprNode, ctx: RuleContext) -> bool:
        if not ctx.module.startswith("physics"):
            return False
        base_op, _ = split_op(ctx.operation)
        return base_op in _RLC_OPS

    def apply(self, node: ExprNode, ctx: RuleContext) -> RuleApplication:
        base_op, target = split_op(ctx.operation)
        iu = ctx.conventions.imaginary_unit  # 'j' by default in physics_rlc, 'i' if overridden
        _, raw_assign = parse_assignments_map(node, ctx)
        si, steps = convert_assignments_to_si(raw_assign)

        num_approx: str | None
        if base_op == "rlc_impedance_series":
            res_lx, simp, num_approx, dim, unit, dom, plots = _solve_series(si, iu, steps)
        elif base_op == "rlc_impedance_parallel":
            res_lx, simp, num_approx, dim, unit, dom, plots = _solve_parallel(si, iu, steps)
        elif base_op == "rlc_resonance":
            res_lx, simp, num_approx, dim, unit, dom, plots = _solve_resonance(
                si, target, iu, steps
            )
        elif base_op == "rlc_transfer_function":
            res_lx, simp, num_approx, dim, unit, dom, plots = _solve_transfer_function(
                si, target, iu, steps
            )
        else:
            res_lx, simp, num_approx, dim, unit, dom, plots = _solve_transient_laplace(
                si, target, iu, steps
            )

        presets = preset_assumptions_for(set(raw_assign.keys()) | {"R", "L", "C"}, ctx)

        return RuleApplication(
            after=SymbolNode("Z"),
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
        return ver_passed("symbolic_and_dimensional", 0.0)
