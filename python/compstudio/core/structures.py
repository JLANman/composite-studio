"""Beams, tubes, notches and joints built on top of CLT."""
from __future__ import annotations

import math

import numpy as np

from .clt import Lamina, Laminate, LoadCase, Qbar, Qmat, build_laminate, eng_constants, solve_response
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
def _tube_N(R, phi_deg, p, F, T, M, closed_ends):
    """Membrane resultants (Nx, Nθ, Nxθ) [N/mm] of a thin-walled tube at circumferential angle φ (φ = 0: tension side of M)."""
    c = math.cos(math.radians(phi_deg))
    Nx = F / (2 * math.pi * R) + (p * R / 2 if closed_ends else 0) + M * c / (math.pi * R * R)
    return (Nx, p * R, T / (2 * math.pi * R * R))


def tube_analysis(L: Laminate, R, length, p=0.0, F=0.0, T=0.0, M=0.0, dT=0.0, closed_ends=True, crit="tsaiWu", K=1.0):
    """Thin-walled laminated tube: membrane resultants scanned around the circumference (first-ply SF), local shell
    buckling (NASA SP-8007: axial, bending, torsion, external pressure), and Euler column buckling of the whole tube
    under the axial force F (effective length K·length).

    p > 0 is internal pressure, p < 0 external pressure."""
    if R <= 0 or length <= 0:
        raise ValueError("Radius and length must be > 0 mm")
    stations = []
    for phi in range(0, 360, 10):
        r = first_ply_failure(L, LoadCase(N=_tube_N(R, phi, p, F, T, M, closed_ends), dT=dT), crit, residual_as_prestress=True)
        stations.append(dict(phi=phi, SF=r.SF, ply=r.governing.index if r.governing else -1, mode=r.governing.mode if r.governing else "-"))
    worst = min(stations, key=lambda s: s["SF"])
    t = L.h
    e = eng_constants(L)
    A, D = L.A, L.D
    # ---- local shell buckling, SP-8007 (smeared orthotropic wall, empirical knock-downs)
    ph = math.sqrt(R / t) / 16
    gA, gB, gT, gP = 1 - 0.901 * (1 - math.exp(-ph)), 1 - 0.731 * (1 - math.exp(-ph)), 0.67, 0.56
    Ncl = 2 / R * math.sqrt(math.sqrt(D[0, 0] * D[1, 1]) * (A[0, 0] * A[1, 1] - A[0, 1] ** 2) / math.sqrt(A[0, 0] * A[1, 1]))
    tau_cr = 0.747 * gT * math.sqrt(e["Ex"] * e["Ey"]) * (t / R) ** 1.25 * math.sqrt(R / length)
    Tcr = tau_cr * t * 2 * math.pi * R * R
    # external (lateral) pressure: moderate length (Windenburg–Trilling, orthotropic) or a long tube (ring, n = 2)
    nu_f = max(1 - e["nuxy"] * e["nuyx"], 0.05)
    p_mod = 0.86 * (e["Ey"] ** 3 * e["Ex"]) ** 0.25 * t ** 2.5 / (nu_f ** 0.75 * length * R ** 1.5)
    p_long = 3 * D[1, 1] / R ** 3
    pcr = gP * max(p_mod, p_long)
    Nax = max(0.0, -(F / (2 * math.pi * R) + (p * R / 2 if closed_ends else 0)))
    Nb = abs(M) / (math.pi * R * R)
    p_ext = max(0.0, -p)
    Ra, Rb, Rt, Rp = Nax / (gA * Ncl), Nb / (gB * Ncl), abs(T) / Tcr, p_ext / pcr
    buck = dict(axialNcr=gA * Ncl, bendNcr=gB * Ncl, gammaA=gA, gammaB=gB, gammaP=gP, PcrAxial=gA * Ncl * 2 * math.pi * R,
                McrBend=gB * Ncl * math.pi * R * R, Tcr=Tcr, pcr=pcr, Ra=Ra, Rb=Rb, Rt=Rt, Rp=Rp,
                interaction=Ra + Rb + Rt ** 2 + Rp)
    # ---- Euler column buckling of the tube (thin-walled section, axial wall modulus)
    EI = e["Ex"] * math.pi * R ** 3 * t
    P_E = math.pi ** 2 * EI / (K * length) ** 2
    P_comp = max(0.0, -F)
    column = dict(EI=EI, K=K, PE=P_E, Pcomp=P_comp, SF=P_E / P_comp if P_comp > 0 else math.inf)
    warn = []
    if R / t < 10:
        warn.append(f"R/t = {R / t:.1f} < 10: the wall is not thin, so thin-walled tube theory is inaccurate")
    if worst["SF"] < 1:
        warn.append("First-ply failure (SF < 1)")
    if buck["interaction"] >= 1:
        warn.append("Local shell buckling (interaction ≥ 1)")
    if column["SF"] < 1:
        warn.append("Column (Euler) buckling (SF < 1)")
    return dict(stations=stations, worst=worst, buckling=buck, column=column, warnings=warn, t=t,
                mass_per_m=L.areal_mass * 2 * math.pi * R / 1000)


def tube_field(L: Laminate, R, length, p=0.0, F=0.0, T=0.0, M=0.0, dT=0.0, closed_ends=True, crit="tsaiWu", n_phi=73, n_x=31):
    """Fields of a thin-walled tube on its (x, φ) surface for the 3D and unfolded views.

    The tube is clamped at x = 0 and loaded at x = length (constant F, T, M along it). Returns the grids x [mm] and
    φ [deg] and per point: SF (first ply) and SF_ply [n_ply, n_φ] of each ply, mid-surface strains ex, eth, gxth and at
    the mid-thickness of each ply ex_ply, eth_ply, gxth_ply (differ only with wall curvature, e.g. unsymmetric walls), ply stresses s1/s2/t12 [n_ply, ...] at mid-ply
    (incl. thermal residual stress), and the displacements ux (axial), uth (circumferential, twist), w (radial),
    v (beam deflection of the axis in y) and the global vector (uX, uY, uZ) with its magnitude umag [mm]."""
    phi = np.linspace(0.0, 360.0, n_phi)
    x = np.linspace(0.0, float(length), n_x)
    n_ply = len(L.plies)
    SF = np.empty(n_phi); gov = np.empty(n_phi, dtype=int)
    eps = np.empty((n_phi, 3)); s12 = np.full((n_ply, n_phi, 3), np.nan)
    sf_ply = np.full((n_ply, n_phi), np.nan); e_ply = np.full((n_ply, n_phi, 3), np.nan)
    for j, ph in enumerate(phi):
        lc = LoadCase(N=_tube_N(R, ph, p, F, T, M, closed_ends), dT=dT)
        r = first_ply_failure(L, lc, crit, residual_as_prestress=True)
        SF[j] = r.SF; gov[j] = r.governing.index if r.governing else -1
        for pf in r.plies:
            sf_ply[pf.index, j] = pf.SF
        resp = solve_response(L, lc)
        eps[j] = resp.eps0
        for pr in resp.plies:
            s12[pr.index, j] = pr.stress12[1]
            e_ply[pr.index, j] = pr.strainG[1]
    th = np.radians(phi)
    # beam curvature from the strain difference across the section (tension at φ = 0, i.e. +y)
    i0, i180 = 0, int(np.argmin(np.abs(phi - 180)))
    kappa = (eps[i0, 0] - eps[i180, 0]) / (2 * R)
    X = x[:, None]
    ux = X * eps[None, :, 0]
    uth = X * eps[None, :, 2]
    w = np.broadcast_to(R * eps[None, :, 1], ux.shape)
    v = np.broadcast_to(-kappa * X ** 2 / 2, ux.shape)
    uY = w * np.cos(th)[None, :] - uth * np.sin(th)[None, :] + v
    uZ = w * np.sin(th)[None, :] + uth * np.cos(th)[None, :]
    umag = np.sqrt(ux ** 2 + uY ** 2 + uZ ** 2)
    return dict(x=x, phi=phi, SF=SF, gov=gov, ex=eps[:, 0], eth=eps[:, 1], gxth=eps[:, 2], SF_ply=sf_ply,
                ex_ply=e_ply[:, :, 0], eth_ply=e_ply[:, :, 1], gxth_ply=e_ply[:, :, 2],
                s1=s12[:, :, 0], s2=s12[:, :, 1], t12=s12[:, :, 2], kappa=kappa,
                ux=ux, uth=uth, w=np.array(w), v=np.array(v), uX=ux, uY=uY, uZ=uZ, umag=umag)


# ---------------- open hole ----------------
def open_hole_kt(A):
    a = np.linalg.inv(A)
    Ex, Ey, Gxy, nuxy = 1 / a[0, 0], 1 / a[1, 1], 1 / a[2, 2], -a[0, 1] / a[0, 0]
    return 1 + math.sqrt(2 * (math.sqrt(Ex / Ey) - nuxy) + Ex / Gxy)


def fwc(D, W):
    r = D / W
    return (2 + (1 - r) ** 3) / (3 * (1 - r))


def skin_thickness(L: Laminate) -> float:
    """Load-bearing thickness: all plies except core layers (= h for a solid laminate)."""
    return sum(p.lam.t for p in L.plies if not p.lam.is_core)


def has_core(L: Laminate) -> bool:
    return any(p.lam.is_core for p in L.plies)


def face_thicknesses(L: Laminate) -> tuple[float, float]:
    """(top, bottom) skin thickness of a sandwich: the plies above the first core layer and below the last one."""
    cores = [i for i, p in enumerate(L.plies) if p.lam.is_core]
    if not cores:
        return L.h, 0.0
    return (sum(p.lam.t for p in L.plies[:cores[0]]), sum(p.lam.t for p in L.plies[cores[-1] + 1:]))


def open_hole(L: Laminate, D, W, d0, a0, crit="maxStress"):
    """Lekhnitskii Kt, Whitney-Nuismer point/average stress criteria, isotropic finite-width correction.
    Stresses are over the skin (non-core) thickness; a sandwich's core only adds its small in-plane stiffness to A."""
    Kt = open_hole_kt(L.A)
    corr = fwc(D, W) if W > 0 else 1.0
    R = D / 2
    ts = skin_thickness(L)
    s0 = first_ply_failure(L, LoadCase(N=(1, 0, 0)), crit, residual_as_prestress=False).SF / ts
    x1, x2 = R / (R + d0), R / (R + a0)
    psc = 2 / (2 + x1 ** 2 + 3 * x1 ** 4 - (Kt - 3) * (5 * x1 ** 6 - 7 * x1 ** 8))
    asc = 2 * (1 - x2) / (2 - x2 ** 2 - x2 ** 4 + (Kt - 3) * (x2 ** 6 - x2 ** 8))
    xs = R + np.linspace(0, 4 * R, 60)
    q = R / xs
    prof = corr * (2 + q ** 2 + 3 * q ** 4 - (Kt - 3) * (5 * q ** 6 - 7 * q ** 8)) / 2
    return dict(KtInf=Kt, Kt=Kt * corr, sigma0=s0, sigmaPSC=psc * s0 / corr, sigmaASC=asc * s0 / corr,
                retPSC=psc / corr, retASC=asc / corr, x=xs, ratio=prof, NxPSC=psc * s0 * ts / corr, t_skin=ts)


# ---------------- bolted joint ----------------
FASTENERS = {"ti64": ("Ti-6Al-4V", 110000, 572), "a286": ("A-286", 201000, 655), "174ph": ("17-4PH H1025", 197000, 703),
             "7075": ("7075-T6", 71700, 331), "2024": ("2024-T3", 72400, 283), "129": ("Steel 12.9 (ISO 898)", 205000, 730)}


def _plate_ext(pl, both_faces_loaded=False):
    """(membrane stiffness E·t per width [N/mm], bearing thickness, skin thickness, total thickness [mm]) of a plate.

    Sandwich: the bolt bears on the skins only, and only on the skin a mating plate presses against: both skins when
    the sandwich is the middle plate of a double lap (straps on both faces), otherwise the one next to the mating
    plate. The far skin gets load only through bolt bending across the unsupported core, so the thinner skin is used
    (conservative, the side is not specified). The total thickness sets the bolt bending in Huth's flexibility."""
    if pl.get("L") is not None:
        L = pl["L"]
        ts = skin_thickness(L)
        if has_core(L) and not both_faces_loaded:
            tb = min(face_thicknesses(L))
        else:
            tb = ts
        return 1 / L.abd[0, 0], tb, ts, L.h
    t = pl.get("t", 3)
    return pl.get("E", 70000) * t, t, t, t


def bolted_joint(plate1: dict, plate2: dict, double_lap, rows, cols, e, pitch, side, row_pitch, d, fastener, F, ke, kcs, crit="maxStress"):
    """Bolted lap joint: Huth fastener flexibility + 1-D spring chain load sharing; bearing, net-section, shear-out,
    fastener shear margins. plate dict: L (Laminate) or t/E (metal), Fbr (bearing allowable), composite (bool).
    F = line load across joint width (N/mm)."""
    _n, Ef, Fsu = FASTENERS[fastener]
    A1, t1, ts1, h1 = _plate_ext(plate1, both_faces_loaded=bool(double_lap))  # plate 1 = middle plate of a double lap
    A2, t2, ts2, h2 = _plate_ext(plate2)
    W = 2 * side + (rows - 1) * row_pitch
    w = W / rows
    Ftot = F * W
    Frow = Ftot / rows
    ns = 2 if double_lap else 1
    comp = plate1.get("composite") or plate2.get("composite")
    a, b = (2 / 3, 4.2) if comp else (2 / 3, 3.0)
    C = ((h1 + h2) / (2 * d)) ** a * (b / ns) * (1 / A1 + 1 / (ns * A2) + 1 / (2 * t1 * Ef) + 1 / (2 * ns * t2 * Ef))
    kb = 1 / C
    k1, k2 = A1 * w / pitch, A2 * w * ns / pitch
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

    def check(pl, t, ts, idx, bypass, is1):
        """t: bearing (loaded skin) thickness; ts: all skins (net section, carries the by-pass load too)."""
        P = loads[idx]
        sbr = P / (d * t)
        MSbr = pl["Fbr"] * ke * (kcs if is1 else 1) / sbr - 1
        Ftu = pl["Fbr"] / 1.5
        Fs = Ftu * 0.6
        if pl.get("L") is not None:
            Lm = pl["L"]
            Ftu = first_ply_failure(Lm, LoadCase(N=(1, 0, 0)), crit, residual_as_prestress=False).SF / ts
            Fs = first_ply_failure(Lm, LoadCase(N=(0, 0, 1)), crit, residual_as_prestress=False).SF / ts
        sNet = (bypass * w + P) / ((w - d) * ts)
        tso = P / (2 * e * t)
        return dict(P=P, sbr=sbr, MSbr=MSbr, sNet=sNet, MSnet=Ftu / sNet - 1, tso=tso, MSso=Fs / tso - 1, Ftu=Ftu, Fsu=Fs)

    c1 = check(plate1, t1, ts1, 0, (Frow - loads[0]) / w, True)
    c2 = check(plate2, t2, ts2, nc - 1, (Frow - loads[-1]) / w, False)
    c1["t_bear"], c2["t_bear"] = t1, t2
    tauB = max(loads) / (ns * math.pi * d ** 2 / 4)
    MSb = Fsu / tauB - 1
    warn = []
    if e / d < 3: warn.append("Edge distance e/D < 3")
    if pitch / d < 4 and nc > 1: warn.append("Pitch S/D < 4")
    if side / d < 2.5: warn.append("Side distance < 2.5 D")
    if ts1 / d > 1 / 3 or ts2 / d > 1 / 3: warn.append("t/D > 1/3 — bolt bending may reduce bearing strength")
    if any(pl.get("L") is not None and has_core(pl["L"]) for pl in (plate1, plate2)):
        warn.append("Bolt through a sandwich core: the core cannot take bearing or clamp-up — pot it or use an insert "
                    "(Inserts & hard-points). Bearing and shear-out use the skin next to the mating plate (the thinner "
                    "one; both for the middle plate of a double lap), net section both skins")
    margins = [("Plate 1 bearing", c1["MSbr"]), ("Plate 1 net-section", c1["MSnet"]), ("Plate 1 shear-out", c1["MSso"]),
               ("Plate 2 bearing", c2["MSbr"]), ("Plate 2 net-section", c2["MSnet"]), ("Plate 2 shear-out", c2["MSso"]),
               ("Fastener shear", MSb)]
    gov = min(margins, key=lambda m: m[1])
    return dict(W=W, w=w, Ftot=Ftot, Frow=Frow, C=C, kb=kb, loads=loads, plate1=c1, plate2=c2, tauB=tauB, margins=margins,
                governing=gov, warnings=warn)


# ---------------- bonded joint ----------------
def bonded_joint(L: Laminate, kind, Ga, Ea, ta, l, b, P, tau_allow, peel_allow):
    """Single-lap (Goland-Reissner) and balanced double-lap (Volkersen) adhesive shear & peel, identical adherends.

    Written with the adherend's membrane stiffness A = 1/a11 and bending stiffness D = 1/d11 (per width) and its
    thickness h, so laminates whose plies differ through the thickness get their real bending stiffness; for a
    homogeneous adherend A = E·t, D = E·t³/12 and the classic formulas result. Adherends with a core are refused."""
    if has_core(L):
        raise ValueError("Bonded joint: the adherend has a core. A lap bonded to one skin of a sandwich needs a model with "
                         "the load path through the core (not included); pick “Sandwich panel — skins only” for a joint "
                         "where the core is ramped down and the skins are bonded together, or a solid laminate.")
    e = eng_constants(L)
    A, Db, h, nu = 1 / L.abd[0, 0], 1 / L.abd[3, 3], L.h, e["nuxyf"]
    Dp = Db / (1 - nu * nu)  # plate (cylindrical) bending stiffness
    if kind == "double":
        tl = P / (2 * b * l)
        om = math.sqrt(Ga / ta * (1 / A + 2 / (2 * A))) * l
        tmax = tl * (om / 2) / math.tanh(om / 2)
        x = np.linspace(-l / 2, l / 2, 41)
        tau = tl * (om / 2) * np.cosh(om * x / l) / math.sinh(om / 2)
        return dict(tau_avg=tl, tau_max=tmax, peel_max=0.0, k=0.0, SFshear=tau_allow / tmax, SFpeel=math.inf, x=x, tau=tau,
                    method="Volkersen (balanced double lap, shear-lag; peel neglected)")
    c = l / 2
    u = math.sqrt(P / (b * Dp)) / (2 * math.sqrt(2))
    k = 1 / (1 + 2 * math.sqrt(2) * math.tanh(u * c))
    # shear lag: membrane (2/A) and bending (h²/2D) compliance of the two adherends at the bond line (8/Et if homogeneous)
    cm, cb = 2 / A, h * h / (2 * Db)
    om = math.sqrt(Ga / ta * (cm + cb))  # 1/mm
    mfr = cm / (cm + cb)  # membrane share (1/4 for a homogeneous adherend)
    bc = om * c
    tmax = P / (2 * b * c) * (bc * (mfr + (1 - mfr) * k) / math.tanh(bc) + (1 - mfr) * (1 - k))
    lam = c * (Ea / (2 * ta * Db)) ** 0.25
    kp = k * c * math.sqrt(P / (4 * b * Dp))
    den = math.sinh(2 * lam) + math.sin(2 * lam)
    peel = P * h / (b * c * c) * (lam * lam * k / 2 * (math.sinh(2 * lam) - math.sin(2 * lam)) / den
                                  + lam * kp * (math.cosh(2 * lam) + math.cos(2 * lam)) / den)
    x = np.linspace(-c, c, 41)
    tau = P / (2 * b * c) * (bc * (mfr + (1 - mfr) * k) * np.cosh(om * x) / math.sinh(bc) + (1 - mfr) * (1 - k))
    return dict(tau_avg=P / (b * l), tau_max=tmax, peel_max=peel, k=k, SFshear=tau_allow / tmax, SFpeel=peel_allow / peel,
                x=x, tau=tau, method="Goland-Reissner (single lap)")
