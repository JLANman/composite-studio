"""Simplified Formula Student monocoque: a thin-walled sandwich tub described by cross-section stations.

Geometry
    x runs rearwards from the front bulkhead, y to the left, z up. Each station is a trapezoid
    (floor width wBot, top width wTop, height h, floor height z0). Consecutive stations bound a segment
    whose floor, two side walls and (optionally) top are sandwich panels. A segment without a top is an open
    (cockpit) section; it may have inward lips ("rim") along the top of the side walls. Bulkheads sit on stations.

Analyses (all linear, beam-like; see wiki 35)
    * mass, wetted panel area, CoG, area per FS zone
    * torsion: closed cells by Bredt-Batho, GJ = 4A²/∮ds/(Gt). Open runs by Vlasov with warping restrained by
      the bulkheads / closed neighbours, plus the shear flexibility of the side walls in the warping mechanism.
      Torsional stiffness between the front and rear torque points (free x positions, e.g. the suspension pick-ups),
      optionally in series with a rear frame. A segment that is only partly between them counts with that part of its length.
    * vertical bending: EI(x) from the face membrane stiffness of all walls, simply supported between the two
      torque points with a point load at a chosen x.
    * wall shear-flow safety factors for a design torque.

Idealisations: rigid bulkheads at every station, no cross-section distortion, perfect joints, linear elastic.
Real tubs are softer — use the correlation factor from a physical torsion test.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

import numpy as np

from .clt import LoadCase
from .failure import first_ply_failure


def default_monocoque() -> dict:
    return dict(
        stations=[
            dict(name="Front bulkhead", x=0, wBot=280, wTop=280, h=300, z0=120),
            dict(name="Front suspension", x=350, wBot=330, wTop=340, h=370, z0=70),
            dict(name="Front hoop", x=650, wBot=420, wTop=540, h=430, z0=40),
            dict(name="Cockpit mid", x=1000, wBot=600, wTop=700, h=410, z0=30),
            dict(name="Main hoop", x=1450, wBot=600, wTop=720, h=430, z0=30),
        ],
        segments=[
            dict(name="Nose box", floor="sw-gen", side="sw-gen", top="sw-gen", rim=0, floorZone="floor", sideZone="fbhs", topZone="fbhs"),
            dict(name="Footwell", floor="sw-gen", side="sw-sis", top="sw-gen", rim=0, floorZone="floor", sideZone="fbhs", topZone="fbhs"),
            dict(name="Cockpit front", floor="sw-gen", side="sw-sis", top="", rim=80, floorZone="floor", sideZone="sis", topZone=""),
            dict(name="Cockpit rear", floor="sw-gen", side="sw-sis", top="", rim=80, floorZone="floor", sideZone="sis", topZone=""),
        ],
        bulkheads=[
            dict(station=0, sandwich="sw-fbh", opening=0.0, zone="fbh", name="Front bulkhead"),
            dict(station=2, sandwich="sw-gen", opening=0.6, zone="", name="Front hoop bulkhead"),
            dict(station=4, sandwich="sw-gen", opening=0.3, zone="mhbs", name="Main hoop bulkhead"),
        ],
        frontTorqueX=350.0, rearTorqueX=1450.0,  # mm: where the torque is put in (front) and reacted (rear)
        rearFrameStiffness=0.0,  # Nm/deg, 0 = rigid
        designTorque=1500.0,  # N·m
        bendLoadX=900.0, bendLoad=2000.0,  # N at x
        adders=10.0,  # % non-structural mass (adhesive, inserts, potting, edge closeouts)
        torsionFactor=1.0,  # test / prediction from a torsion test (1 = uncorrected)
        measuredTorsion=0.0,
    )


def torque_points(mono: dict) -> tuple[float, float]:
    """Front and rear torque x positions (mm). Old projects store station indices (frontStation / rearStation)."""
    st = mono["stations"]
    if "frontTorqueX" in mono and "rearTorqueX" in mono:
        return float(mono["frontTorqueX"]), float(mono["rearTorqueX"])
    fi = min(max(int(mono.get("frontStation", 0)), 0), len(st) - 1)
    ri = min(max(int(mono.get("rearStation", len(st) - 1)), 0), len(st) - 1)
    return float(st[fi]["x"]), float(st[ri]["x"])


def migrate_monocoque(mono: dict) -> dict:
    """Station-index torque points → x positions (in place)."""
    if "frontTorqueX" not in mono or "rearTorqueX" not in mono:
        mono["frontTorqueX"], mono["rearTorqueX"] = torque_points({k: v for k, v in mono.items() if k not in ("frontTorqueX", "rearTorqueX")})
    mono.pop("frontStation", None)
    mono.pop("rearStation", None)
    return mono


@dataclass
class Wall:
    """Thin-walled panel property set from a sandwich (per unit width)."""
    sw: str
    Gt: float  # in-plane shear stiffness, N/mm (both faces)
    Et: float  # axial membrane stiffness along x, N/mm (both faces)
    D66: float  # twisting stiffness, N·mm
    areal_mass: float  # kg/m²
    h: float  # total thickness
    q_cap: float  # shear-flow capacity N/mm (first-ply failure of the faces)


def wall_from_props(sw_id, p) -> Wall:
    a66t, a66b = p.topL.A[2, 2], p.botL.A[2, 2]
    capT = first_ply_failure(p.topL, LoadCase(N=(0, 0, 1)), "maxStress", residual_as_prestress=False).SF
    capB = first_ply_failure(p.botL, LoadCase(N=(0, 0, 1)), "maxStress", residual_as_prestress=False).SF
    q_cap = min(capT * (a66t + a66b) / a66t, capB * (a66t + a66b) / a66b)
    return Wall(sw_id, a66t + a66b, 1 / p.topL.abd[0, 0] + 1 / p.botL.abd[0, 0], p.full.D[2, 2], p.areal_mass, p.h, q_cap)


def _corners(st):
    z0, h, wb, wt = st["z0"], st["h"], st["wBot"], st["wTop"]
    # BL, BR, TR, TL in (y, z); y positive to the left
    return np.array([[wb / 2, z0], [-wb / 2, z0], [-wt / 2, z0 + h], [wt / 2, z0 + h]], dtype=float)


def _lerp_station(a, b, f):
    return {k: (a[k] + (b[k] - a[k]) * f) if isinstance(a[k], (int, float)) else a[k] for k in a}


def section_walls(st, seg, walls: dict[str, Wall]):
    """Wall polyline elements [(p1, p2, Wall, role)] of the section at station-like dict st."""
    c = _corners(st)
    BL, BR, TR, TL = c
    out = [(BL, BR, walls[seg["floor"]], "floor"), (BR, TR, walls[seg["side"]], "side"), (TL, BL, walls[seg["side"]], "side")]
    if seg.get("top"):
        out.append((TR, TL, walls[seg["top"]], "top"))
    else:
        rim = float(seg.get("rim") or 0)
        if rim > 0:
            out.append((TR + np.array([rim, 0]), TR, walls[seg["side"]], "rim"))
            out.append((TL, TL - np.array([rim, 0]), walls[seg["side"]], "rim"))
    return out


def _ordered_open_polyline(st, seg, walls):
    """Single-branch polyline for an open section: lipL → TL → BL → BR → TR → lipR."""
    c = _corners(st)
    BL, BR, TR, TL = c
    rim = float(seg.get("rim") or 0)
    sW, fW = walls[seg["side"]], walls[seg["floor"]]
    pts, ws = [], []
    if rim > 0:
        pts.append(TL - np.array([rim, 0])); ws.append(sW)
    pts += [TL, BL, BR, TR]
    ws += [sW, fW, sW]
    if rim > 0:
        pts.append(TR + np.array([rim, 0])); ws.append(sW)
    return np.array(pts), ws


def polyline_open_props(P, ws):
    """Stiffness-weighted thin-walled open-section properties of a single-branch polyline P (n,2) in (y, z) with wall
    properties ws (n-1): EA, centroid, EIy, shear centre, EΓ (warping constant about the shear centre), GJ (St Venant)."""
    P = np.asarray(P, float)
    E = np.array([w.Et for w in ws])
    y, z = P[:, 0], P[:, 1]
    L = np.hypot(np.diff(y), np.diff(z))
    EA = float((E * L).sum())
    yc = float((E * L * (y[:-1] + y[1:]) / 2).sum() / EA)
    zc = float((E * L * (z[:-1] + z[1:]) / 2).sum() / EA)
    w0 = np.concatenate([[0], np.cumsum(y[:-1] * z[1:] - z[:-1] * y[1:])])  # 2×swept area, pole at origin
    dz, dy = z - z[0], y - y[0]

    def lin_int(f, g):  # ∫ f g dEA over piecewise linear f, g
        return float((E * L / 6 * (2 * f[:-1] * g[:-1] + f[:-1] * g[1:] + f[1:] * g[:-1] + 2 * f[1:] * g[1:])).sum())

    Y, Z = y - yc, z - zc
    # ω_S = w0 − yS·dz + zS·dy ; require ∫ω_S Y = ∫ω_S Z = 0
    M = np.array([[-lin_int(dz, Y), lin_int(dy, Y)], [-lin_int(dz, Z), lin_int(dy, Z)]])
    rhs = -np.array([lin_int(w0, Y), lin_int(w0, Z)])
    try:
        yS, zS = np.linalg.solve(M, rhs)
    except np.linalg.LinAlgError:  # straight / degenerate section
        yS, zS = yc, zc
    wS = w0 - yS * dz + zS * dy
    wS = wS - lin_int(wS, np.ones_like(wS)) / EA
    EG = max(lin_int(wS, wS), 0.0)
    GJ = float(sum(4 * w.D66 * l for w, l in zip(ws, L)))
    EIy = lin_int(Z, Z)
    return dict(EA=EA, yc=yc, zc=zc, EIy=EIy, yS=float(yS), zS=float(zS), EGamma=EG, GJ=GJ)


def open_section_props(st, seg, walls):
    """Open (cockpit) trapezoid section: polyline properties + the side-wall data for the warping shear spring."""
    P, ws = _ordered_open_polyline(st, seg, walls)
    out = polyline_open_props(P, ws)
    H = float(st["h"])
    B = float((st["wBot"] + st["wTop"]) / 2)
    slant = math.hypot(H, (st["wTop"] - st["wBot"]) / 2)
    out.update(B=B, H=H, Gt_side=walls[seg["side"]].Gt, slant=slant, q_cap_side=walls[seg["side"]].q_cap)
    return out


def closed_section_props(st, seg, walls):
    c = _corners(st)
    el = section_walls(st, seg, walls)
    A = 0.5 * abs(np.dot(c[:, 0], np.roll(c[:, 1], -1)) - np.dot(c[:, 1], np.roll(c[:, 0], -1)))
    lens = [float(np.hypot(*(p2 - p1))) for p1, p2, _w, _r in el]
    flex = sum(l / w.Gt for (_p1, _p2, w, _r), l in zip(el, lens))
    GJ = 4 * A * A / flex
    EA = sum(w.Et * l for (_p1, _p2, w, _r), l in zip(el, lens))
    zc = sum(w.Et * l * (p1[1] + p2[1]) / 2 for (p1, p2, w, _r), l in zip(el, lens)) / EA
    EIy = sum(w.Et * l * (((p1[1] + p2[1]) / 2 - zc) ** 2 + (p2[1] - p1[1]) ** 2 / 12) for (p1, p2, w, _r), l in zip(el, lens))
    T_cap = min(w.q_cap for _p1, _p2, w, _r in el) * 2 * A  # torque at first wall shear failure, N·mm
    return dict(A=A, GJ=GJ, EA=EA, zc=zc, EIy=EIy, q_unit=1 / (2 * A), T_cap=T_cap)


def _f_both(x):
    return x * x / 12 - x ** 4 / 120 if x < 0.05 else 1 - 2 * math.tanh(x / 2) / x


def _f_one(x):
    return x * x / 3 - 2 * x ** 4 / 15 if x < 0.05 else 1 - math.tanh(x) / x


@dataclass
class MonocoqueResult:
    segments: list = field(default_factory=list)
    runs: list = field(default_factory=list)
    k_tors: float = 0.0  # N·m/deg (idealised)
    k_tors_corr: float = 0.0  # × correlation factor, with rear frame
    k_bend: float = 0.0  # N/mm
    mass: float = 0.0
    mass_struct: float = 0.0
    area: float = 0.0
    cog: tuple = (0, 0, 0)
    by_sandwich: dict = field(default_factory=dict)
    by_zone: dict = field(default_factory=dict)
    by_zone_sw: dict = field(default_factory=dict)  # (zone, sandwich) -> area, mass
    profile: dict = field(default_factory=dict)
    panels: list = field(default_factory=list)  # 3D quads for plotting
    warnings: list = field(default_factory=list)


def _quad_area(p):
    return 0.5 * np.linalg.norm(np.cross(p[2] - p[0], p[3] - p[1]))


def analyse(mono: dict, walls: dict[str, Wall]) -> MonocoqueResult:
    st = mono["stations"]
    segs = mono["segments"]
    if len(st) < 2:
        raise ValueError("A monocoque needs at least two stations.")
    if len(segs) != len(st) - 1:
        raise ValueError(f"{len(st)} stations need {len(st) - 1} segments (have {len(segs)}).")
    xs = [s["x"] for s in st]
    if any(b <= a for a, b in zip(xs, xs[1:])):
        raise ValueError("Station x positions must increase from front to rear.")
    for s in segs:
        for k in ("floor", "side") + (("top",) if s.get("top") else ()):
            if s[k] not in walls:
                raise ValueError(f'Segment "{s["name"]}" uses an unknown sandwich ({s[k]}).')
    R = MonocoqueResult()
    bh_at = {int(b["station"]): b for b in mono.get("bulkheads", [])}

    # ---------- mass, area, panels ----------
    mass_tot = 0.0
    mom = np.zeros(3)

    def add_panel(quad, wall: Wall, label, zone, seg_i, frac=1.0):
        nonlocal mass_tot, mom
        a = _quad_area(quad) * frac / 1e6
        m = a * wall.areal_mass
        mass_tot += m
        mom += m * quad.mean(axis=0)
        R.area += a
        d = R.by_sandwich.setdefault(wall.sw, dict(area=0.0, mass=0.0))
        d["area"] += a; d["mass"] += m
        if zone:
            z = R.by_zone.setdefault(zone, dict(area=0.0, mass=0.0))
            z["area"] += a; z["mass"] += m
            zs = R.by_zone_sw.setdefault((zone, wall.sw), dict(area=0.0, mass=0.0))
            zs["area"] += a; zs["mass"] += m
        R.panels.append(dict(quad=quad, sw=wall.sw, label=label, zone=zone, seg=seg_i, areal_mass=wall.areal_mass))

    def p3(x, yz):
        return np.array([x, yz[0], yz[1]])

    for i, seg in enumerate(segs):
        a, b = st[i], st[i + 1]
        ca, cb = _corners(a), _corners(b)
        for (j0, j1, role, key, zkey) in ((0, 1, "Floor", "floor", "floorZone"), (1, 2, "Right side", "side", "sideZone"),
                                           (3, 0, "Left side", "side", "sideZone"), (2, 3, "Top", "top", "topZone")):
            if key == "top" and not seg.get("top"):
                continue
            q = np.array([p3(a["x"], ca[j0]), p3(a["x"], ca[j1]), p3(b["x"], cb[j1]), p3(b["x"], cb[j0])])
            add_panel(q, walls[seg[key]], f'{seg["name"]} · {role}', seg.get(zkey, ""), i)
        rim = float(seg.get("rim") or 0)
        if not seg.get("top") and rim > 0:
            for corner, sgn, role in ((2, 1, "Right rim"), (3, -1, "Left rim")):
                ia, ib = ca[corner], cb[corner]
                q = np.array([p3(a["x"], ia), p3(a["x"], ia + [sgn * rim, 0]), p3(b["x"], ib + [sgn * rim, 0]), p3(b["x"], ib)])
                add_panel(q, walls[seg["side"]], f'{seg["name"]} · {role}', seg.get("sideZone", ""), i)
    for k, bh in bh_at.items():
        if bh["sandwich"] not in walls or k >= len(st):
            R.warnings.append(f'Bulkhead "{bh.get("name")}" skipped (unknown sandwich or station).')
            continue
        s = st[k]
        c = _corners(s)
        q = np.array([p3(s["x"], c[j]) for j in range(4)])
        add_panel(q, walls[bh["sandwich"]], bh.get("name", "Bulkhead"), bh.get("zone", ""), -1, frac=1 - bh.get("opening", 0))
        R.panels[-1]["bulkhead"] = True
        R.panels[-1]["opening"] = bh.get("opening", 0)
    R.mass_struct = mass_tot
    R.mass = mass_tot * (1 + mono.get("adders", 0) / 100)
    R.cog = tuple(mom / mass_tot) if mass_tot else (0, 0, 0)

    # ---------- section properties along the tub ----------
    seg_out = []
    for i, seg in enumerate(segs):
        a, b = st[i], st[i + 1]
        l = b["x"] - a["x"]
        mid = _lerp_station(a, b, 0.5)
        if seg.get("top"):
            # Simpson over the segment for the torsional compliance (geometry varies linearly)
            pr = [closed_section_props(_lerp_station(a, b, f), seg, walls) for f in (0, 0.5, 1)]
            c_t = l / 6 * (1 / pr[0]["GJ"] + 4 / pr[1]["GJ"] + 1 / pr[2]["GJ"])
            pm = pr[1]
            seg_out.append(dict(i=i, name=seg["name"], x0=a["x"], x1=b["x"], l=l, closed=True, GJ=pm["GJ"], EIy=pm["EIy"], zc=pm["zc"],
                                A=pm["A"], c_tors=c_t, props=pm, mid=mid))
        else:
            pm = open_section_props(mid, seg, walls)
            seg_out.append(dict(i=i, name=seg["name"], x0=a["x"], x1=b["x"], l=l, closed=False, GJ=pm["GJ"], EIy=pm["EIy"], zc=pm["zc"],
                                EGamma=pm["EGamma"], props=pm, mid=mid))

    xf, xr = torque_points(mono)
    return _assemble(R, seg_out, set(bh_at), [s_["x"] for s_ in st], xf, xr, mono)


def _assemble(R: MonocoqueResult, seg_out: list, restrained: set, xb: list, xf: float, xr: float, mono: dict) -> MonocoqueResult:
    """Torsion (Bredt cells + Vlasov open runs), wall shear SF and bending from per-segment section properties.

    seg_out[i] spans boundary xb[i] → xb[i+1] and carries: closed, l, EIy, zc, props (closed: GJ, q_unit, T_cap, [c_tors];
    open: GJ, EGamma, B, slant, Gt_side, q_cap_side). `restrained` = boundary indices with a bulkhead (warping restraint).
    xf, xr: x of the front and rear torque points; a segment counts with the fraction of its length between them.
    """
    # group open segments into runs restrained by bulkheads / closed neighbours
    i = 0
    while i < len(seg_out):
        if seg_out[i]["closed"]:
            seg_out[i].setdefault("c_tors", seg_out[i]["l"] / seg_out[i]["props"]["GJ"])
            i += 1
            continue
        j = i
        while j + 1 < len(seg_out) and not seg_out[j + 1]["closed"]:
            j += 1
        run = seg_out[i:j + 1]
        l = sum(s["l"] for s in run)
        avg = lambda k: sum(s["props"][k] * s["l"] for s in run) / l
        GJ, EG = avg("GJ"), avg("EGamma")
        B, H, Gt = avg("B"), avg("slant"), avg("Gt_side")
        # free (unrestrained) warping at an end = no closed neighbour and no bulkhead on that boundary
        r0 = not (i > 0 and seg_out[i - 1]["closed"]) and (i not in restrained)
        r1 = not (j + 1 < len(seg_out) and seg_out[j + 1]["closed"]) and ((j + 1) not in restrained)
        mu_l = math.sqrt(GJ / EG) * l if EG > 0 else 1e9
        k_sv = GJ / l
        n_restr = (not r0) + (not r1)
        if n_restr == 2:
            k_vl = k_sv / _f_both(mu_l)
        elif n_restr == 1:
            k_vl = k_sv / _f_one(mu_l)
        else:
            k_vl = k_sv
        k_w = max(k_vl - k_sv, 0.0)
        k_s = Gt * H * B * B / (2 * l)
        k_run = k_sv + (1 / (1 / k_w + 1 / k_s) if k_w > 0 and k_s > 0 else 0.0)
        c_run = 1 / k_run
        for s in run:
            s["c_tors"] = c_run * s["l"] / l
            s["run"] = len(R.runs)
        R.runs.append(dict(first=i, last=j, l=l, GJ=GJ, EGamma=EG, mu_l=mu_l, restrained=n_restr, k_sv=k_sv, k_w=k_w, k_s=k_s,
                           k=k_run, B=B, H=H, name=f'{run[0]["name"]}…{run[-1]["name"]}'))
        if n_restr < 2:
            R.warnings.append(f'Open run "{run[0]["name"]}…{run[-1]["name"]}" has a free (unrestrained) end — add a bulkhead.')
        i = j + 1

    # ---------- torsion between the torque points ----------
    if not xf < xr:
        raise ValueError(f"The front torque point (x = {xf:g} mm) must be ahead of the rear torque point (x = {xr:g} mm).")
    if xf < xb[0] - 1e-6 or xr > xb[-1] + 1e-6:
        raise ValueError(f"The torque points must lie on the tub, between x = {xb[0]:g} and {xb[-1]:g} mm.")
    for s in seg_out:
        lo, hi = max(s["x0"], xf), min(s["x1"], xr)
        s["frac"] = max(hi - lo, 0.0) / s["l"]
        s["in_path"] = s["frac"] > 1e-9
        s["tx0"], s["tx1"] = (lo, hi) if s["in_path"] else (None, None)
    C = sum(s["c_tors"] * s["frac"] for s in seg_out)  # rad / (N·mm)
    for s in seg_out:
        s["share"] = s["c_tors"] * s["frac"] / C
        s["k_seg"] = (1 / s["c_tors"]) * math.pi / 180 / 1000  # N·m/deg
    k_ideal = (1 / C) * math.pi / 180 / 1000  # N·mm/rad → N·m/deg
    R.k_tors = k_ideal
    k = k_ideal * float(mono.get("torsionFactor", 1.0) or 1.0)
    kr = float(mono.get("rearFrameStiffness", 0) or 0)
    R.k_tors_corr = 1 / (1 / k + 1 / kr) if kr > 0 else k

    # ---------- shear flow SF under the design torque ----------
    T = float(mono.get("designTorque", 0)) * 1000  # N·mm
    for s in seg_out:
        if s["closed"]:
            s["q"] = T * s["props"]["q_unit"]
            s["SF_shear"] = s["props"]["T_cap"] / T if T > 0 else math.inf
        else:
            run = R.runs[s["run"]]
            # share of the torque carried by the warping mechanism → side-wall shear V = T_w / B
            Tw = T * (1 - run["k_sv"] / run["k"])
            q = Tw / run["B"] / run["H"]
            s["q"] = q
            s["SF_shear"] = s["props"]["q_cap_side"] / q if q > 0 else math.inf

    # ---------- vertical bending (SS between the torque points, point load) ----------
    x0, x1 = xf, xr
    xl = min(max(float(mono.get("bendLoadX", (x0 + x1) / 2)), x0 + 1e-6), x1 - 1e-6)
    xs_ = np.linspace(x0, x1, 400)
    EI = np.empty_like(xs_)
    for k_, x in enumerate(xs_):
        s = next((s for s in seg_out if s["x0"] <= x <= s["x1"] + 1e-9), seg_out[-1])
        EI[k_] = s["EIy"]
    Lb = x1 - x0
    a_ = xl - x0
    m = np.where(xs_ <= xl, (Lb - a_) / Lb * (xs_ - x0), a_ / Lb * (x1 - xs_))  # moment from unit load at xl
    delta_unit = np.trapezoid(m * m / EI, xs_)
    R.k_bend = 1 / delta_unit

    # ---------- profiles for plotting ----------
    xp, gj, twist, eiy = [], [], [], []
    th = 0.0
    for s in seg_out:
        gj_eff = s["l"] / s["c_tors"]
        # break points: segment ends and the torque points inside it; twist grows linearly between the torque points
        pts = sorted({s["x0"], s["x1"]} | ({s["tx0"], s["tx1"]} if s["in_path"] else set()))
        t0 = th
        for x in pts:
            if s["in_path"]:
                th = t0 + s["c_tors"] * T * (min(max(x, s["tx0"]), s["tx1"]) - s["tx0"]) / s["l"]
            xp.append(x); gj.append(gj_eff); eiy.append(s["EIy"]); twist.append(th)
    R.profile = dict(x=np.array(xp), GJ_eff=np.array(gj), EIy=np.array(eiy), twist_deg=np.degrees(np.array(twist)))
    R.segments = seg_out
    return R


def torsion_correlation(predicted_ideal: float, measured: float) -> float:
    """Correlation factor (measured / idealised prediction) from a physical torsion test, both in N·m/deg."""
    return measured / predicted_ideal if predicted_ideal > 0 else 1.0
