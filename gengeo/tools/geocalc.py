"""Deterministic geotechnical calculators.

LLMs are bad at arithmetic chains; the agent should delegate every number to these.
Units: US customary (ft, pcf, psf, days). All functions return dicts so results can be
logged in the trace and cited in the final answer.
"""
from __future__ import annotations

import math

GAMMA_W = 62.4  # pcf

TV = {50: 0.197, 60: 0.287, 70: 0.403, 80: 0.567, 90: 0.848, 95: 1.129}


def effective_stress(layers: list[dict], depth_ft: float, gwt_ft: float, gamma_w: float = GAMMA_W) -> dict:
    """layers: [{"top_ft", "bottom_ft", "gamma_pcf"}...] total unit weights, sorted from surface."""
    sigma = 0.0
    for lay in sorted(layers, key=lambda l: l["top_ft"]):
        top, bot = lay["top_ft"], min(lay["bottom_ft"], depth_ft)
        if bot > top:
            sigma += lay["gamma_pcf"] * (bot - top)
    u = gamma_w * max(depth_ft - gwt_ft, 0.0)
    return {"total_stress_psf": round(sigma, 2), "pore_pressure_psf": round(u, 2),
            "effective_stress_psf": round(sigma - u, 2)}


def stress_increase_2to1(q_psf: float, b_ft: float, l_ft: float, z_ft: float) -> dict:
    d = q_psf * b_ft * l_ft / ((b_ft + z_ft) * (l_ft + z_ft))
    return {"delta_sigma_psf": round(d, 2)}


def consolidation_settlement(h_ft: float, e0: float, cc: float, sigma0_psf: float, delta_sigma_psf: float,
                             cr: float | None = None, sigma_p_psf: float | None = None) -> dict:
    """Primary consolidation settlement of one layer evaluated at mid-depth."""
    sf = sigma0_psf + delta_sigma_psf
    k = h_ft / (1 + e0)
    if sigma_p_psf is None or sigma_p_psf <= sigma0_psf:
        case, s = "normally consolidated", cc * k * math.log10(sf / sigma0_psf)
    elif cr is None:
        raise ValueError("cr is required for overconsolidated clay")
    elif sf <= sigma_p_psf:
        case, s = "OC, final stress <= preconsolidation", cr * k * math.log10(sf / sigma0_psf)
    else:
        case = "OC, final stress > preconsolidation"
        s = cr * k * math.log10(sigma_p_psf / sigma0_psf) + cc * k * math.log10(sf / sigma_p_psf)
    return {"case": case, "final_stress_psf": round(sf, 2),
            "settlement_ft": round(s, 4), "settlement_in": round(s * 12, 2)}


def time_to_consolidation(u_percent: int, h_ft: float, cv_ft2_per_day: float, double_drainage: bool) -> dict:
    if u_percent not in TV:
        raise ValueError(f"u_percent must be one of {sorted(TV)}")
    hdr = h_ft / 2 if double_drainage else h_ft
    t = TV[u_percent] * hdr**2 / cv_ft2_per_day
    return {"Tv": TV[u_percent], "Hdr_ft": hdr, "time_days": round(t, 1), "time_years": round(t / 365.25, 2)}


CALCULATORS = {
    "effective_stress": effective_stress,
    "stress_increase_2to1": stress_increase_2to1,
    "consolidation_settlement": consolidation_settlement,
    "time_to_consolidation": time_to_consolidation,
}
