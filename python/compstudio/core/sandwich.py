"""Sandwich beam / panel theory (faces = laminates, core = core material dict).

Refs: Zenkert "An Introduction to Sandwich Construction"; Allen 1969; ASTM D7249/D7250;
HexWeb Honeycomb Sandwich Design Technology.
"""
from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .clt import Laminate, LoadCase, build_laminate, core_to_lamina, eng_constants
from .failure import first_ply_failure
from .plate import Section


@dataclass
class SandwichInput:
    top: list  # [(Lamina, angle)] outer surface first
    bot: list  # [(Lamina, angle)] in stack order (inner → outer surface)
    core: dict
    c: float  # core thickness, mm
    ribbon: str = "x"  # honeycomb ribbon (L) direction relative to panel x
    wrinkleQ: float = 0.5  # wrinkling knock-down coefficient


@dataclass
class SandwichProps:
    t1: float
    t2: float
    c: float
    d: float
    h: float
    E1x: float
    E2x: float
    E1y: float
    E2y: float
    Dx: float  # N·mm (per width)
    Dy: float
    Sx: float  # N/mm (per width)
    Sy: float
    Gxz: float
    Gyz: float
    FsX: float
    FsY: float
    areal_mass: float  # kg/m²
    full: Laminate
    topL: Laminate
    botL: Laminate


def sandwich_props(s: SandwichInput) -> SandwichProps:
    topL, botL = build_laminate(s.top), build_laminate(s.bot)
    t1, t2, c = topL.h, botL.h, s.c
    d = c + (t1 + t2) / 2
    e1, e2 = eng_constants(topL), eng_constants(botL)
    core = s.core
    Gxz = core["GL"] if s.ribbon == "x" else core["GW"]
    Gyz = core["GW"] if s.ribbon == "x" else core["GL"]
    FsX = core["FsL"] if s.ribbon == "x" else core["FsW"]
    FsY = core["FsW"] if s.ribbon == "x" else core["FsL"]

    def bend(E1, E2):
        return E1 * t1 * E2 * t2 * d * d / (E1 * t1 + E2 * t2) + (E1 * t1 ** 3 + E2 * t2 ** 3) / 12

    full = build_laminate(list(s.top) + [(core_to_lamina(core, c), 0.0 if s.ribbon == "x" else 90.0)] + list(s.bot))
    return SandwichProps(t1, t2, c, d, t1 + t2 + c, e1["Ex"], e2["Ex"], e1["Ey"], e2["Ey"],
                         bend(e1["Ex"], e2["Ex"]), bend(e1["Ey"], e2["Ey"]), Gxz * d * d / c, Gyz * d * d / c,
                         Gxz, Gyz, FsX, FsY, topL.areal_mass + botL.areal_mass + core["rho"] * c / 1000, full, topL, botL)


def sandwich_section(p: SandwichProps) -> Section:
    """Plate section for the Ritz solver: CLT D of the full stack, sandwich transverse shear stiffness."""
    return Section(p.full.D, np.array([[p.Sy, 0], [0, p.Sx]]), p.full.I0, p.full.I2, p.h, p.full.A, p.full.B, "Sandwich")


def local_limits(s: SandwichInput, p: SandwichProps, direction="x") -> dict:
    """Wrinkling σ = Q (Ef Ec Gc)^(1/3); dimpling σ = 2 Ef/(1−ν²) (tf/s)² (honeycomb); crimping N = Gc d²/c."""
    Q = s.wrinkleQ
    G = p.Gxz if direction == "x" else p.Gyz
    E1 = p.E1x if direction == "x" else p.E1y
    E2 = p.E2x if direction == "x" else p.E2y
    wr = lambda Ef: Q * (Ef * s.core["Ec"] * G) ** (1 / 3)
    cell = s.core.get("cell")
    dimp = lambda Ef, tf: (2 * Ef / (1 - 0.09) * (tf / cell) ** 2) if (s.core["type"] == "honeycomb" and cell) else None
    N = G * p.d ** 2 / p.c
    return dict(wrinkling1=wr(E1), wrinkling2=wr(E2), dimpling1=dimp(E1, p.t1), dimpling2=dimp(E2, p.t2),
                crimpingN=N, crimpingStress=N / (p.t1 + p.t2))


# δ = kb P L³/D + ks P L/S ; Mmax = mFac P L ; Vmax = vFac P  (P = total load)
BEAM_CASES = [
    ("ss-center", "Simply supported, central point load (3-point bend)", 1 / 48, 1 / 4, 1 / 4, 1 / 2),
    ("ss-uniform", "Simply supported, uniform load", 5 / 384, 1 / 8, 1 / 8, 1 / 2),
    ("cant-tip", "Cantilever, tip load", 1 / 3, 1, 1, 1),
    ("cant-uniform", "Cantilever, uniform load", 1 / 8, 1 / 2, 1 / 2, 1),
    ("ff-center", "Fixed-fixed, central point load", 1 / 192, 1 / 4, 1 / 8, 1 / 2),
    ("ff-uniform", "Fixed-fixed, uniform load", 1 / 384, 1 / 8, 1 / 12, 1 / 2),
    ("4pt-quarter", "4-point bend, loads at quarter points (ASTM D7249)", 11 / 768, 1 / 8, 1 / 8, 1 / 2),
]
BEAM_CASE = {c[0]: dict(id=c[0], name=c[1], kb=c[2], ks=c[3], mFac=c[4], vFac=c[5]) for c in BEAM_CASES}


def face_strength(L: Laminate, direction="x", sense="t", crit="maxStress") -> float:
    """Face membrane strength along a direction (first-ply failure, uniaxial), as average stress N/t (MPa)."""
    sg = 1 if sense == "t" else -1
    N = (sg, 0, 0) if direction == "x" else ((0, sg, 0) if direction == "y" else (0, 0, 1))
    return first_ply_failure(L, LoadCase(N=N), crit, residual_as_prestress=False).SF / L.h


def sandwich_beam(s: SandwichInput, p: SandwichProps, b, L, P, case_id="ss-center", pad=25.0, direction="x") -> dict:
    """Sandwich beam of width b under total load P. Face stress σ = M/(d·t·b); core τ = V/(d·b).
    Indentation (local core crushing) under a loading pad of length `pad`: P = Fc · b · (pad + 2 t1)."""
    bc = BEAM_CASE[case_id]
    D = (p.Dx if direction == "x" else p.Dy) * b
    S = (p.Sx if direction == "x" else p.Sy) * b
    db, ds = bc["kb"] * P * L ** 3 / D, bc["ks"] * P * L / S
    M, V = bc["mFac"] * P * L, bc["vFac"] * P
    sT, sB = M / (p.d * p.t1 * b), M / (p.d * p.t2 * b)
    tau = V / (p.d * b)
    ll = local_limits(s, p, direction)
    Fs = p.FsX if direction == "x" else p.FsY
    point = case_id in ("ss-center", "ff-center", "4pt-quarter", "cant-tip")
    pad_load = P / 2 if case_id == "4pt-quarter" else P
    checks = [
        ("Top face (compression) strength", face_strength(p.topL, direction, "c"), sT, "MPa"),
        ("Bottom face (tension) strength", face_strength(p.botL, direction, "t"), sB, "MPa"),
        ("Core shear", Fs, tau, "MPa"),
        (f"Face wrinkling (top, Q = {s.wrinkleQ})", ll["wrinkling1"], sT, "MPa"),
    ]
    if ll["dimpling1"]:
        checks.append(("Intracell dimpling (top)", ll["dimpling1"], sT, "MPa"))
    checks.append(("Shear crimping", ll["crimpingStress"], sT, "MPa"))
    if point:
        checks.append((f"Local indentation / core crush under {pad:g} mm pad", s.core["FcU"] * b * (pad + 2 * p.t1), pad_load, "N"))
    ch = [dict(name=n, capacity=cap, demand=dem, unit=u, SF=(cap / dem if dem > 0 else math.inf)) for n, cap, dem, u in checks]
    gov = min(ch, key=lambda c: c["SF"])
    return dict(delta=db + ds, delta_bend=db, delta_shear=ds, stiffness=P / (db + ds), M=M, V=V, sigma_top=sT, sigma_bot=sB,
                tau_core=tau, checks=ch, fail_load=P * gov["SF"], governing=gov["name"], D=D, S=S)


def two_span(L1, k1, L2, k2):
    """ASTM D7250: from two (span, stiffness P/δ) pairs in 3-pt bend get D (N·mm²) and U (N) for the specimen width.
    1/k = L³/(48 D) + L/(4 U)."""
    a = np.array([[L1 ** 3 / 48, L1 / 4], [L2 ** 3 / 48, L2 / 4]])
    x, y = np.linalg.solve(a, [1 / k1, 1 / k2])
    return dict(D=1 / x, U=1 / y)


def sandwich_column(D, S, L, K=1.0):
    Pe = math.pi ** 2 * D / (K * L) ** 2
    return dict(Pe=Pe, Pcr=Pe / (1 + Pe / S), shear_reduction=1 / (1 + Pe / S))
