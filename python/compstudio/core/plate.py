"""Rectangular plate solver: Rayleigh-Ritz, first-order shear deformation (Mindlin) theory.

Fields w, ψx, ψy are expanded in Legendre polynomials times boundary factors (1+ξ)^p (1-ξ)^q.
Works for solid laminates (As = 5/6 Σ Q44,55 t) and sandwich sections (As = Gc d²/c).
Edges are given in the order [x=0, x=a, y=0, y=b], each 'S' (simply supported), 'C' (clamped) or 'F' (free).
"""
from __future__ import annotations

from dataclasses import dataclass, replace

import numpy as np
import scipy.linalg as sla

from .clt import Laminate


@dataclass
class Section:
    D: np.ndarray
    As: np.ndarray  # [[44, 45], [45, 55]] i.e. [yz, xz]
    I0: float
    I2: float
    h: float
    A: np.ndarray | None = None
    B: np.ndarray | None = None
    label: str = "Laminate"


def section_from_laminate(L: Laminate, label="Laminate") -> Section:
    return Section(L.D, L.As, L.I0, L.I2, L.h, L.A, L.B, label)


def effective_D(s: Section, mode: str) -> np.ndarray:
    D = s.D.copy()
    if mode == "reduced" and s.A is not None and s.B is not None:
        D = D - s.B @ np.linalg.inv(s.A) @ s.B
    if mode == "noTwist":
        D[0, 2] = D[2, 0] = D[1, 2] = D[2, 1] = 0
    return D


def validate_edges(e: list[str]) -> str | None:
    c, s = e.count("C"), e.count("S")
    if c == 0 and s <= 1:
        return "Plate is not restrained against rigid-body motion (needs a clamped edge or at least two supported edges)."
    if c == 0 and s == 2:
        opp = (e[0] == "S" and e[1] == "S") or (e[2] == "S" and e[3] == "S")
        if not opp:
            return "Two adjacent simply supported edges with the rest free allow rigid-body rotation."
    return None


def _legendre(n, x):
    x = np.asarray(x, dtype=float)
    P = [np.ones_like(x), x.copy()]
    dP = [np.zeros_like(x), np.ones_like(x)]
    for k in range(2, n):
        P.append(((2 * k - 1) * x * P[k - 1] - (k - 1) * P[k - 2]) / k)
        dP.append(dP[k - 2] + (2 * k - 1) * P[k - 1])
    return np.stack(P[:n], -1), np.stack(dP[:n], -1)


def _basis(n, p0, p1, x):
    P, dP = _legendre(max(n, 2), x)
    P, dP = P[..., :n], dP[..., :n]
    b = (1 + x) ** p0 * (1 - x) ** p1
    db = (p0 * (1 + x) ** (p0 - 1) * (1 - x) ** p1 if p0 else 0) - (p1 * (1 + x) ** p0 * (1 - x) ** (p1 - 1) if p1 else 0)
    return b[..., None] * P, np.asarray(db)[..., None] * P + b[..., None] * dP


def _exponents(e):
    wE = lambda k: 0 if k == "F" else 1
    nrm = lambda k: 1 if k == "C" else 0  # rotation normal to edge: zero only if clamped
    tng = lambda k: 0 if k == "F" else 1  # rotation along edge: zero for C and hard-S
    x0, x1, y0, y1 = e
    return dict(
        w=(wE(x0), wE(x1), wE(y0), wE(y1)),
        px=(nrm(x0), nrm(x1), tng(y0), tng(y1)),
        py=(tng(x0), tng(x1), nrm(y0), nrm(y1)),
    )


@dataclass
class PlateInput:
    a: float
    b: float
    edges: list
    section: Section
    d_mode: str = "original"
    terms: int = 8


class _Model:
    def __init__(self, inp: PlateInput):
        self.n = inp.terms
        self.nn = self.n ** 2
        self.ndof = 3 * self.nn
        self.a, self.b = inp.a, inp.b
        self.ex = _exponents(inp.edges)

    def eval_grid(self, xi, eta):
        """Tensor-product basis on points xi (nx) × eta (ny). Returns dict of arrays (nx*ny, nn), ordered eta-major? no:
        point index = i_x * ny + j_y."""
        n, sx, sy = self.n, 2 / self.a, 2 / self.b
        out = {}
        for fld, key in (("w", "w"), ("px", "px"), ("py", "py")):
            e = self.ex[fld]
            vX, dX = _basis(n, e[0], e[1], xi)
            vY, dY = _basis(n, e[2], e[3], eta)
            out[key] = np.einsum("ai,bj->abij", vX, vY).reshape(len(xi) * len(eta), -1)
            out[key + "x"] = sx * np.einsum("ai,bj->abij", dX, vY).reshape(len(xi) * len(eta), -1)
            out[key + "y"] = sy * np.einsum("ai,bj->abij", vX, dY).reshape(len(xi) * len(eta), -1)
        return out


def _gauss(n):
    x, w = np.polynomial.legendre.leggauss(n)
    return x, w


def _assemble(inp: PlateInput, m: _Model, N=None, need_mass=False):
    nn, nd = m.nn, m.ndof
    D = effective_D(inp.section, inp.d_mode)
    As = inp.section.As
    gx, gw = _gauss(m.n + 5)
    e = m.eval_grid(gx, gx)
    W = np.outer(gw, gw).reshape(-1) * (m.a / 2) * (m.b / 2)
    P = len(W)
    Bm = np.zeros((P, 5, nd))
    Bm[:, 0, nn:2 * nn] = e["pxx"]
    Bm[:, 1, 2 * nn:] = e["pyy"]
    Bm[:, 2, nn:2 * nn] = e["pxy"]; Bm[:, 2, 2 * nn:] = e["pyx"]
    Bm[:, 3, :nn] = e["wy"]; Bm[:, 3, 2 * nn:] = e["py"]
    Bm[:, 4, :nn] = e["wx"]; Bm[:, 4, nn:2 * nn] = e["px"]
    C = np.zeros((5, 5)); C[:3, :3] = D; C[3:, 3:] = As
    CB = np.einsum("rs,psj->prj", C, Bm)
    K = np.einsum("p,pri,prj->ij", W, Bm, CB)
    M = KG = None
    if need_mass:
        M = np.zeros((nd, nd))
        s = inp.section
        M[:nn, :nn] = s.I0 * np.einsum("p,pi,pj->ij", W, e["w"], e["w"])
        M[nn:2 * nn, nn:2 * nn] = s.I2 * np.einsum("p,pi,pj->ij", W, e["px"], e["px"])
        M[2 * nn:, 2 * nn:] = s.I2 * np.einsum("p,pi,pj->ij", W, e["py"], e["py"])
    if N is not None:
        KG = np.zeros((nd, nd))
        wx, wy = e["wx"], e["wy"]
        KG[:nn, :nn] = (N[0] * np.einsum("p,pi,pj->ij", W, wx, wx) + N[1] * np.einsum("p,pi,pj->ij", W, wy, wy)
                        + N[2] * (np.einsum("p,pi,pj->ij", W, wx, wy) + np.einsum("p,pi,pj->ij", W, wy, wx)))
    return K, M, KG


@dataclass
class PlateField:
    x: np.ndarray
    y: np.ndarray
    w: np.ndarray  # (ny, nx)
    Mx: np.ndarray
    My: np.ndarray
    Mxy: np.ndarray
    Qx: np.ndarray
    Qy: np.ndarray


def _field(m: _Model, inp: PlateInput, c: np.ndarray, grid=31) -> PlateField:
    nn = m.nn
    D = effective_D(inp.section, inp.d_mode)
    As = inp.section.As
    xi = np.linspace(-1, 1, grid)
    e = m.eval_grid(xi, xi)  # index = ix*grid + iy
    cw, cx, cy = c[:nn], c[nn:2 * nn], c[2 * nn:]
    w = e["w"] @ cw
    kap = np.stack([e["pxx"] @ cx, e["pyy"] @ cy, e["pxy"] @ cx + e["pyx"] @ cy], -1)
    Mv = kap @ D.T
    gam = np.stack([e["wy"] @ cw + e["py"] @ cy, e["wx"] @ cw + e["px"] @ cx], -1)
    Q = gam @ As.T
    rs = lambda v: v.reshape(grid, grid).T  # -> (ny, nx)
    return PlateField(np.linspace(0, m.a, grid), np.linspace(0, m.b, grid), rs(w), rs(Mv[:, 0]), rs(Mv[:, 1]), rs(Mv[:, 2]),
                      rs(Q[:, 1]), rs(Q[:, 0]))


def _norm(f: PlateField) -> PlateField:
    mx = np.abs(f.w).max() or 1.0
    return replace(f, w=f.w / mx)


def _check_restrained(K):
    try:
        np.linalg.cholesky(K)
    except np.linalg.LinAlgError:
        raise ValueError("Stiffness matrix is singular — the plate is not restrained against rigid-body motion.")


@dataclass
class BucklingResult:
    SF: float
    SF_bend_only: float
    shear_effect_pct: float
    Ncr: np.ndarray
    mode: PlateField
    converged: bool | None
    buckles: bool


def plate_buckling(inp: PlateInput, N, grid=31, check_convergence=False) -> BucklingResult:
    N = np.asarray(N, dtype=float)

    def one(i: PlateInput):
        m = _Model(i)
        K, _M, KG = _assemble(i, m, N)
        _check_restrained(K)
        vals, vecs = sla.eigh(-KG, K)
        th = vals[-1]
        if not th > 1e-14:
            return np.inf, None, m
        return 1 / th, vecs[:, -1], m

    SF, vec, m = one(inp)
    stiff = replace(inp, section=replace(inp.section, As=inp.section.As * 1e3))
    SFb, _v, _m = one(stiff)
    conv = None
    if check_convergence and np.isfinite(SF):
        SF2, _v, _m = one(replace(inp, terms=inp.terms + 2))
        conv = abs(SF2 - SF) / SF < 0.01
    mode = _norm(_field(m, inp, vec if vec is not None else np.zeros(m.ndof), grid))
    return BucklingResult(SF, SFb, (1 - SF / SFb) * 100 if np.isfinite(SF) else 0.0, N * SF, mode, conv, bool(np.isfinite(SF)))


@dataclass
class DeflectionResult:
    w_max: float
    at: tuple
    span_ratio: float
    field: PlateField
    converged: bool | None
    warn_large: bool
    critical: dict


def plate_deflection(inp: PlateInput, q=0.0, P=0.0, patch=10.0, xc=None, yc=None, grid=31, check_convergence=False) -> DeflectionResult:
    def run(i: PlateInput):
        m = _Model(i)
        K, _M, _KG = _assemble(i, m)
        _check_restrained(K)
        F = np.zeros(m.ndof)
        if q:
            gx, gw = _gauss(m.n + 5)
            e = m.eval_grid(gx, gx)
            W = np.outer(gw, gw).reshape(-1) * (m.a / 2) * (m.b / 2)
            F[:m.nn] += q * (W @ e["w"])
        if P:
            s = patch
            x0 = m.a / 2 if xc is None else xc
            y0 = m.b / 2 if yc is None else yc
            gx, gw = _gauss(6)
            xs, ys = x0 + gx * s / 2, y0 + gx * s / 2
            okx, oky = (xs >= 0) & (xs <= m.a), (ys >= 0) & (ys <= m.b)
            e = m.eval_grid(2 * xs[okx] / m.a - 1, 2 * ys[oky] / m.b - 1)
            W = np.outer(gw[okx], gw[oky]).reshape(-1) * s * s / 4 * (P / (s * s))
            F[:m.nn] += W @ e["w"]
        return np.linalg.solve(K, F), m

    c, m = run(inp)
    f = _field(m, inp, c, grid)
    k = np.unravel_index(np.argmax(np.abs(f.w)), f.w.shape)
    w_max = float(f.w[k])
    mm = np.abs(f.Mx) + np.abs(f.My) + np.abs(f.Mxy)
    j = np.unravel_index(np.argmax(mm), mm.shape)
    crit = dict(Mx=float(f.Mx[j]), My=float(f.My[j]), Mxy=float(f.Mxy[j]), x=float(f.x[j[1]]), y=float(f.y[j[0]]))
    conv = None
    if check_convergence:
        c2, m2 = run(replace(inp, terms=inp.terms + 2))
        w2 = np.abs(_field(m2, inp, c2, 11).w).max()
        conv = abs(w2 - abs(w_max)) / (w2 or 1) < 0.01
    return DeflectionResult(w_max, (float(f.x[k[1]]), float(f.y[k[0]])), min(inp.a, inp.b) / abs(w_max or 1e-30), f, conv,
                            abs(w_max) > inp.section.h / 2, crit)


@dataclass
class VibrationResult:
    modes: list  # dicts f, omega, period, shape
    areal_mass: float  # kg/m²
    f1_unloaded: float | None = None


def plate_vibration(inp: PlateInput, added_mass=0.0, N=None, n_modes=6, grid=31) -> VibrationResult:
    """added_mass in kg/m² (non-structural mass smeared over the plate). 1 kg/m² = 1e-9 t/mm²."""
    sec = replace(inp.section, I0=inp.section.I0 + added_mass * 1e-9, I2=max(inp.section.I2, 1e-20))
    i2 = replace(inp, section=sec)
    hasN = N is not None and any(N)

    def run(Nv):
        m = _Model(i2)
        K, M, KG = _assemble(i2, m, Nv, True)
        Kt = K + KG if KG is not None else K
        vals, vecs = sla.eigh(Kt, M)
        return vals, vecs, m

    vals, vecs, m = run(np.asarray(N, float) if hasN else None)
    modes = []
    for k in range(min(n_modes, len(vals))):
        lam = vals[k]
        if lam <= 0:
            raise ValueError("In-plane prestress exceeds the buckling load — the plate is buckled, no free vibration.")
        om = np.sqrt(lam)
        f = om / (2 * np.pi)
        modes.append(dict(f=f, omega=om, period=1 / f, shape=_norm(_field(m, i2, vecs[:, k], grid))))
    r = VibrationResult(modes, sec.I0 * 1e9)
    if hasN:
        v0, _v, _m = run(None)
        r.f1_unloaded = float(np.sqrt(v0[0]) / (2 * np.pi))
    return r


def ss_buckling_nx(D, a, b):
    """Closed form: SS orthotropic plate buckling under Nx (D16 = D26 = 0, no shear deformation)."""
    return min(np.pi ** 2 / b ** 2 * (D[0][0] * (m * b / a) ** 2 + 2 * (D[0][1] + 2 * D[2][2]) + D[1][1] * (a / (m * b)) ** 2) for m in range(1, 21))


def ss_frequency(D, a, b, I0, m=1, n=1):
    w2 = np.pi ** 4 * (D[0][0] * (m / a) ** 4 + 2 * (D[0][1] + 2 * D[2][2]) * (m / a) ** 2 * (n / b) ** 2 + D[1][1] * (n / b) ** 4) / I0
    return np.sqrt(w2) / (2 * np.pi)
