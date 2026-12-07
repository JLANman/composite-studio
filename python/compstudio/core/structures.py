"""Beams, tubes, notches and joints built on top of CLT."""
from __future__ import annotations

import math

import numpy as np

from .clt import Lamina, Laminate, LoadCase, Qbar, Qmat, build_laminate, eng_constants
from .failure import first_ply_failure
from .sandwich import BEAM_CASE


# ---------------- design charts ----------------
def polar_stiffness(layers, step=5):
    out = []
    for th in range(0, 361, step):
        e = eng_constants(build_laminate([(l, a - th) for l, a in layers]))
        out.append(dict(theta=th, Ex=e["Ex"], Gxy=e["Gxy"], nuxy=e["nuxy"], Exf=e["Exf"]))
    return out


def carpet(lam: Lamina, prop="Ex", step=10):
    """Homogenised [0_p0 / ±45_p45 / 90_p90] moduli from ply percentages. Returns {p0: [(p45, value)]}."""
    Q = Qmat(lam)
    Q0, Q45, Qm45, Q90 = Qbar(Q, 0), Qbar(Q, 45), Qbar(Q, -45), Qbar(Q, 90)
    lines = {}
    for p0 in range(0, 101, step):
        pts = []
        for p45 in range(0, 101 - p0, step):
            p90 = 100 - p0 - p45
            A = (p0 * Q0 + p45 / 2 * (Q45 + Qm45) + p90 * Q90) / 100
            a = np.linalg.inv(A)
            v = {"Ex": 1 / a[0, 0], "Ey": 1 / a[1, 1], "Gxy": 1 / a[2, 2], "nuxy": -a[0, 1] / a[0, 0]}[prop]
            pts.append((p45, v))
        lines[p0] = pts
    return lines


# ---------------- laminate (solid) beam ----------------
BEAM_FREQ = {"ss": ("Simply supported", math.pi), "cf": ("Cantilever", 1.8751), "cc": ("Clamped-clamped", 4.7300),
             "cs": ("Clamped-pinned", 3.9266), "ff": ("Free-free", 4.7300)}
COLUMN_K = {"pp": ("Pinned-pinned", 1.0), "cf": ("Fixed-free", 2.0), "cc": ("Fixed-fixed", 0.5), "cp": ("Fixed-pinned", 0.699)}


def laminate_beam(L: Laminate, b, span, P, case_id="ss-center", wide=False, support_freq="ss", K=1.0):
    """Laminate strip beam of width b bending about y. EI = b/d11 (narrow) or b·D11 (wide). GA = b·As55."""
    bc = BEAM_CASE[case_id]
    EI = b * L.D[0, 0] if wide else b / L.abd[3, 3]
    GA = b * L.As[1, 1]
    db, ds = bc["kb"] * P * span ** 3 / EI, bc["ks"] * P * span / GA
    M = bc["mFac"] * P * span
    fpf = first_ply_failure(L, LoadCase(M=(M / b, 0, 0)), "maxStress", residual_as_prestress=False)
    Pe = math.pi ** 2 * EI / (K * span) ** 2
    mass = L.I0 * b
    lam1 = BEAM_FREQ[support_freq][1]
    f1 = lam1 ** 2 / (2 * math.pi * span ** 2) * math.sqrt(EI / mass)
    return dict(EI=EI, GA=GA, delta_bend=db, delta_shear=ds, delta=db + ds, M=M, SF=fpf.SF, fpf=fpf, Pe=Pe, Pcr=Pe / (1 + Pe / GA), f1=f1)


# ---------------- thin-walled tube ----------------
def tube_analysis(L: Laminate, R, length, p=0.0, F=0.0, T=0.0, M=0.0, dT=0.0, closed_ends=True, crit="tsaiWu"):
    """Thin-walled laminated tube, membrane resultants scanned around the circumference + SP-8007 buckling."""
    stations = []
    for phi in range(0, 360, 10):
        c = math.cos(math.radians(phi))
        Nx = F / (2 * math.pi * R) + (p * R / 2 if closed_ends else 0) + M * c / (math.pi * R * R)
        r = first_ply_failure(L, LoadCase(N=(Nx, p * R, T / (2 * math.pi * R * R)), dT=dT), crit, residual_as_prestress=True)
        stations.append(dict(phi=phi, SF=r.SF, ply=r.governing.index if r.governing else -1, mode=r.governing.mode if r.governing else "-"))
    worst = min(stations, key=lambda s: s["SF"])
    t = L.h
    ph = math.sqrt(R / t) / 16
    gA, gB, gT = 1 - 0.901 * (1 - math.exp(-ph)), 1 - 0.731 * (1 - math.exp(-ph)), 0.67
    A, D = L.A, L.D
    Ncl = 2 / R * math.sqrt(math.sqrt(D[0, 0] * D[1, 1]) * (A[0, 0] * A[1, 1] - A[0, 1] ** 2) / math.sqrt(A[0, 0] * A[1, 1]))
    e = eng_constants(L)
    tau_cr = 0.747 * gT * math.sqrt(e["Ex"] * e["Ey"]) * (t / R) ** 1.25 * math.sqrt(R / length)
    Nax = max(0.0, -(F / (2 * math.pi * R) + (p * R / 2 if closed_ends else 0)))
    Nb = abs(M) / (math.pi * R * R)
    Tcr = tau_cr * t * 2 * math.pi * R * R
    buck = dict(axialNcr=gA * Ncl, bendNcr=gB * Ncl, gammaA=gA, gammaB=gB, PcrAxial=gA * Ncl * 2 * math.pi * R,
                McrBend=gB * Ncl * math.pi * R * R, Tcr=Tcr,
                interaction=Nax / (gA * Ncl) + Nb / (gB * Ncl) + (abs(T) / Tcr) ** 2)
    return dict(stations=stations, worst=worst, buckling=buck, mass_per_m=L.areal_mass * 2 * math.pi * R / 1000)


# ---------------- open hole ----------------
def open_hole_kt(A):
    a = np.linalg.inv(A)
    Ex, Ey, Gxy, nuxy = 1 / a[0, 0], 1 / a[1, 1], 1 / a[2, 2], -a[0, 1] / a[0, 0]
    return 1 + math.sqrt(2 * (math.sqrt(Ex / Ey) - nuxy) + Ex / Gxy)


def fwc(D, W):
    r = D / W
    return (2 + (1 - r) ** 3) / (3 * (1 - r))


def open_hole(L: Laminate, D, W, d0, a0, crit="maxStress"):
    """Lekhnitskii Kt, Whitney-Nuismer point/average stress criteria, isotropic finite-width correction."""
    Kt = open_hole_kt(L.A)
    corr = fwc(D, W) if W > 0 else 1.0
    R = D / 2
    s0 = first_ply_failure(L, LoadCase(N=(1, 0, 0)), crit, residual_as_prestress=False).SF / L.h
    x1, x2 = R / (R + d0), R / (R + a0)
    psc = 2 / (2 + x1 ** 2 + 3 * x1 ** 4 - (Kt - 3) * (5 * x1 ** 6 - 7 * x1 ** 8))
    asc = 2 * (1 - x2) / (2 - x2 ** 2 - x2 ** 4 + (Kt - 3) * (x2 ** 6 - x2 ** 8))
    xs = R + np.linspace(0, 4 * R, 60)
    q = R / xs
    prof = corr * (2 + q ** 2 + 3 * q ** 4 - (Kt - 3) * (5 * q ** 6 - 7 * q ** 8)) / 2
    return dict(KtInf=Kt, Kt=Kt * corr, sigma0=s0, sigmaPSC=psc * s0 / corr, sigmaASC=asc * s0 / corr,
                retPSC=psc / corr, retASC=asc / corr, x=xs, ratio=prof, NxPSC=psc * s0 * L.h / corr)


# ---------------- bolted joint ----------------
FASTENERS = {"ti64": ("Ti-6Al-4V", 110000, 572), "a286": ("A-286", 201000, 655), "174ph": ("17-4PH H1025", 197000, 703),
             "7075": ("7075-T6", 71700, 331), "2024": ("2024-T3", 72400, 283), "129": ("Steel 12.9 (ISO 898)", 205000, 730)}


def _plate_ext(pl):
    if pl.get("L") is not None:
        return eng_constants(pl["L"])["Ex"], pl["L"].h
    return pl.get("E", 70000), pl.get("t", 3)


def bolted_joint(plate1: dict, plate2: dict, double_lap, rows, cols, e, pitch, side, row_pitch, d, fastener, F, ke, kcs, crit="maxStress"):
    """Bolted lap joint: Huth fastener flexibility + 1-D spring chain load sharing; bearing, net-section, shear-out,
    fastener shear margins. plate dict: L (Laminate) or t/E (metal), Fbr (bearing allowable), composite (bool).
    F = line load across joint width (N/mm)."""
    _n, Ef, Fsu = FASTENERS[fastener]
    E1, t1 = _plate_ext(plate1)
    E2, t2 = _plate_ext(plate2)
    W = 2 * side + (rows - 1) * row_pitch
    w = W / rows
    Ftot = F * W
    Frow = Ftot / rows
    ns = 2 if double_lap else 1
    comp = plate1.get("composite") or plate2.get("composite")
    a, b = (2 / 3, 4.2) if comp else (2 / 3, 3.0)
    C = ((t1 + t2) / (2 * d)) ** a * (b / ns) * (1 / (t1 * E1) + 1 / (ns * t2 * E2) + 1 / (2 * t1 * Ef) + 1 / (2 * ns * t2 * Ef))
    kb = 1 / C
    k1, k2 = E1 * t1 * w / pitch, E2 * t2 * w * ns / pitch
    nc = cols
    K = np.zeros((2 * nc, 2 * nc)); rhs = np.zeros(2 * nc)

    def add(i, j, k):
        K[i, i] += k; K[j, j] += k; K[i, j] -= k; K[j, i] -= k

    for i in range(nc):
        add(i, nc + i, kb)
    for i in range(nc - 1):
        add(i, i + 1, k1); add(nc + i, nc + i + 1, k2)
    K[-1, -1] += k2
    rhs[0] = Frow
    u = np.linalg.solve(K, rhs)
    loads = [kb * (u[i] - u[nc + i]) for i in range(nc)]

    def check(pl, t, idx, bypass, is1):
        P = loads[idx]
        sbr = P / (d * t)
        MSbr = pl["Fbr"] * ke * (kcs if is1 else 1) / sbr - 1
        Ftu = pl["Fbr"] / 1.5
        Fs = Ftu * 0.6
        if pl.get("L") is not None:
            Lm = pl["L"]
            Ftu = first_ply_failure(Lm, LoadCase(N=(1, 0, 0)), crit, residual_as_prestress=False).SF / Lm.h
            Fs = first_ply_failure(Lm, LoadCase(N=(0, 0, 1)), crit, residual_as_prestress=False).SF / Lm.h
        sNet = (bypass * w + P) / ((w - d) * t)
        tso = P / (2 * e * t)
        return dict(P=P, sbr=sbr, MSbr=MSbr, sNet=sNet, MSnet=Ftu / sNet - 1, tso=tso, MSso=Fs / tso - 1, Ftu=Ftu, Fsu=Fs)

    c1 = check(plate1, t1, 0, (Frow - loads[0]) / w, True)
    c2 = check(plate2, t2, nc - 1, (Frow - loads[-1]) / w, False)
    tauB = max(loads) / (ns * math.pi * d ** 2 / 4)
    MSb = Fsu / tauB - 1
    warn = []
    if e / d < 3: warn.append("Edge distance e/D < 3")
    if pitch / d < 4 and nc > 1: warn.append("Pitch S/D < 4")
    if side / d < 2.5: warn.append("Side distance < 2.5 D")
    if t1 / d > 1 / 3 or t2 / d > 1 / 3: warn.append("t/D > 1/3 — bolt bending may reduce bearing strength")
    margins = [("Plate 1 bearing", c1["MSbr"]), ("Plate 1 net-section", c1["MSnet"]), ("Plate 1 shear-out", c1["MSso"]),
               ("Plate 2 bearing", c2["MSbr"]), ("Plate 2 net-section", c2["MSnet"]), ("Plate 2 shear-out", c2["MSso"]),
               ("Fastener shear", MSb)]
    gov = min(margins, key=lambda m: m[1])
    return dict(W=W, w=w, Ftot=Ftot, Frow=Frow, C=C, kb=kb, loads=loads, plate1=c1, plate2=c2, tauB=tauB, margins=margins,
                governing=gov, warnings=warn)


# ---------------- bonded joint ----------------
def bonded_joint(L: Laminate, kind, Ga, Ea, ta, l, b, P, tau_allow, peel_allow):
    """Single-lap (Goland-Reissner) and balanced double-lap (Volkersen) adhesive shear & peel, identical adherends."""
    e = eng_constants(L)
    E, t, nu = e["Ex"], L.h, e["nuxy"]
    if kind == "double":
        tl = P / (2 * b * l)
        om = math.sqrt(Ga / ta * (1 / (E * t) + 2 / (E * 2 * t))) * l
        tmax = tl * (om / 2) / math.tanh(om / 2)
        x = np.linspace(-l / 2, l / 2, 41)
        tau = tl * (om / 2) * np.cosh(om * x / l) / math.sinh(om / 2)
        return dict(tau_avg=tl, tau_max=tmax, peel_max=0.0, k=0.0, SFshear=tau_allow / tmax, SFpeel=math.inf, x=x, tau=tau,
                    method="Volkersen (balanced double lap, shear-lag; peel neglected)")
    c = l / 2
    sbar = P / (b * t)
    u = math.sqrt(3 * (1 - nu * nu) / 2) / t * math.sqrt(sbar / E)
    k = 1 / (1 + 2 * math.sqrt(2) * math.tanh(u * c))
    beta = math.sqrt(8 * Ga * t / (E * ta))
    bc = beta * c / t
    tmax = sbar * t / (8 * c) * (bc * (1 + 3 * k) / math.tanh(bc) + 3 * (1 - k))
    lam = c / t * (6 * Ea * t / (E * ta)) ** 0.25
    kp = k * c / t * math.sqrt(3 * (1 - nu * nu) * sbar / E)
    den = math.sinh(2 * lam) + math.sin(2 * lam)
    peel = sbar * (t / c) ** 2 * (lam * lam * k / 2 * (math.sinh(2 * lam) - math.sin(2 * lam)) / den
                                  + lam * kp * (math.cosh(2 * lam) + math.cos(2 * lam)) / den)
    x = np.linspace(-c, c, 41)
    tau = sbar * t / (8 * c) * (bc * (1 + 3 * k) * np.cosh(beta * x / t) / math.sinh(bc) + 3 * (1 - k))
    return dict(tau_avg=P / (b * l), tau_max=tmax, peel_max=peel, k=k, SFshear=tau_allow / tmax, SFpeel=peel_allow / peel,
                x=x, tau=tau, method="Goland-Reissner (single lap)")
