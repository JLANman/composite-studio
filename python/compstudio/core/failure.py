"""Ply failure criteria (plane stress, material axes) and laminate-level failure tools.

All criteria are vectorised: stresses are arrays of shape (..., 3) = (σ1, σ2, τ12).
Each criterion returns an *effort* f with f = 1 at failure and an integer mode code.
"""
from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from .clt import Lamina, Laminate, LoadCase, build_laminate, solve_response, Tsig

CRITERIA = [
    ("maxStress", "Maximum Stress"),
    ("maxStrain", "Maximum Strain"),
    ("tsaiHill", "Tsai-Hill"),
    ("tsaiWu", "Tsai-Wu"),
    ("hashin", "Hashin (1980)"),
    ("puck", "Puck (2D action plane)"),
    ("cuntze", "Cuntze FMC"),
    ("sun", "Sun (friction-enhanced)"),
]

MODES = ["-", "FT", "FC", "MT", "MC", "S", "IFF-A", "IFF-B", "IFF-C", "mixed"]
MODE_LABEL = {
    "FT": "Fibre tension", "FC": "Fibre compression", "MT": "Matrix tension", "MC": "Matrix compression",
    "S": "In-plane shear", "IFF-A": "IFF mode A (matrix tension)", "IFF-B": "IFF mode B (shear, moderate σ2<0)",
    "IFF-C": "IFF mode C (matrix compression)", "mixed": "Interactive", "-": "—",
}
FT, FC, MT, MC, S_, IA, IB, IC = 1, 2, 3, 4, 5, 6, 7, 8
HOMOGENEOUS = {"maxStress", "maxStrain", "tsaiHill", "tsaiWu", "puck"}


def is_fibre_mode(code) -> bool:
    return code in (FT, FC, "FT", "FC")


@dataclass
class CritOptions:
    F12star: float = -0.5   # Tsai-Wu normalised interaction
    pPlusPar: float = 0.3   # Puck p⊥∥(+)
    pMinusPar: float = 0.25 # Puck p⊥∥(-)
    cuntzeM: float = 2.6    # Cuntze interaction exponent
    cuntzeMu: float = 0.3   # Cuntze friction μ⊥∥
    sunMu: float = 0.3      # Sun friction coefficient


DEFAULT_CRIT = CritOptions()


def _pick(*pairs):
    """pairs of (value array, mode int or array) -> max value and its mode."""
    f = np.zeros_like(np.asarray(pairs[0][0], dtype=float))
    mode = np.zeros(f.shape, dtype=int)
    for v, md in pairs:
        v = np.asarray(v, dtype=float)
        better = v > f
        f = np.where(better, v, f)
        mode = np.where(better, md, mode)
    return f, mode


def _dominant(s1, s2, t, m: Lamina):
    return _pick(
        (np.abs(s1) / np.where(s1 >= 0, m.Xt, m.Xc), np.where(s1 >= 0, FT, FC)),
        (np.abs(s2) / np.where(s2 >= 0, m.Yt, m.Yc), np.where(s2 >= 0, MT, MC)),
        (np.abs(t) / m.S12, S_),
    )[1]


def effort(c: str, s: np.ndarray, m: Lamina, o: CritOptions = DEFAULT_CRIT):
    s = np.asarray(s, dtype=float)
    s1, s2, t = s[..., 0], s[..., 1], s[..., 2]
    X = np.where(s1 >= 0, m.Xt, m.Xc)
    Y = np.where(s2 >= 0, m.Yt, m.Yc)
    S = m.S12
    if c == "maxStress":
        return _pick((np.abs(s1) / X, np.where(s1 >= 0, FT, FC)), (np.abs(s2) / Y, np.where(s2 >= 0, MT, MC)), (np.abs(t) / S, S_))
    if c == "maxStrain":
        e1 = s1 / m.E1 - m.nu12 / m.E1 * s2
        e2 = s2 / m.E2 - m.nu12 / m.E1 * s1
        g = t / m.G12
        return _pick(
            (np.where(e1 >= 0, e1 / (m.Xt / m.E1), -e1 / (m.Xc / m.E1)), np.where(e1 >= 0, FT, FC)),
            (np.where(e2 >= 0, e2 / (m.Yt / m.E2), -e2 / (m.Yc / m.E2)), np.where(e2 >= 0, MT, MC)),
            (np.abs(g) / (S / m.G12), S_),
        )
    if c == "tsaiHill":
        q = (s1 / X) ** 2 - s1 * s2 / X ** 2 + (s2 / Y) ** 2 + (t / S) ** 2
        return np.sqrt(np.maximum(q, 0)), _dominant(s1, s2, t, m)
    if c == "tsaiWu":
        F1, F2 = 1 / m.Xt - 1 / m.Xc, 1 / m.Yt - 1 / m.Yc
        F11, F22, F66 = 1 / (m.Xt * m.Xc), 1 / (m.Yt * m.Yc), 1 / S ** 2
        F12 = o.F12star * np.sqrt(F11 * F22)
        a = F11 * s1 * s1 + F22 * s2 * s2 + F66 * t * t + 2 * F12 * s1 * s2
        b = F1 * s1 + F2 * s2
        with np.errstate(divide="ignore", invalid="ignore"):
            disc = np.sqrt(np.maximum(b * b + 4 * a, 0))
            R = np.where(np.abs(a) < 1e-30, np.where(b > 0, 1 / np.where(b > 0, b, 1), np.inf), (-b + disc) / (2 * np.where(np.abs(a) < 1e-30, 1, a)))
            f = np.where((R > 0) & np.isfinite(R), 1 / np.where(R > 0, R, 1), 0.0)
        return f, _dominant(s1, s2, t, m)
    if c == "hashin":
        fib = np.where(s1 >= 0, np.sqrt((s1 / m.Xt) ** 2 + (t / S) ** 2), -s1 / m.Xc)
        ST = m.S23
        q = (s2 / (2 * ST)) ** 2 + ((m.Yc / (2 * ST)) ** 2 - 1) * (s2 / m.Yc) + (t / S) ** 2
        mat = np.where(s2 >= 0, np.sqrt((s2 / m.Yt) ** 2 + (t / S) ** 2), np.sqrt(np.maximum(q, 0)))
        return _pick((fib, np.where(s1 >= 0, FT, FC)), (mat, np.where(s2 >= 0, MT, MC)))
    if c == "puck":
        ff = np.where(s1 >= 0, s1 / m.Xt, -s1 / m.Xc)
        pPp, pPm = o.pPlusPar, o.pMinusPar
        RA = S / (2 * pPm) * (np.sqrt(1 + 2 * pPm * m.Yc / S) - 1)
        pPPm = pPm * RA / S
        tau21c = S * np.sqrt(1 + 2 * pPPm)
        iffA = np.sqrt((t / S) ** 2 + (1 - pPp * m.Yt / S) ** 2 * (s2 / m.Yt) ** 2) + pPp * s2 / S
        iffB = (np.sqrt(t * t + (pPm * s2) ** 2) + pPm * s2) / S
        with np.errstate(divide="ignore", invalid="ignore"):
            iffC = ((t / (2 * (1 + pPPm) * S)) ** 2 + (s2 / m.Yc) ** 2) * (m.Yc / np.where(s2 < 0, -s2, 1))
            inB = (np.abs(t) < 1e-12) | (np.abs(s2 / np.where(np.abs(t) < 1e-12, 1, t)) <= RA / tau21c)
        iff = np.where(s2 >= 0, iffA, np.where(inB, iffB, iffC))
        imode = np.where(s2 >= 0, IA, np.where(inB, IB, IC))
        return _pick((ff, np.where(s1 >= 0, FT, FC)), (iff, imode))
    if c == "cuntze":
        effs = [
            (np.maximum(s1, 0) / m.Xt, FT), (np.maximum(-s1, 0) / m.Xc, FC),
            (np.maximum(s2, 0) / m.Yt, MT), (np.maximum(-s2, 0) / m.Yc, MC),
            (np.abs(t) / (S - o.cuntzeMu * np.minimum(s2, 0)), S_),
        ]
        f = sum(e ** o.cuntzeM for e, _ in effs) ** (1 / o.cuntzeM)
        return f, _pick(*effs)[1]
    if c == "sun":
        fib = np.where(s1 >= 0, s1 / m.Xt, -s1 / m.Xc)
        mat = np.where(s2 >= 0, np.sqrt((s2 / m.Yt) ** 2 + (t / S) ** 2),
                       np.sqrt((s2 / m.Yc) ** 2 + (t / (S - o.sunMu * np.minimum(s2, 0))) ** 2))
        return _pick((fib, np.where(s1 >= 0, FT, FC)), (mat, np.where(s2 >= 0, MT, MC)))
    raise ValueError(f"Unknown criterion {c}")


def strength_ratio(c: str, mech: np.ndarray, res: np.ndarray | None, m: Lamina, o: CritOptions = DEFAULT_CRIT):
    """Strength ratio R such that effort(res + R*mech) = 1 (vectorised over leading dims).
    Returns (SF, mode) arrays. SF = 0 if the residual stress alone fails the ply, inf if never fails."""
    mech = np.asarray(mech, dtype=float)
    shape = mech.shape[:-1]
    zero_res = res is None or not np.any(res)
    if zero_res and c in HOMOGENEOUS:
        f, mode = effort(c, mech, m, o)
        with np.errstate(divide="ignore"):
            SF = np.where(f > 1e-300, 1 / np.where(f > 1e-300, f, 1), np.inf)
        return SF, np.where(np.isfinite(SF), mode, 0)
    res = np.zeros_like(mech) if res is None else np.broadcast_to(np.asarray(res, dtype=float), mech.shape)
    f0, m0 = effort(c, res, m, o)
    nomech = np.all(np.abs(mech) < 1e-14, axis=-1)
    lo = np.zeros(shape)
    hi = np.ones(shape)
    for _ in range(35):
        f, _m = effort(c, res + hi[..., None] * mech, m, o)
        grow = (f < 1) & (hi < 1e9)
        if not grow.any():
            break
        hi = np.where(grow, hi * 2, hi)
    f_hi, _m = effort(c, res + hi[..., None] * mech, m, o)
    never = (f_hi < 1)
    for _ in range(55):
        mid = 0.5 * (lo + hi)
        f, _m = effort(c, res + mid[..., None] * mech, m, o)
        below = f < 1
        lo = np.where(below, mid, lo)
        hi = np.where(below, hi, mid)
    SF = 0.5 * (lo + hi)
    _f, mode = effort(c, res + SF[..., None] * mech, m, o)
    SF = np.where(never | nomech, np.inf, SF)
    SF = np.where(f0 >= 1, 0.0, SF)
    mode = np.where(f0 >= 1, m0, np.where(np.isfinite(SF), mode, 0))
    return SF, mode


# ---------- laminate first-ply failure ----------
@dataclass
class PlyFailure:
    index: int
    angle: float
    name: str
    SF: float
    mode: str
    where: str

    @property
    def FI(self):
        return 0 if self.SF == np.inf else (np.inf if self.SF == 0 else 1 / self.SF)


@dataclass
class FPF:
    plies: list[PlyFailure]
    governing: PlyFailure | None
    SF: float


WHERE = ("top", "mid", "bot")


def first_ply_failure(L: Laminate, lc: LoadCase, c: str, residual_as_prestress=True, crit=DEFAULT_CRIT, skip=()) -> FPF:
    r = solve_response(L, lc)
    out = []
    for p in r.plies:
        if p.is_core or p.index in skip:
            continue
        lam = L.plies[p.index].lam
        mech = p.mech12 if residual_as_prestress else p.stress12
        res = p.res12 if residual_as_prestress else None
        SF, mode = strength_ratio(c, mech, res, lam, crit)
        k = int(np.argmin(SF))
        out.append(PlyFailure(p.index, p.angle, p.name, float(SF[k]), MODES[int(mode[k])], WHERE[k]))
    gov = min(out, key=lambda x: x.SF) if out else None
    return FPF(out, gov, gov.SF if gov else np.inf)


def laminate_sf_directions(L: Laminate, dirs: np.ndarray, c: str, crit=DEFAULT_CRIT, skip=()):
    """First-ply strength ratio for many load directions at once.

    dirs: (k, 6) array of [Nx, Ny, Nxy, Mx, My, Mxy]. Returns SF (k,), governing ply index (k,), mode code (k,).
    """
    dirs = np.atleast_2d(np.asarray(dirs, dtype=float))
    E = dirs @ L.abd.T
    k = len(dirs)
    best = np.full(k, np.inf)
    ply = np.full(k, -1)
    mode = np.zeros(k, dtype=int)
    for p in L.plies:
        if p.lam.is_core or p.index in skip:
            continue
        zs = np.array([p.zt, (p.zt + p.zb) / 2, p.zb])
        e = E[:, None, :3] + zs[None, :, None] * E[:, None, 3:]
        s12 = e @ p.Qb.T @ Tsig(p.angle).T
        SF, md = strength_ratio(c, s12, None, p.lam, crit)
        j = np.argmin(SF, axis=1)
        sf = SF[np.arange(k), j]
        mdj = md[np.arange(k), j]
        better = sf < best
        best = np.where(better, sf, best)
        ply = np.where(better, p.index, ply)
        mode = np.where(better, mdj, mode)
    return best, ply, mode


# ---------- progressive failure (ply discount) ----------
@dataclass
class PFResult:
    events: list = field(default_factory=list)
    curve: list = field(default_factory=list)  # (load factor, strain along load dir)
    ultimate: float = np.nan
    first_ply: float = np.nan
    reason: str = ""


def progressive_failure(layers: list[tuple[Lamina, float]], lc: LoadCase, c: str, matrixKD=0.01, fibreKD=1e-4,
                        stop_at_fibre=True, crit=DEFAULT_CRIT) -> PFResult:
    """Incremental ply-discount along a proportional mechanical load path (lc = unit load).
    Fibre failure → E1, E2, G12 × fibreKD; matrix/shear → E2, G12 × matrixKD.
    Ultimate = first fibre failure (if stop_at_fibre) or loss of laminate stiffness."""
    cur = [dict(lam=l.copy(), angle=a, fm=False, ff=False) for l, a in layers]
    d = np.concatenate([lc.N, lc.M]).astype(float)
    nrm = np.linalg.norm(d) or 1.0
    res = PFResult(curve=[(0.0, 0.0)], reason="All plies failed")
    last = 0.0
    unit = LoadCase(lc.N, lc.M, 0, 0)
    for step in range(1, 4 * len(layers) + 5):
        try:
            L = build_laminate([(p["lam"], p["angle"]) for p in cur])
        except Exception:
            res.reason, res.ultimate = "Laminate lost stiffness", last
            break
        skip = {i for i, p in enumerate(cur) if p["ff"] or p["lam"].is_core}
        fpf = first_ply_failure(L, unit, c, residual_as_prestress=False, crit=crit, skip=skip)
        cands = []
        resp = None
        for p in fpf.plies:
            if cur[p.index]["fm"] and not is_fibre_mode(p.mode):
                resp = resp or solve_response(L, unit)
                s = resp.plies[p.index].stress12
                s1 = np.abs(s[:, 0]).max()
                X = cur[p.index]["lam"].Xt if s[0, 0] >= 0 else cur[p.index]["lam"].Xc
                cands.append(PlyFailure(p.index, p.angle, p.name, X / s1 if s1 > 0 else np.inf, "FT" if s[0, 0] >= 0 else "FC", p.where))
            else:
                cands.append(p)
        if not cands:
            res.ultimate = last
            break
        mn = min(p.SF for p in cands)
        if not np.isfinite(mn):
            res.reason, res.ultimate = "No further failure along this load path", last
            break
        lam = max(mn, last)
        strain = float((L.abd @ (d * lam)) @ d / nrm)
        res.curve.append((lam, strain))
        failing = [p for p in cands if p.SF <= lam * 1.0001]
        if np.isnan(res.first_ply):
            res.first_ply = lam
        fibre = False
        for p in failing:
            ply = cur[p.index]
            if is_fibre_mode(p.mode):
                ply["ff"] = True; fibre = True
                ply["lam"] = ply["lam"].copy(E1=ply["lam"].E1 * fibreKD, E2=ply["lam"].E2 * fibreKD, G12=ply["lam"].G12 * fibreKD)
            elif not ply["fm"]:
                ply["fm"] = True
                ply["lam"] = ply["lam"].copy(E2=ply["lam"].E2 * matrixKD, G12=ply["lam"].G12 * matrixKD)
        res.events.append(dict(step=step, load=lam, strain=strain, plies=[(p.index, p.angle, p.mode) for p in failing]))
        last = lam
        if fibre and stop_at_fibre:
            res.ultimate, res.reason = lam, "First fibre failure"
            break
        if all(p["ff"] or p["lam"].is_core for p in cur):
            res.ultimate = lam
            break
    if np.isnan(res.ultimate):
        res.ultimate = last
    return res


def failure_envelope(L: Laminate, i: int, j: int, c: str, n=144, crit=DEFAULT_CRIT):
    """2-D first-ply failure envelope in the plane of resultant components i, j (0..5 = Nx..Mxy)."""
    ph = np.linspace(0, 2 * np.pi, n + 1)
    dirs = np.zeros((n + 1, 6))
    dirs[:, i] = np.cos(ph); dirs[:, j] = np.sin(ph)
    SF, ply, mode = laminate_sf_directions(L, dirs, c, crit)
    SF = np.where(np.isfinite(SF), SF, np.nan)
    return dirs[:, i] * SF, dirs[:, j] * SF, ply, mode


def sphere_dirs(n_theta=48, n_phi=96):
    th = np.linspace(0, np.pi, n_theta)
    ph = np.linspace(0, 2 * np.pi, n_phi)
    TH, PH = np.meshgrid(th, ph, indexing="ij")
    return np.stack([np.sin(TH) * np.cos(PH), np.sin(TH) * np.sin(PH), np.cos(TH)], axis=-1)


def ply_failure_body(m: Lamina, c: str, crit=DEFAULT_CRIT, n_theta=48, n_phi=96, cap=None):
    """3-D failure body of a ply in (σ1, σ2, τ12) space. Returns X, Y, Z grids (MPa) and mode codes.

    Directions are sampled on a sphere scaled by the ply strengths so that the grid resolves the body evenly.
    """
    u = sphere_dirs(n_theta, n_phi)
    scale = np.array([(m.Xt + m.Xc) / 2, (m.Yt + m.Yc) / 2, m.S12])
    d = u * scale
    SF, mode = strength_ratio(c, d, None, m, crit)
    cap = cap if cap is not None else 4.0
    SF = np.minimum(np.where(np.isfinite(SF), SF, cap), cap)
    P = d * SF[..., None]
    return P[..., 0], P[..., 1], P[..., 2], mode


def laminate_failure_body(L: Laminate, comps=(0, 1, 2), c="tsaiWu", crit=DEFAULT_CRIT, n_theta=36, n_phi=72, cap_factor=4.0):
    """3-D first-ply failure body of a laminate in a 3-component resultant space (e.g. Nx, Ny, Nxy)."""
    u = sphere_dirs(n_theta, n_phi)
    # scale each axis by the uniaxial FPF strength so the sampling is even
    scales = []
    for k in comps:
        e = np.zeros((2, 6)); e[0, k] = 1; e[1, k] = -1
        sf, _p, _m = laminate_sf_directions(L, e, c, crit)
        sf = sf[np.isfinite(sf)]
        scales.append(float(np.mean(sf)) if len(sf) else 1.0)
    scales = np.array(scales)
    dirs = np.zeros(u.shape[:-1] + (6,))
    for a, k in enumerate(comps):
        dirs[..., k] = u[..., a] * scales[a]
    flat = dirs.reshape(-1, 6)
    SF, ply, mode = laminate_sf_directions(L, flat, c, crit)
    SF = np.minimum(np.where(np.isfinite(SF), SF, cap_factor), cap_factor)
    P = flat * SF[:, None]
    shp = u.shape[:-1]
    return (P[:, comps[0]].reshape(shp), P[:, comps[1]].reshape(shp), P[:, comps[2]].reshape(shp),
            ply.reshape(shp), mode.reshape(shp))
