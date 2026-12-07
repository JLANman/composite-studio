"""Classical Lamination Theory.

Conventions (match the ABD Composites docs): z positive up, origin at mid-plane, ply 1 is the TOP ply
(z from +h/2 downward). Angles in degrees, counter-clockwise from x. Engineering shear strain.
"""
from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, replace

import numpy as np


@dataclass
class Lamina:
    id: str
    name: str
    is_core: bool
    E1: float
    E2: float
    G12: float
    nu12: float
    G13: float
    G23: float
    t: float
    rho: float  # g/cm^3
    Xt: float
    Xc: float
    Yt: float
    Yc: float
    S12: float
    S23: float
    a1: float = 0.0
    a2: float = 0.0
    b1: float = 0.0
    b2: float = 0.0
    Sps: float | None = None  # punch shear strength (perimeter shear)
    src: dict | None = field(default=None, repr=False)

    def copy(self, **kw) -> "Lamina":
        return replace(self, **kw)


def _g(d: dict, k: str, default=None):
    v = d.get(k)
    return default if v is None or v == "" else float(v)


def ply_to_lamina(p: dict, t: float | None = None) -> Lamina:
    E2, G12 = float(p["E2"]), float(p["G12"])
    return Lamina(
        id=p["id"], name=p["name"], is_core=False,
        E1=float(p["E1"]), E2=E2, G12=G12, nu12=float(p["nu12"]),
        G13=_g(p, "G13", G12), G23=_g(p, "G23", min(E2 / 3, G12)),
        t=float(t if t is not None else p["t"]), rho=float(p["rho"]),
        Xt=float(p["Xt"]), Xc=float(p["Xc"]), Yt=float(p["Yt"]), Yc=float(p["Yc"]), S12=float(p["S12"]),
        S23=_g(p, "S23", 0.378 * float(p["Yc"])),
        a1=_g(p, "a1", 0.0), a2=_g(p, "a2", 0.0), b1=_g(p, "b1", 0.0), b2=_g(p, "b2", 0.0),
        Sps=_g(p, "Sps", None), src=p,
    )


def core_to_lamina(c: dict, t: float) -> Lamina:
    """In-plane stiffness of honeycomb is negligible; foams are ~isotropic."""
    hc = c["type"] == "honeycomb"
    Ein = 1.0 if hc else float(c["Ec"])
    big = 1e9
    return Lamina(
        id=c["id"], name=c["name"], is_core=True,
        E1=Ein, E2=Ein, G12=0.4 if hc else Ein / 2.6, nu12=0.3,
        G13=float(c["GL"]), G23=float(c["GW"]), t=float(t), rho=float(c["rho"]) / 1000,
        Xt=big, Xc=big, Yt=big, Yc=big, S12=big, S23=big, src=c,
    )


def resolve_layers(lam_def: dict, plies: list[dict], cores: list[dict]) -> list[tuple[Lamina, float]]:
    pm = {p["id"]: p for p in plies}
    cm = {c["id"]: c for c in cores}
    out = []
    for l in lam_def["layers"]:
        mid = l["mat"]
        t = l.get("t")
        if mid in pm:
            out.append((ply_to_lamina(pm[mid], t), float(l["angle"])))
        elif mid in cm:
            out.append((core_to_lamina(cm[mid], t if t else 10.0), float(l["angle"])))
        else:
            raise ValueError(f'Unknown material "{mid}" in laminate {lam_def.get("name")}')
    return out


# ---------- lamina stiffness ----------
def Qmat(m: Lamina) -> np.ndarray:
    nu21 = m.nu12 * m.E2 / m.E1
    d = 1 - m.nu12 * nu21
    return np.array([[m.E1 / d, m.nu12 * m.E2 / d, 0], [m.nu12 * m.E2 / d, m.E2 / d, 0], [0, 0, m.G12]])


def Tsig(deg: float) -> np.ndarray:
    """Stress transform global -> material: sigma_12 = Ts @ sigma_xy."""
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    return np.array([[c * c, s * s, 2 * c * s], [s * s, c * c, -2 * c * s], [-c * s, c * s, c * c - s * s]])


def Teps(deg: float) -> np.ndarray:
    """Engineering strain transform global -> material."""
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    return np.array([[c * c, s * s, c * s], [s * s, c * c, -c * s], [-2 * c * s, 2 * c * s, c * c - s * s]])


def Qbar(Q: np.ndarray, deg: float) -> np.ndarray:
    T = Tsig(deg)
    R = np.diag([1, 1, 2.0])
    # Qbar = T^-1 Q R T R^-1
    return np.linalg.inv(T) @ Q @ R @ T @ np.linalg.inv(R)


def rot_alpha(a1: float, a2: float, deg: float) -> np.ndarray:
    t = math.radians(deg)
    c, s = math.cos(t), math.sin(t)
    return np.array([a1 * c * c + a2 * s * s, a1 * s * s + a2 * c * c, 2 * (a1 - a2) * c * s])


@dataclass
class PlyState:
    index: int
    lam: Lamina
    angle: float
    zb: float
    zt: float
    Q: np.ndarray
    Qb: np.ndarray
    alpha: np.ndarray
    beta: np.ndarray


@dataclass
class Laminate:
    plies: list[PlyState]
    h: float
    A: np.ndarray
    B: np.ndarray
    D: np.ndarray
    ABD: np.ndarray
    abd: np.ndarray
    As: np.ndarray  # [[yz, ...],[..., xz]] (44, 45; 45, 55)
    NT: np.ndarray
    MT: np.ndarray
    NM: np.ndarray
    MM: np.ndarray
    areal_mass: float  # kg/m^2
    I0: float  # t/mm^2
    I2: float


def build_laminate(layers: list[tuple[Lamina, float]]) -> Laminate:
    if not layers:
        raise ValueError("Laminate has no plies")
    h = sum(l.t for l, _ in layers)
    z = h / 2
    A = np.zeros((3, 3)); B = np.zeros((3, 3)); D = np.zeros((3, 3))
    NT = np.zeros(3); MT = np.zeros(3); NM = np.zeros(3); MM = np.zeros(3)
    H44 = H55 = H45 = 0.0
    mass = I0 = I2 = 0.0
    plies = []
    for i, (lam, ang) in enumerate(layers):
        zt, zb = z, z - lam.t
        z = zb
        Q = Qmat(lam)
        Qb = Qbar(Q, ang)
        al = rot_alpha(lam.a1, lam.a2, ang)
        be = rot_alpha(lam.b1, lam.b2, ang)
        d1, d2, d3 = zt - zb, (zt * zt - zb * zb) / 2, (zt ** 3 - zb ** 3) / 3
        A += Qb * d1; B += Qb * d2; D += Qb * d3
        Qa, Qbt = Qb @ al, Qb @ be
        NT += Qa * d1; MT += Qa * d2; NM += Qbt * d1; MM += Qbt * d2
        th = math.radians(ang)
        c, s = math.cos(th), math.sin(th)
        H44 += (lam.G23 * c * c + lam.G13 * s * s) * d1
        H55 += (lam.G13 * c * c + lam.G23 * s * s) * d1
        H45 += (lam.G13 - lam.G23) * c * s * d1
        mass += lam.rho * lam.t
        rho = lam.rho * 1e-9
        I0 += rho * d1; I2 += rho * d3
        plies.append(PlyState(i, lam, ang, zb, zt, Q, Qb, al, be))
    ABD = np.block([[A, B], [B, D]])
    k = 5 / 6
    return Laminate(plies, h, A, B, D, ABD, np.linalg.inv(ABD),
                    np.array([[k * H44, k * H45], [k * H45, k * H55]]), NT, MT, NM, MM, mass, I0, I2)


def eng_constants(L: Laminate) -> dict:
    a, h = L.abd, L.h
    eT = a @ np.concatenate([L.NT, L.MT])
    eM = a @ np.concatenate([L.NM, L.MM])
    return dict(
        Ex=1 / (a[0, 0] * h), Ey=1 / (a[1, 1] * h), Gxy=1 / (a[2, 2] * h),
        nuxy=-a[0, 1] / a[0, 0], nuyx=-a[0, 1] / a[1, 1],
        etaxyx=a[0, 2] / a[0, 0], etaxyy=a[1, 2] / a[1, 1],
        Exf=12 / (a[3, 3] * h ** 3), Eyf=12 / (a[4, 4] * h ** 3), Gxyf=12 / (a[5, 5] * h ** 3), nuxyf=-a[3, 4] / a[3, 3],
        cteX=eT[0], cteY=eT[1], cteXY=eT[2], kxT=eT[3], kyT=eT[4], kxyT=eT[5],
        cmeX=eM[0], cmeY=eM[1], cmeXY=eM[2],
    )


def classify(L: Laminate) -> dict:
    tol = 1e-6 * np.abs(L.A).max()
    symmetric = np.abs(L.B).max() < tol * max(L.h, 1)
    balanced = abs(L.A[0, 2]) < tol and abs(L.A[1, 2]) < tol
    angles = [((round(p.angle) % 180) + 180) % 180 for p in L.plies if not p.lam.is_core]
    cross = all(a in (0, 90) for a in angles)
    A = L.A
    qi = (abs(A[0, 0] - A[1, 1]) < 1e-3 * A[0, 0] and balanced
          and abs(A[2, 2] - (A[0, 0] - A[0, 1]) / 2) < 1e-3 * A[0, 0])
    return dict(symmetric=bool(symmetric), balanced=bool(balanced), cross_ply=cross, quasi_isotropic=bool(qi))


# ---------- response ----------
@dataclass
class LoadCase:
    N: tuple = (0.0, 0.0, 0.0)
    M: tuple = (0.0, 0.0, 0.0)
    dT: float = 0.0
    dM: float = 0.0


@dataclass
class PlyResponse:
    index: int
    angle: float
    name: str
    is_core: bool
    z: np.ndarray  # top, mid, bot
    strainG: np.ndarray  # (3 pts, 3)
    stressG: np.ndarray
    strain12: np.ndarray
    stress12: np.ndarray
    mech12: np.ndarray
    res12: np.ndarray


@dataclass
class Response:
    eps0: np.ndarray
    kappa: np.ndarray
    mech: np.ndarray
    thermal: np.ndarray
    moisture: np.ndarray
    plies: list[PlyResponse]


def solve_response(L: Laminate, lc: LoadCase) -> Response:
    mech = L.abd @ np.concatenate([lc.N, lc.M]).astype(float)
    thermal = L.abd @ (np.concatenate([L.NT, L.MT]) * lc.dT)
    moist = L.abd @ (np.concatenate([L.NM, L.MM]) * lc.dM)
    tot = mech + thermal + moist
    e0, k = tot[:3], tot[3:]
    out = []
    for p in L.plies:
        zs = np.array([p.zt, (p.zt + p.zb) / 2, p.zb])
        Ts, Te = Tsig(p.angle), Teps(p.angle)
        e = e0[None, :] + zs[:, None] * k[None, :]
        free = p.alpha * lc.dT + p.beta * lc.dM
        s = (e - free[None, :]) @ p.Qb.T
        em = mech[None, :3] + zs[:, None] * mech[None, 3:]
        sm = em @ p.Qb.T @ Ts.T
        s12 = s @ Ts.T
        out.append(PlyResponse(p.index, p.angle, p.lam.name, p.lam.is_core, zs, e, s, e @ Te.T, s12, sm, s12 - sm))
    return Response(e0, k, mech, thermal, moist, out)


# ---------- layup code ----------
def parse_layup(code: str) -> list[float]:
    """Parse codes like "[0/±45/90]s", "[0/+-45/90]2s", "[(0/90)2/45]s", "[0_2/90_3]", "[45/-45]3",
    "[0/90/0̅]s" (odd, mid ply barred — also accepted as "90*" or "90b")."""
    s = re.sub(r"\s+", "", code.strip()).replace("°", "").replace("−", "-").replace("±", "+-").replace("∓", "-+")
    if not s:
        return []
    sym, sym_rep, outer = False, 1, 1
    m = re.match(r"^\[(.*)\]([0-9]*)(s?)([0-9]*)$", s, re.I)
    if m:
        s = m.group(1)
        if m.group(3):
            sym = True
            sym_rep = int(m.group(2)) if m.group(2) else 1
            outer = int(m.group(4)) if m.group(4) else 1
        else:
            outer = int(m.group(2)) if m.group(2) else 1
    mid = [None]

    def seq(st: str) -> list[float]:
        toks, buf, depth = [], "", 0
        for ch in st:
            if ch == "(":
                depth += 1
            if ch == ")":
                depth -= 1
            if ch in "/," and depth == 0:
                toks.append(buf); buf = ""
            else:
                buf += ch
        if buf:
            toks.append(buf)
        out: list[float] = []
        for tok in toks:
            g = re.match(r"^\((.*)\)_?([0-9]*)$", tok)
            if g:
                inner = seq(g.group(1))
                out += inner * (int(g.group(2)) if g.group(2) else 1)
                continue
            p = re.match(r"^(\+-|-\+)?([+-]?[0-9.]+)(̅|\*|b)?(?:_([0-9]+))?$", tok)
            if not p:
                raise ValueError(f'Cannot parse ply "{tok}"')
            ang = float(p.group(2))
            n = int(p.group(4)) if p.group(4) else 1
            if p.group(3):
                mid[0] = ang
                continue
            for _ in range(n):
                if p.group(1) == "+-":
                    out += [abs(ang), -abs(ang)]
                elif p.group(1) == "-+":
                    out += [-abs(ang), abs(ang)]
                else:
                    out.append(ang)
        return out

    base = seq(s)
    rep = base * (sym_rep if sym else 1)
    if sym:
        rep = rep + ([mid[0]] if mid[0] is not None else []) + rep[::-1]
    return rep * outer


def to_layup_code(angles: list[float]) -> str:
    if not angles:
        return "[]"
    angles = [int(a) if float(a).is_integer() else a for a in angles]
    n = len(angles)
    half, sym, mid = angles, False, None
    if n > 1 and all(angles[i] == angles[n - 1 - i] for i in range(n)):
        sym = True
        half = angles[: n // 2]
        if n % 2:
            mid = angles[n // 2]
    parts, i = [], 0
    while i < len(half):
        a = half[i]
        b = half[i + 1] if i + 1 < len(half) else None
        if b is not None and a > 0 and b == -a:
            parts.append(f"±{a}"); i += 2; continue
        cnt = 1
        while i + cnt < len(half) and half[i + cnt] == a:
            cnt += 1
        parts.append(f"{a}_{cnt}" if cnt > 1 else f"{a}")
        i += cnt
    if mid is not None:
        parts.append(f"{mid}̅")
    return "[" + "/".join(parts) + "]" + ("s" if sym else "")
