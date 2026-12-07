"""Micromechanics (UD lamina from fibre + matrix) and ply bookkeeping (FAW / Vf / thickness)."""
from __future__ import annotations

import math

import numpy as np

MICRO_MODELS = [
    ("rom", "Rule of Mixtures (Voigt / Reuss)", "Parallel E1, ν12; series E2, G12. E2 & G12 are lower bounds — usually underestimate."),
    ("halpinTsai", "Halpin-Tsai", "Semi-empirical; ξ = 2 for E2, ξ = 1 for G12 (circular fibres, square array)."),
    ("chamis", "Chamis (NASA)", "Square-root Vf model used in NASA ICAN; good for carbon/epoxy."),
    ("cca", "Composite Cylinder Assemblage (Hashin-Rosen)", "Exact for E1, ν12, G12; E2 from K23 and the G23 lower bound."),
    ("mixed", "Recommended mix", "E1, ν12 ROM · E2 Halpin-Tsai · G12 CCA — common industry choice."),
]


def micromechanics(f: dict, m: dict, Vf: float, model: str) -> dict:
    Vm = 1 - Vf
    Em, num = m["E"], m["nu"]
    Gm = Em / (2 * (1 + num))
    E1rom = f["E1"] * Vf + Em * Vm
    nu12rom = f["nu12"] * Vf + num * Vm
    E2reuss = 1 / (Vf / f["E2"] + Vm / Em)
    G12reuss = 1 / (Vf / f["G12"] + Vm / Gm)

    def ht(Pf, Pm, xi):
        eta = (Pf / Pm - 1) / (Pf / Pm + xi)
        return Pm * (1 + xi * eta * Vf) / (1 - eta * Vf)

    sq = math.sqrt(Vf)
    chE2 = Em / (1 - sq * (1 - Em / f["E2"]))
    chG12 = Gm / (1 - sq * (1 - Gm / f["G12"]))
    chG23 = Gm / (1 - sq * (1 - Gm / f["G23"]))
    ccaG12 = Gm * (f["G12"] * (1 + Vf) + Gm * Vm) / (f["G12"] * Vm + Gm * (1 + Vf))
    nuf23 = f["E2"] / (2 * f["G23"]) - 1
    kf = f["E2"] / (2 * (1 - nuf23 - 2 * f["nu12"] ** 2 * (f["E2"] / f["E1"])))
    km = Em / (2 * (1 + num) * (1 - 2 * num))
    den = Vf / km + Vm / kf + 1 / Gm
    ccaE1 = E1rom + 4 * Vf * Vm * (f["nu12"] - num) ** 2 / den
    ccaNu = nu12rom + Vf * Vm * (f["nu12"] - num) * (1 / km - 1 / kf) / den
    K23 = km + Vf / (1 / (kf - km) + Vm / (km + Gm))
    ccaG23 = Gm * (1 + Vf / (Gm / (f["G23"] - Gm) + (km + 2 * Gm) * Vm / (2 * Gm * (km + Gm))))
    mm = 1 + 4 * K23 * ccaNu ** 2 / ccaE1
    ccaE2 = 4 * K23 * ccaG23 / (K23 + mm * ccaG23)

    E1, E2, G12, nu12, G23 = E1rom, E2reuss, G12reuss, nu12rom, 1 / (Vf / f["G23"] + Vm / Gm)
    if model == "halpinTsai":
        E2, G12, G23 = ht(f["E2"], Em, 2), ht(f["G12"], Gm, 1), ht(f["G23"], Gm, 1)
    elif model == "chamis":
        E2, G12, G23 = chE2, chG12, chG23
    elif model == "cca":
        E1, nu12, E2, G12, G23 = ccaE1, ccaNu, ccaE2, ccaG12, ccaG23
    elif model == "mixed":
        E2, G12, G23 = ht(f["E2"], Em, 2), ccaG12, ht(f["G23"], Gm, 1)
    a1 = (f["E1"] * f["a1"] * Vf + Em * m["a"] * Vm) / (f["E1"] * Vf + Em * Vm)
    a2 = (1 + f["nu12"]) * f["a2"] * Vf + (1 + num) * m["a"] * Vm - a1 * nu12
    b2 = (1 + num) * m.get("b", 0) * Vm if m.get("b") is not None else 0.0
    Xt = f["Xt"] * (Vf + Em / f["E1"] * Vm)
    Xc = min(0.6 * Gm / Vm, Xt)
    return dict(E1=E1, E2=E2, G12=G12, nu12=nu12, G23=G23, a1=a1, a2=a2, rho=f["rho"] * Vf + m["rho"] * Vm, Xt=Xt, Xc=Xc, b2=b2)


def vf_sweep(f, m, model, lo=0.3, hi=0.75, n=46):
    return [dict(Vf=v, **micromechanics(f, m, v, model)) for v in np.linspace(lo, hi, n)]


def micro_to_ply(name, r, m, t, Vf, FAW=None) -> dict:
    """Ply record from a micromechanics result. Strengths other than Xt/Xc are matrix-based guesses."""
    return dict(name=name, kind="ud", E1=r["E1"], E2=r["E2"], G12=r["G12"], nu12=r["nu12"], G13=r["G12"], G23=r["G23"],
                t=t, rho=r["rho"], Xt=r["Xt"], Xc=r["Xc"], Yt=0.6 * m["Xt"], Yc=1.6 * m["Xc"], S12=m["S"], S23=0.8 * m["S"],
                ILSS=m["S"], Sps=None, a1=r["a1"], a2=r["a2"], b1=0, b2=r["b2"], FAW=FAW, Vf=Vf,
                source="Micromechanics estimate (strengths indicative)")


# ---------- ply calculator ----------
def ply_thickness(FAW, rhoF, Vf):
    """t = FAW / (rho_f · Vf).  FAW g/m², rho_f g/cm³, t mm."""
    return FAW / (1000 * rhoF * Vf)


def ply_vf(FAW, rhoF, t):
    return FAW / (1000 * rhoF * t)


def ply_faw(t, rhoF, Vf):
    return t * 1000 * rhoF * Vf


def laminate_density(Vf, rhoF, rhoM, Vv=0.0):
    return Vf * rhoF + (1 - Vf - Vv) * rhoM


def coupon_check(mass, L, W, t, n_plies, FAW, rhoF, rhoM):
    """Weigh & measure a cured coupon: mass g, L/W/t mm, FAW g/m², densities g/cm³."""
    vol = L * W * t / 1000
    rhoC = mass / vol
    fibre_mass = n_plies * FAW * L * W / 1e6
    Wf = fibre_mass / mass
    Vf = rhoC * Wf / rhoF
    Vm = rhoC * (1 - Wf) / rhoM
    return dict(rhoC=rhoC, Wf=Wf, Vf=Vf, Vm=Vm, Vv=1 - Vf - Vm, plyT=t / n_plies)
