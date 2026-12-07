"""Physical test data vs theory: 3-point bending and perimeter (punch) shear of sandwich test panels.

Curve processing (per test)
    * stiffness k: max. two-point gradient in the linear elastic region, or a linear fit in a load window
    * toe compensation: displacement shifted so the stiffness line passes through the origin (ASTM practice)
    * peak load, first load drop (first failure), energy to peak / to first failure (trapezoid)
Correlation
    * test / theory ratios for stiffness, failure load and energy absorption
    * the ratios of all panels fitted against the total skin thickness (outer + inner): constant, linear or power law
"""
from __future__ import annotations

import io
import math

import numpy as np

from .sandwich import SandwichInput, SandwichProps, sandwich_beam
from .fs import perimeter_shear

# ---------------------------------------------------------------- theory

def theory_3pb(s: SandwichInput, p: SandwichProps, b, L, pad=25.0):
    r = sandwich_beam(s, p, b, L, 1000.0, "ss-center", pad)
    k, P = r["stiffness"], r["fail_load"]
    return dict(k=k, P=P, P_first=P, d=P / k, energy=0.5 * P * P / k, mode=r["governing"], checks=r["checks"],
                bend_share=r["delta_bend"] / r["delta"], D=r["D"], S=r["S"], curve=lambda d: np.minimum(k * d, P))


def _annular_plate_deflection(P, D, nu, b, a):
    """Axisymmetric plate, rigid flat punch radius b (w' = 0), simply supported at radius a. Returns punch deflection."""
    C4 = P / (8 * math.pi * D)
    M = np.array([[1 / b, 2 * b], [(nu - 1) / a ** 2, 2 * (1 + nu)]])
    rhs = -C4 * np.array([2 * b * math.log(b) + b, (2 * math.log(a) + 3) + nu * (2 * math.log(a) + 1)])
    C2, C3 = np.linalg.solve(M, rhs)
    w = lambda r, C1: C1 + C2 * math.log(r) + C3 * r * r + C4 * r * r * math.log(r)
    C1 = -w(a, 0.0)
    return w(b, C1)


def theory_ps(s: SandwichInput, p: SandwichProps, d_punch=25.0, d_support=32.0, nu=0.3):
    """Perimeter shear: strength P = π D t τ per skin; stiffness indicative only (annular plate bending + core shear
    in the annulus + core compression under the punch, in series)."""
    if d_support <= d_punch:
        raise ValueError("Support hole must be larger than the punch.")
    per = perimeter_shear(p, s.top, s.bot, d_punch)
    b, a = d_punch / 2, d_support / 2
    D = math.sqrt(p.Dx * p.Dy)
    S = math.sqrt(p.Sx * p.Sy)
    wb = _annular_plate_deflection(1.0, D, nu, b, a)
    ws = math.log(a / b) / (2 * math.pi * S)
    wc = p.c / (s.core["Ec"] * math.pi * b * b)
    k = 1 / (wb + ws + wc)
    P1 = per["Ptop"]
    return dict(k=k, P=per["combined"], P_first=P1, d=P1 / k, energy=0.5 * P1 * P1 / k, mode="Loaded-skin punch-through",
                parts=dict(bending=wb * k, shear=ws * k, core=wc * k), per=per, curve=lambda d: np.minimum(k * d, P1))


# ---------------------------------------------------------------- curve processing

def pick_points(d, P, n=300):
    """n points picked at evenly spaced indices of the raw curve (all points if there are fewer). Returns (d, P, indices)."""
    d = np.asarray(d, dtype=float)
    P = np.asarray(P, dtype=float)
    idx = np.unique(np.round(np.linspace(0, len(d) - 1, min(int(n), len(d)))).astype(int))
    return d[idx], P[idx], idx


def find_peaks_idx(P, prominence=0.02):
    """Indices of the real load peaks: local maxima standing out by at least `prominence` of the maximum load
    (scipy find_peaks), plus the global maximum. Sorted by prominence, highest first."""
    from scipy.signal import find_peaks
    P = np.asarray(P, dtype=float)
    if len(P) < 3:
        return [int(np.argmax(P))] if len(P) else []
    Pmax = float(np.nanmax(P))
    pk, props = find_peaks(P, prominence=max(prominence * abs(Pmax), 1e-12))
    order = np.argsort(-props["prominences"]) if len(pk) else []
    out = [int(pk[i]) for i in order]
    ig = int(np.argmax(P))
    if ig not in out:
        out.insert(0, ig)
    return out


def pick_points_peaks(d, P, n=300, prominence=0.02, max_peaks=40):
    """n points like pick_points, but every real peak (find_peaks_idx) is in the set: each peak replaces the nearest
    evenly spaced pick, so the count stays n and no peak falls between two picks.
    Returns (d, P, indices into the curve, peak indices into the curve)."""
    d = np.asarray(d, dtype=float)
    P = np.asarray(P, dtype=float)
    _pd, _pP, idx = pick_points(d, P, n)
    idx = list(idx)
    peaks = find_peaks_idx(P, prominence)[:max_peaks]
    fixed = set()
    for k in peaks:
        if k in idx:
            fixed.add(k)
            continue
        free = [j for j in range(len(idx)) if idx[j] not in fixed]
        if not free:
            break
        j = min(free, key=lambda j: abs(idx[j] - k))
        idx[j] = k
        fixed.add(k)
    idx = np.array(sorted(set(idx)), dtype=int)
    return d[idx], P[idx], idx, sorted(peaks)


def auto_peaks(P, drop=0.15):
    """Automatic perimeter-shear peaks (indices): 1st = the last maximum before the first load drop larger than `drop`
    (loaded skin punch-through), 2nd = the highest load after that drop (second skin), or None."""
    P = np.asarray(P, dtype=float)
    ip = int(np.argmax(P))
    Pmax = float(P[ip])
    run = np.maximum.accumulate(P)
    cand = np.where((P < (1 - drop) * run) & (run > 0.3 * Pmax))[0]
    i1 = int(np.argmax(P[: int(cand[0])])) if len(cand) and cand[0] > 0 else ip
    i2 = None
    if len(cand):
        j = int(cand[0])
        if j < len(P) - 1:
            i2 = j + int(np.argmax(P[j:]))
            if i2 == i1:
                i2 = None
    return i1, i2


def _chord_r2(pd_, pP):
    """R² of the picked points i..j against the chord line through points i and j, for every pair (i, j) at once.

    Uses prefix sums, so all ~n²/2 pairs cost O(n²). Returns (r2, m) with m the number of points in the segment."""
    x = pd_ - pd_.mean()
    y = pP - pP.mean()
    z = np.zeros(1)
    S1 = np.concatenate([z, np.cumsum(np.ones_like(x))])
    Sx, Sy = np.concatenate([z, np.cumsum(x)]), np.concatenate([z, np.cumsum(y)])
    Sxx, Syy, Sxy = np.concatenate([z, np.cumsum(x * x)]), np.concatenate([z, np.cumsum(y * y)]), np.concatenate([z, np.cumsum(x * y)])

    def seg(S):  # sum over points i..j (inclusive) for the pair matrix [i, j]
        return S[None, 1:] - S[:-1, None]

    m, sx, sy, sxx, syy, sxy = (seg(S) for S in (S1, Sx, Sy, Sxx, Syy, Sxy))
    xi, yi = x[:, None], y[:, None]
    dx = x[None, :] - xi
    with np.errstate(divide="ignore", invalid="ignore"):
        k = (y[None, :] - yi) / dx
        # u = x − x_i, v = y − y_i; chord residual r = v − k·u
        suu = sxx - 2 * xi * sx + m * xi ** 2
        svv = syy - 2 * yi * sy + m * yi ** 2
        suv = sxy - xi * sy - yi * sx + m * xi * yi
        ss_res = svv - 2 * k * suv + k ** 2 * suu
        ss_tot = syy - sy ** 2 / m
        r2 = np.where(ss_tot > 0, 1 - np.maximum(ss_res, 0) / ss_tot, 1.0)
    return r2, m


def max_gradient(d, P, n=300, min_dx=1.0, r2_min=0.995, i_end=None):
    """Stiffness as the highest positive gradient between two of n picked points, inside the linear elastic region.

    * Only points up to raw index i_end (the end of the elastic region, e.g. the first failure) are used.
    * The two points must be at least min_dx apart in displacement.
    * Linear elastic: all picked points between them must lie on the line through them, R² ≥ r2_min. This excludes the
      toe (seating) region, the softening before failure and chords that are steep only because of noise in the end points.
      r2_min = 0 switches the linearity condition off.

    If no pair is linear enough, the highest gradient without the linearity condition is returned with linear=False.
    Returns dict(k, d1, P1, d2, P2, i1, i2 (indices into the picked points), pd, pP (picked points), n_pairs, n_linear, r2,
    r2_min, linear, d_end)."""
    pd_, pP, idx = pick_points(d, P, n)
    # all picked points are kept (chart, CSV); only those up to i_end take part in the search
    inside = idx <= int(i_end) if i_end is not None else np.ones(len(idx), bool)
    if inside.sum() < 2:
        inside[:] = True
    dd = pd_[None, :] - pd_[:, None]
    dP = pP[None, :] - pP[:, None]
    ok = dd >= min_dx  # pair (i, j) with d_j − d_i ≥ min_dx; the gradient is symmetric so every pair is covered once
    ok &= np.triu(np.ones_like(ok, dtype=bool), 1) & inside[:, None] & inside[None, :]
    if not ok.any():
        raise ValueError(f"No two of the {int(inside.sum())} points in the elastic region are {min_dx:g} mm apart in displacement.")
    g = np.where(ok, dP / np.where(ok, dd, 1.0), -np.inf)
    r2, _m = _chord_r2(pd_, pP)
    lin = ok & (r2 >= r2_min) & (g > 0)
    linear = bool(lin.any())
    gl = np.where(lin, g, -np.inf) if linear else g
    i, j = np.unravel_index(int(np.argmax(gl)), gl.shape)
    k = float(g[i, j])
    if not k > 0:
        raise ValueError(f"No positive gradient between points at least {min_dx:g} mm apart.")
    return dict(k=k, d1=float(pd_[i]), P1=float(pP[i]), d2=float(pd_[j]), P2=float(pP[j]), i1=int(i), i2=int(j), pd=pd_, pP=pP,
                n_pairs=int(ok.sum()), n_linear=int(lin.sum()), r2=float(r2[i, j]), r2_min=float(r2_min), linear=linear,
                d_end=float(pd_[inside][-1]), n_inside=int(inside.sum()))


def analyse_curve(d, P, window=(0.1, 0.4), drop=0.15, method="fit", n_points=300, min_dx=1.0, r2_min=0.995, peak1=None, peak2=None):
    """Process one load–displacement curve.

    method "fit": least-squares line in the load window (fractions of the first-failure load).
    method "gradient": highest positive two-point gradient of n_points picked points at least min_dx mm apart, inside the
    linear elastic region (up to the first failure, with the points between the two on a straight line, R² ≥ r2_min).
    peak1 / peak2: indices of the 1st / 2nd peak marked by hand (perimeter shear); peak1 replaces the automatic first failure.
    """
    d = np.asarray(d, dtype=float)
    P = np.asarray(P, dtype=float)
    ok = np.isfinite(d) & np.isfinite(P)
    d, P = d[ok], P[ok]
    if len(d) < 5:
        raise ValueError("Curve has fewer than 5 points.")
    ip = int(np.argmax(P))
    Pmax = float(P[ip])
    # first failure: first point where the load drops by more than `drop` of the running maximum (after 30 % of peak);
    # for a perimeter-shear test this is the loaded-skin punch-through, for a clean 3PB test it is the peak itself
    run = np.maximum.accumulate(P)
    cand = np.where((P < (1 - drop) * run) & (run > 0.3 * Pmax))[0]
    i_first = int(cand[0] - 1) if len(cand) else ip
    i_first = int(np.argmax(P[: i_first + 1]))
    marked1 = peak1 is not None and 0 <= int(peak1) < len(P)
    if marked1:
        i_first = int(peak1)
    a1, a2 = auto_peaks(P, drop)
    i_second = int(peak2) if peak2 is not None and 0 <= int(peak2) < len(P) else a2
    P_first = float(P[i_first])
    grad = None
    if method == "gradient":
        grad = max_gradient(d, P, n_points, min_dx, r2_min, i_end=i_first)
        k = grad["k"]
        c0 = grad["P1"] - k * grad["d1"]
        a, b = sorted((grad["i1"], grad["i2"]))
        seg_d, seg_P = grad["pd"][a:b + 1], grad["pP"][a:b + 1]
        fit = k * seg_d + c0  # R² of the picked points between the two chosen points against the gradient line
        ss_res = float(((seg_P - fit) ** 2).sum())
        ss_tot = float(((seg_P - seg_P.mean()) ** 2).sum()) or 1.0
        fit_range = (min(grad["P1"], grad["P2"]), max(grad["P1"], grad["P2"]))
    else:
        # stiffness from the linear part before first failure, window relative to the first-failure load
        pre_d, pre_P = d[: i_first + 1], P[: i_first + 1]
        sel = (pre_P >= window[0] * P_first) & (pre_P <= window[1] * P_first)
        if sel.sum() < 3:
            sel = np.zeros_like(pre_P, bool); sel[: max(3, i_first // 2)] = True
        k, c0 = np.polyfit(pre_d[sel], pre_P[sel], 1)
        fit = k * pre_d[sel] + c0
        ss_res = float(((pre_P[sel] - fit) ** 2).sum())
        ss_tot = float(((pre_P[sel] - pre_P[sel].mean()) ** 2).sum()) or 1.0
        fit_range = (float(pre_P[sel].min()), float(pre_P[sel].max()))
    d0 = -c0 / k if k > 0 else 0.0
    dc = d - d0

    def energy_to(i):
        m = dc[: i + 1] >= 0
        return float(np.trapezoid(P[: i + 1][m], dc[: i + 1][m])) if m.sum() > 1 else 0.0

    return dict(k=float(k), r2_fit=1 - ss_res / ss_tot, d0=float(d0), Pmax=Pmax, d_at_Pmax=float(dc[ip]), i_peak=ip, i_first=i_first,
                P_first=P_first, d_first=float(dc[i_first]), energy=energy_to(ip), energy_first=energy_to(i_first), d=dc, P=P,
                i_second=i_second, P_second=None if i_second is None else float(P[i_second]),
                d_second=None if i_second is None else float(dc[i_second]), peak1_marked=marked1,
                peak2_marked=peak2 is not None and i_second is not None and int(peak2) == i_second,
                fit_range=fit_range, method=method,
                grad=None if grad is None else dict(grad, d1=grad["d1"] - d0, d2=grad["d2"] - d0, pd=grad["pd"] - d0, d_end=grad["d_end"] - d0))


# ---------------------------------------------------------------- theory for a panel test

def series_theory(setup: dict, get_sandwich, _get_core=None):
    """Theory of a test set-up dict(type, sandwich, params)."""
    t = setup["type"]
    pr = setup.get("params", {})
    s, p = get_sandwich(setup["sandwich"])
    if t == "3pb":
        return theory_3pb(s, p, pr.get("b", 275), pr.get("L", 400), pr.get("pad", 25))
    if t == "ps":
        return theory_ps(s, p, pr.get("dPunch", 25), pr.get("dSupport", 32))
    raise ValueError(f"Unknown test type {t}")


def stiffness_method(setup: dict) -> str:
    """Stiffness method of a set-up: "gradient" (default for 3-point bend) or "fit" (default for perimeter shear)."""
    return setup.get("kMethod") or ("gradient" if setup.get("type") == "3pb" else "fit")


def evaluate_test(setup: dict, d, P, th: dict, peak1=None, peak2=None) -> dict:
    """Measured stiffness, failure load and energy of one test and their test / theory ratios.
    3PB: failure load = max. load, energy to max. load. Perimeter shear: first peak (loaded skin) and energy to it."""
    pr = analyse_curve(d, P, tuple(setup.get("window", (0.1, 0.4))), setup.get("drop", 0.15), stiffness_method(setup),
                       int(setup.get("nPoints", 300)), float(setup.get("minDx", 1.0)), float(setup.get("gradR2", 0.995)), peak1, peak2)
    ps = setup["type"] == "ps"
    P_cmp = pr["P_first"] if ps else pr["Pmax"]
    E_cmp = pr["energy_first"] if ps else pr["energy"]
    nan = float("nan")
    return dict(proc=pr, k=pr["k"], P=P_cmp, E=E_cmp, Pmax=pr["Pmax"], th_k=th["k"], th_P=th["P_first"], th_E=th["energy"],
                ratio_k=pr["k"] / th["k"] if th["k"] else nan, ratio_P=P_cmp / th["P_first"] if th["P_first"] else nan,
                ratio_E=E_cmp / th["energy"] if th["energy"] else nan)


# ---------------------------------------------------------------- correlation through skin thickness

FIT_KINDS = {"mean": "Constant (mean)", "linear": "Linear  r = a + b·t", "power": "Power law  r = a·t^b"}


def fit_thickness(t, r, kind="linear") -> dict | None:
    """Fit test/theory ratios r against total skin thickness t (mm). Falls back to the mean when the data cannot
    carry the requested fit (fewer than 2 thicknesses; power law needs positive values). None without data."""
    t, r = np.asarray(t, float), np.asarray(r, float)
    ok = np.isfinite(t) & np.isfinite(r)
    t, r = t[ok], r[ok]
    n = len(t)
    if n == 0:
        return None
    use = kind
    distinct = len(np.unique(np.round(t, 6)))
    if use in ("linear", "power") and distinct < 2:
        use = "mean"
    if use == "power" and (np.any(t <= 0) or np.any(r <= 0)):
        use = "mean"
    if use == "linear":
        b, a = np.polyfit(t, r, 1)
        f = lambda x, a=a, b=b: a + b * np.asarray(x, float)
        eq = f"r = {a:.4g} {'+' if b >= 0 else '−'} {abs(b):.4g}·t"
    elif use == "power":
        b, la = np.polyfit(np.log(t), np.log(r), 1)
        a = math.exp(la)
        f = lambda x, a=a, b=b: a * np.asarray(x, float) ** b
        eq = f"r = {a:.4g}·t^{b:.4g}"
    else:
        a, b = float(r.mean()), 0.0
        f = lambda x, a=a: np.full_like(np.asarray(x, float), a, dtype=float)
        eq = f"r = {a:.4g}"
    res = r - f(t)
    ss_tot = float(((r - r.mean()) ** 2).sum())
    r2 = 1 - float((res ** 2).sum()) / ss_tot if use != "mean" and ss_tot > 0 else float("nan")
    sd = float(np.sqrt((res ** 2).sum() / (n - (1 if use == "mean" else 2)))) if n > (1 if use == "mean" else 2) else float("nan")
    return dict(kind=use, requested=kind, a=float(a), b=float(b), n=n, r2=r2, sd=sd, tmin=float(t.min()), tmax=float(t.max()), eq=eq, f=f)


def eval_fit(fit: dict, t: float) -> tuple[float, bool]:
    """Fit value at thickness t, clamped to the tested thickness range. Returns (value, clamped)."""
    x = min(max(float(t), fit["tmin"]), fit["tmax"])
    return float(fit["f"](x)), x != float(t)


# ---------------------------------------------------------------- import

def parse_table(text: str):
    """Parse delimited numeric text (CSV/TSV/semicolon/space; decimal comma accepted). Returns (header, ndarray)."""
    lines = [l for l in text.splitlines() if l.strip()]
    if not lines:
        raise ValueError("File is empty.")
    sample = "\n".join(lines[:50])
    # semicolon / tab files may use a decimal comma, so they win over a comma
    delim = next((c for c in (";", "\t", ",") if c in sample), None)
    header, rows = None, []
    for l in lines:
        parts = [x.strip().strip('"') for x in (l.split(delim) if delim else l.split())]
        if delim in (";", "\t"):
            parts = [x.replace(",", ".") for x in parts]
        try:
            vals = [float(x) for x in parts if x != ""]
            if vals:
                rows.append(vals)
        except ValueError:
            if not rows:
                header = parts
    if not rows:
        raise ValueError("No numeric rows found.")
    ncol = min(len(r) for r in rows)
    return header, np.array([r[:ncol] for r in rows])


UNIT_D = {"mm": 1.0, "m": 1000.0, "in": 25.4, "µm": 1e-3}
UNIT_P = {"N": 1.0, "kN": 1000.0, "lbf": 4.44822, "kgf": 9.80665}
UNIT_T = {"s": 1.0, "ms": 1e-3, "min": 60.0, "h": 3600.0}
MAX_PTS = 2000


def select_columns(a, d_col=0, P_col=1, d_unit="mm", P_unit="N", negate=False, t_col=None, t_unit="s", neg_d=None, neg_P=None, row0=1, row1=0):
    """Select the curve from a parsed numeric table.

    Columns d_col / P_col / t_col (0-based; t_col None = no time). Rows row0…row1 (1-based, inclusive; row1 = 0 → to the
    end) select part of the record. Signs: neg_d / neg_P flip displacement / load; if both are None, `negate` flips both,
    and a load that is mostly negative is flipped automatically (old behaviour)."""
    cols = [d_col, P_col] + ([t_col] if t_col is not None else [])
    if max(cols) >= a.shape[1]:
        raise ValueError(f"File has only {a.shape[1]} numeric columns.")
    r0 = max(int(row0 or 1), 1) - 1
    r1 = int(row1 or 0) or len(a)
    a = a[r0:r1]
    if len(a) < 2:
        raise ValueError("The selected row range has fewer than two rows.")
    d, P = a[:, d_col] * UNIT_D[d_unit], a[:, P_col] * UNIT_P[P_unit]
    if neg_d is None and neg_P is None:
        if negate or (np.nanmax(np.abs(P)) == -np.nanmin(P)):
            d, P = -d, -P
    else:
        d = -d if neg_d else d
        P = -P if neg_P else P
    t = a[:, t_col] * UNIT_T[t_unit] if t_col is not None else None
    return dict(d=d, P=P, t=t)


def read_curve(text, d_col=0, P_col=1, d_unit="mm", P_unit="N", negate=False, t_col=None, t_unit="s", neg_d=None, neg_P=None, row0=1, row1=0):
    """Load-displacement curve from delimited text, with an optional time column (seconds) for video synchronisation.
    Returns dict(header, d, P, t) with t None when no time column is chosen."""
    header, a = parse_table(text)
    c = select_columns(a, d_col, P_col, d_unit, P_unit, negate, t_col, t_unit, neg_d, neg_P, row0, row1)
    return dict(c, header=header)


def curve_from_text(text, d_col=0, P_col=1, d_unit="mm", P_unit="N", negate=False, t_col=None, t_unit="s", **kw):
    c = read_curve(text, d_col, P_col, d_unit, P_unit, negate, t_col, t_unit, **kw)
    return c["header"], c["d"], c["P"]


def decimate(d, P, t=None, n=MAX_PTS):
    """At most n points (evenly spaced indices, the peak always kept). Returns lists (d, P, t or None)."""
    m = len(d)
    idx = np.arange(m) if m <= n else np.unique(np.concatenate([np.linspace(0, m - 1, n).astype(int), [int(np.argmax(P))]]))
    take = lambda a: [float(a[i]) for i in idx]
    return take(d), take(P), (take(t) if t is not None else None)


# ---------------------------------------------------------------- synthetic data (for demos / tests)

def synth_curve(k, P1, kind="3pb", n=220, toe=0.25, noise=0.01, seed=None, P2=None):
    """Synthetic load-displacement curve (clearly synthetic: a toe region, linear rise, softening, failure and tail)."""
    rng = np.random.default_rng(seed)
    d1 = P1 / k
    dmax = d1 * (2.2 if kind == "ps" else 1.6) + toe
    d = np.linspace(0, dmax, n)
    x = np.clip(d - toe, 0, None)
    # toe: quadratic pick-up
    Pe = np.where(d < toe, k * d * d / (2 * toe) * 0.5, k * (x + toe / 4))
    soft = 1 - 0.12 * np.clip(x / d1, 0, 1) ** 4
    P = Pe * soft
    ipk = np.argmax(d >= d1 + toe) or n - 1
    Ppk = P[ipk]
    after = d > d[ipk]
    if kind == "ps":
        P2 = P2 if P2 is not None else 0.75 * Ppk
        tail = Ppk * 0.45 + (P2 - Ppk * 0.45) * np.sin(np.clip((d - d[ipk]) / (dmax - d[ipk]), 0, 1) * math.pi) ** 1.5
    else:
        tail = Ppk * (0.35 + 0.1 * np.exp(-(d - d[ipk]) / (0.2 * d1)))
    P = np.where(after, tail, P)
    P = P * (1 + noise * rng.standard_normal(n))
    return d, np.maximum(P, 0)


def curve_to_csv(d, P, t=None) -> str:
    buf = io.StringIO()
    if t is not None:
        buf.write("time_s,displacement_mm,load_N\n")
        for c, a, b in zip(t, d, P):
            buf.write(f"{c:.4f},{a:.5f},{b:.3f}\n")
    else:
        buf.write("displacement_mm,load_N\n")
        for a, b in zip(d, P):
            buf.write(f"{a:.5f},{b:.3f}\n")
    return buf.getvalue()
