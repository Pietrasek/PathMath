"""Physics PlotSpec builders for Sprint 10: Bode RLC and 1D QM wavefunctions."""

from __future__ import annotations

import cmath
import math
from typing import Literal

import mpmath as mp

from shared_schemas import PlotSpec

MAX_PHYSICS_PLOT_POINTS = 400
_DEFAULT_PHYSICS_SAMPLES = 240
_BODE_MIN_DB = -120.0


def build_bode_rlc_plot(
    r_ohm: float,
    l_henry: float,
    c_farad: float,
    *,
    topology: str = "lowpass",
    imaginary_unit: str = "j",
    samples: int = _DEFAULT_PHYSICS_SAMPLES,
) -> PlotSpec:
    """Build a log-frequency Bode magnitude [dB] and phase [deg] PlotSpec for a series RLC."""
    n_pts = max(40, min(samples, MAX_PHYSICS_PLOT_POINTS))
    w0 = 1.0 / math.sqrt(l_henry * c_farad)
    f0 = w0 / (2.0 * math.pi)
    q_val = (1.0 / r_ohm) * math.sqrt(l_henry / c_farad)

    f_min = f0 / 100.0
    f_max = f0 * 100.0
    log_min = math.log10(f_min)
    log_max = math.log10(f_max)

    freqs: list[float] = []
    mags_db: list[float] = []
    phases_deg: list[float] = []

    topo = topology if topology in ("lowpass", "bandpass", "highpass") else "lowpass"

    prev_phase: float | None = None
    for idx in range(n_pts):
        frac = idx / (n_pts - 1)
        f_val = 10.0 ** (log_min + frac * (log_max - log_min))
        w = 2.0 * math.pi * f_val
        ratio = w / w0
        # Denominator of series RLC transfer function: 1 - (w/w0)^2 + j * w * R * C
        denom = complex(1.0 - ratio * ratio, w * r_ohm * c_farad)
        if topo == "lowpass":
            num = complex(1.0, 0.0)
        elif topo == "bandpass":
            num = complex(0.0, w * r_ohm * c_farad)
        else:
            num = complex(-ratio * ratio, 0.0)

        h_val = num / denom
        mag = max(abs(h_val), 1e-6)
        db = max(_BODE_MIN_DB, 20.0 * math.log10(mag))
        ph = math.degrees(cmath.phase(h_val))
        # Unwrap smoothly for display continuity
        if prev_phase is not None:
            while ph - prev_phase > 180.0:
                ph -= 360.0
            while ph - prev_phase < -180.0:
                ph += 360.0
        prev_phase = ph

        freqs.append(round(f_val, 6) if f_val >= 0.01 else float(f"{f_val:.6g}"))
        mags_db.append(round(db, 4))
        phases_deg.append(round(ph, 4))

    return PlotSpec(
        plot_id="bode_rlc",
        type="bode_rlc",
        title_key="plots.bode_rlc.title",
        title_params={
            "topology": topo,
            "f0": f"{f0:.4g}",
            "q": f"{q_val:.3g}",
        },
        axes={
            "x_label": "f [Hz]",
            "x_scale": "log",
            "mag_label": f"|H({imaginary_unit}ω)| [dB]",
            "phase_label": f"∠H({imaginary_unit}ω) [°]",
            "f0": float(f"{f0:.6g}"),
        },
        series=[
            {
                "name_key": "plots.bode_rlc.magnitude",
                "panel": "magnitude",
                "x": freqs,
                "y": mags_db,
            },
            {
                "name_key": "plots.bode_rlc.phase",
                "panel": "phase",
                "x": freqs,
                "y": phases_deg,
            },
        ],
        annotations=[
            {
                "type": "vline",
                "x": float(f"{f0:.6g}"),
                "label_key": "plots.bode_rlc.resonance",
                "label_params": {"f0": f"{f0:.4g}"},
            }
        ],
    )


def build_wavefunction_1d_plot(
    *,
    system: Literal["well", "qho"],
    n: int,
    length_m: float | None = None,
    alpha_inv_m: float | None = None,
    energy_value: float | None = None,
    energy_unit: str = "eV",
    x_unit: str = "nm",
    x_scale_factor: float = 1e9,
    samples: int = _DEFAULT_PHYSICS_SAMPLES,
) -> PlotSpec:
    """Build a 2-panel 1D quantum wavefunction PlotSpec: ψ_n(x) and |ψ_n(x)|² with E_n level."""
    n_pts = max(60, min(samples, MAX_PHYSICS_PLOT_POINTS))
    xs: list[float] = []
    psi_vals: list[float] = []
    prob_vals: list[float] = []

    if system == "well":
        width = length_m if (length_m is not None and length_m > 0.0) else 1.0
        if length_m is None:
            x_unit = "L"
            x_scale_factor = 1.0
        disp_width = width * x_scale_factor
        # Normalized in display coordinate u = x / L ∈ [0, 1] so curve amplitude is O(1)
        amp = math.sqrt(2.0)
        for idx in range(n_pts):
            u = idx / (n_pts - 1)
            x_disp = u * disp_width
            psi_u = amp * math.sin(n * math.pi * u)
            prob_u = psi_u * psi_u
            xs.append(round(x_disp, 6))
            psi_vals.append(round(psi_u, 6))
            prob_vals.append(round(prob_u, 6))
        title_key = "plots.wavefunction_1d.well_title"
        x_label = f"x [{x_unit}]"
        e_ref = 0.0
    else:
        xi_max = max(4.5, math.sqrt(2 * n + 1) + 3.2)
        norm_c = 1.0 / math.sqrt(float((2**n) * math.factorial(n)) * math.sqrt(math.pi))
        use_dimless = alpha_inv_m is None or alpha_inv_m <= 0.0
        x_label = "ξ = αx" if use_dimless else f"x [{x_unit}]"
        for idx in range(n_pts):
            xi = -xi_max + (2.0 * xi_max) * idx / (n_pts - 1)
            h_val = float(mp.hermite(n, mp.mpf(xi)))
            psi_xi = norm_c * h_val * math.exp(-0.5 * xi * xi)
            prob_xi = psi_xi * psi_xi
            if use_dimless:
                x_disp = xi
            else:
                assert alpha_inv_m is not None
                x_disp = (xi / alpha_inv_m) * x_scale_factor
            xs.append(round(x_disp, 6))
            psi_vals.append(round(psi_xi, 6))
            prob_vals.append(round(prob_xi, 6))
        title_key = "plots.wavefunction_1d.qho_title"
        e_ref = 0.0

    energy_str = f"{energy_value:.4g} {energy_unit}" if energy_value is not None else f"E_{n}"

    return PlotSpec(
        plot_id="wavefunction_1d",
        type="wavefunction_1d",
        title_key=title_key,
        title_params={"n": str(n)},
        axes={
            "x_label": x_label,
            "psi_label": f"ψ_{n}",
            "prob_label": f"|ψ_{n}|²",
            "energy_label": energy_str,
            "energy_ref": e_ref,
        },
        series=[
            {
                "name_key": "plots.wavefunction_1d.psi",
                "panel": "psi",
                "x": xs,
                "y": psi_vals,
            },
            {
                "name_key": "plots.wavefunction_1d.prob",
                "panel": "prob",
                "x": xs,
                "y": prob_vals,
            },
            {
                "name_key": "plots.wavefunction_1d.energy_level",
                "panel": "energy",
                "x": [xs[0], xs[-1]],
                "y": [e_ref, e_ref],
            },
        ],
        annotations=[
            {
                "type": "hline",
                "y": e_ref,
                "label_key": "plots.wavefunction_1d.energy_level",
                "label_params": {"n": str(n), "energy": energy_str},
            }
        ],
    )
