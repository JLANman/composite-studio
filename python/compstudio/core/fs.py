"""Formula Student / FSAE sandwich-panel toolkit (SES structural equivalency).

Structural-equivalency (SES-style) comparison of sandwich panels against baseline steel tubes,
3-point bend test prediction, perimeter shear, insert checks and a layup optimiser.

IMPORTANT: rule numbers, baseline tube sizes, required loads and material values below are DEFAULTS that reflect
commonly used FSAE / FS rule values. Rules change every season and differ between competitions (FSAE, FS Rules,
FS UK, FSAE Australasia...). Always check them against the rulebook and official SES template of the season you
are entering. Your SES must be backed by physical test results.
"""
from __future__ import annotations

import math

from .sandwich import SandwichInput, SandwichProps, sandwich_beam, sandwich_props

RULE_STEEL = dict(E=200000, yieldNonWelded=305, utsNonWelded=365, yieldWelded=180, utsWelded=300, rho=7.85)

# FS Rules 2027 v1.1, T 3.2.1 Table 2: minimum section of primary-structure steel tubes (wall mm, area mm², I mm⁴).
# Reference only (Assumptions & rules page); the SES zone equivalency uses the user's tube OD × wall.
RULE_TUBES = dict(
    hoops=dict(wall=2.0, A=173.0, I=11320.0, label="Main/front hoop, shoulder harness bar"),
    impact=dict(wall=1.2, A=119.0, I=8509.0, label="Impact structures, front bulkhead, roll hoop bracing, harness attachment"),
    support=dict(wall=1.2, A=91.0, I=6695.0, label="Front bulkhead support, main hoop bracing supports"),
)
# Starting values only: tube geometry, tube count and perimeter-shear requirement are entered by the user per zone;
# heightMm / areaM2 seed the first layup of a new project (panel heights belong to each layup).
DEFAULT_ZONES = [
    dict(id="fbh", name="Front Bulkhead", od=25.0, wall=1.75, tubeCount=1, welded=False, perimeterShearReq=4000, energyCheck=True, energyReq=0, heightMm=275, areaM2=0.09, note=""),
    dict(id="fbhs", name="Front Bulkhead Support", od=25.0, wall=1.5, tubeCount=3, welded=False, perimeterShearReq=4000, energyCheck=True, energyReq=0, heightMm=275, areaM2=0.35,
         note="Per side"),
    dict(id="sis", name="Side Impact Structure", od=25.0, wall=1.75, tubeCount=2, welded=False, perimeterShearReq=7500, energyCheck=True, energyReq=0, heightMm=320, areaM2=0.5,
         note="Per side; vertical side wall"),
    dict(id="mhbs", name="Main Hoop Bracing Support", od=25.0, wall=1.5, tubeCount=1, welded=False, perimeterShearReq=0, energyCheck=True, energyReq=0, heightMm=200, areaM2=0.15, note=""),
    dict(id="floor", name="Side Impact Floor (half floor)", od=25.0, wall=1.75, tubeCount=1, welded=False, perimeterShearReq=7500, energyCheck=True, energyReq=0, heightMm=275, areaM2=0.6,
         note=""),
]


def tube_props(od, wall, steel=RULE_STEEL, welded=False):
    """Baseline round steel tube from its outside diameter and wall."""
    di = od - 2 * wall
    I = math.pi / 64 * (od ** 4 - di ** 4)
    A = math.pi / 4 * (od ** 2 - di ** 2)
    c = od / 2
    sy = steel["yieldWelded"] if welded else steel["yieldNonWelded"]
    su = steel["utsWelded"] if welded else steel["utsNonWelded"]
    return dict(I=I, A=A, EI=steel["E"] * I, My=sy * I / c, Mu=su * I / c, mass_per_m=A * steel["rho"] / 1000, sy=sy, su=su)


def baseline_3pt(z: dict, L: float, steel=RULE_STEEL):
    """Baseline: n tubes in 3-point bending over span L (all quantities summed over tubes)."""
    t = tube_props(z["od"], z["wall"], steel, z.get("welded", False))
    n = z["tubeCount"]
    EI = n * t["EI"]
    k = 48 * EI / L ** 3
    Pu = 4 * n * t["Mu"] / L
    return dict(EI=EI, k=k, Py=4 * n * t["My"] / L, Pu=Pu, Mu=n * t["Mu"], energy=0.5 * Pu * Pu / k, mass_per_m=n * t["mass_per_m"], tube=t)


def panel_3pt(s: SandwichInput, p: SandwichProps, b, L, kd=None, pad=25.0):
    kd = kd or dict(stiffness=1.0, strength=1.0)
    r = sandwich_beam(s, p, b, L, 1000.0, "ss-center", pad)
    k = r["stiffness"] * kd["stiffness"]
    Pf = r["fail_load"] * kd["strength"]
    return dict(beam=r, k=k, EI=p.Dx * b * kd["stiffness"], Pfail=Pf, Mfail=Pf * L / 4, delta_fail=Pf / k,
                energy=0.5 * Pf * Pf / k, governing=r["governing"])


def punch_tau(layers) -> float:
    """Thickness-weighted punch shear strength of a face (Sps if given, else 1.3·S12)."""
    ts = sum(l.t for l, _ in layers)
    return sum((l.Sps if l.Sps else 1.3 * l.S12) * l.t for l, _ in layers) / ts


def perimeter_shear(p: SandwichProps, top, bot, d_punch=25.0, tau_override=None):
    """Perimeter (punch) shear: P = π · D_punch · t · τ_ps per skin."""
    tT = tau_override or punch_tau(top)
    tB = tau_override or punch_tau(bot)
    Pt = math.pi * d_punch * p.t1 * tT
    Pb = math.pi * d_punch * p.t2 * tB
    return dict(Ptop=Pt, Pbot=Pb, minSkin=min(Pt, Pb), combined=Pt + Pb, tauTop=tT, tauBot=tB)


def energy_requirement(z: dict, base: dict):
    """Energy [N·mm] a panel of zone z must absorb, or None when the zone does not check energy.
    z["energyCheck"] (default True) switches the check on; z["energyReq"] [J] > 0 is a fixed value (e.g. 65 J for the
    side impact structure), 0 / empty means the energy of the baseline tubes (½·Pu²/k)."""
    if not z.get("energyCheck", True):
        return None
    req = float(z.get("energyReq") or 0.0)
    return req * 1000.0 if req > 0 else base["energy"]


def _ok(ratios: dict) -> bool:
    return all(v is None or v >= 1 for v in ratios.values())


def evaluate_zone(z: dict, s: SandwichInput, span, kd=None, perimeter_mode="minSkin", d_punch=25.0, area=None, height=None):
    """Theoretical SES equivalency of one layup of panel height `height` [mm] in zone z (area in m² for the mass;
    default z["areaM2"]). The knock-downs kd scale the predicted stiffness, strength and perimeter shear."""
    h = float(height if height is not None else z.get("heightMm", 0.0))
    if h <= 0:
        raise ValueError("Panel height must be > 0 mm")
    p = sandwich_props(s)
    base = baseline_3pt(z, span)
    panel = panel_3pt(s, p, h, span, kd)
    per = perimeter_shear(p, s.top, s.bot, d_punch)
    pv = (per["minSkin"] if perimeter_mode == "minSkin" else per["combined"]) * float((kd or {}).get("perimeter", 1.0) or 1.0)
    e_req = energy_requirement(z, base)
    ratios = dict(EI=panel["EI"] / base["EI"], strength=panel["Pfail"] / base["Pu"], energy=panel["energy"] / e_req if e_req else None,
                  perimeter=pv / z["perimeterShearReq"] if z["perimeterShearReq"] > 0 else None)
    return dict(zone=z, height=h, span=float(span), base=base, panel=panel, ratios=ratios, pass_=_ok(ratios), energy_req=e_req,
                mass=p.areal_mass * (z.get("areaM2", 0.0) if area is None else area), areal_mass=p.areal_mass, perimeter=per, props=p, Pps=pv)


def tested_zone(z: dict, height, bend=None, b_test=275.0, L_test=400.0, punch=None):
    """SES equivalency of a tested panel scaled to panel height `height` [mm], compared at the panel's own test span
    L_test: the zone's baseline tubes are evaluated over the same span as the specimen was tested.

    bend: measured 3-point bend result dict(k [N/mm], P [N], E [N·mm]) of a specimen of width b_test over span L_test.
      Width scaling (beam width b → panel height h): EI = k·L_test³/48 · h/b_test, P = P_test · h/b_test,
      energy = E_test · h/b_test.
    punch: measured perimeter shear first-peak load [N] (compared directly with the zone's requirement).
    No knock-downs are applied. A quantity without a test is None in `values`, and the zone result is then not decided
    (pass_ None) unless another quantity already fails.
    """
    h, L = float(height), float(L_test)
    if h <= 0:
        raise ValueError("Panel height must be > 0 mm")
    if L <= 0 or float(b_test) <= 0:
        raise ValueError("Test span and specimen width must be > 0 mm")
    base = baseline_3pt(z, L)
    sw = h / float(b_test)
    vals = dict(EI=None, P=None, E=None, Pps=None)
    if bend:
        vals.update(EI=bend["k"] * L ** 3 / 48 * sw, P=bend["P"] * sw, E=bend["E"] * sw)
    if punch is not None:
        vals["Pps"] = float(punch)
    r = lambda v, ref: None if v is None else v / ref
    e_req = energy_requirement(z, base)
    ratios = dict(EI=r(vals["EI"], base["EI"]), strength=r(vals["P"], base["Pu"]), energy=r(vals["E"], e_req) if e_req else None,
                  perimeter=r(vals["Pps"], z["perimeterShearReq"]) if z["perimeterShearReq"] > 0 else None)
    need = ["EI", "strength"] + (["energy"] if e_req else []) + (["perimeter"] if z["perimeterShearReq"] > 0 else [])
    missing = [k for k in need if ratios[k] is None]
    if any(v is not None and v < 1 for v in ratios.values()):
        ok = False
    else:
        ok = None if missing else True
    return dict(zone=z, height=h, span=L, base=base, values=vals, ratios=ratios, pass_=ok, missing=missing, energy_req=e_req)


def correlate(pred_k, pred_P, test_k, test_P):
    return dict(stiffness=test_k / pred_k, strength=test_P / pred_P)


def insert_check(p: SandwichProps, core: dict, face_punch, d_pot, d_bear, bearing, pull_load, shear_load, eta=0.5):
    """Potted insert screen: pull-out P = π D_pot (t_face τ_ps + c Fs_core η); in-plane P = F_br d_bear (t1 + t2), where
    d_bear is the diameter that bears on the face skins (the metal insert's, or the bolt's without an insert)."""
    pull = math.pi * d_pot * (p.t1 * face_punch + p.c * min(core["FsL"], core["FsW"]) * eta)
    shear = bearing * d_bear * (p.t1 + p.t2)
    return dict(pull=pull, shear=shear, SFpull=pull / pull_load, SFshear=shear / shear_load)


def _frange(lo, hi, step):
    out, c = [], float(lo)
    while c <= hi + 1e-9:
        out.append(round(c, 4))
        c += step
    return out


def layup_search_size(n_options, n_min, n_max, n_cores, c_min, c_max, c_step) -> int:
    """Number of candidates optimise_layup evaluates."""
    from math import comb
    stacks = sum(comb(n_options + n - 1, n) if n_options else int(n == 0) for n in range(int(n_min), int(n_max) + 1))
    return stacks * n_cores * len(_frange(c_min, c_max, c_step))


def optimise_layup(z, outer, inner, options, n_min, n_max, cores, span, c_min=10, c_max=35, c_step=2.5, ribbon="x", kd=None,
                   perimeter_mode="minSkin", d_punch=25.0, height=None, max_candidates=30000, progress=None):
    """Exhaustive minimum-mass search for a symmetric sandwich panel (both faces equal, mirrored about the core).

    Each face, from the outer surface to the core, is   outer  +  middle  +  inner:
      outer / inner: fixed plies [(Lamina, angle)] — the face plies and the plies next to the core;
      middle: n_min…n_max items chosen with repetition from `options` [(label, [(Lamina, angle), ...])]
              (an item may be several plies, e.g. ±45). Only the combination is searched, not the order: the middle
              plies are stacked in the order of `options`, which barely changes the SES values of a sandwich face.
    cores: core dicts; core thickness from c_min to c_max in c_step.
    progress(done, total) is called now and then; when it returns False the search stops (cancelled).
    Returns (passing sorted by areal mass, all candidates); candidate = dict(combo=(option indices), n, plies, core, c, eval).
    """
    from itertools import combinations_with_replacement
    n_min, n_max = int(n_min), int(n_max)
    if n_max < n_min:
        raise ValueError("Max. middle plies must be ≥ min.")
    if not options and n_max > 0 and not outer and not inner:
        raise ValueError("Select at least one material and one ply angle, or fix some plies")
    size = layup_search_size(len(options), n_min, n_max if options else 0, len(cores), c_min, c_max, c_step)
    if size > max_candidates:
        raise ValueError(f"{size:,} candidates is too many (max. {max_candidates:,}). Select fewer materials, angles or cores, "
                         "fewer middle plies or a coarser core-thickness step.")
    out = []
    thick = _frange(c_min, c_max, c_step)
    for n in range(n_min, (n_max if options else 0) + 1):
        for combo in combinations_with_replacement(range(len(options)), n):
            face = list(outer) + [pl for i in combo for pl in options[i][1]] + list(inner)
            if not face:
                continue
            for core in cores:
                for c in thick:
                    if progress and len(out) % 50 == 0 and progress(len(out), size) is False:
                        raise InterruptedError("Search cancelled")
                    s = SandwichInput(face, face[::-1], core, c, ribbon)
                    try:
                        out.append(dict(combo=combo, n=n, plies=len(face), core=core, c=c,
                                        eval=evaluate_zone(z, s, span, kd, perimeter_mode, d_punch, height=height)))
                    except Exception:
                        pass
    passing = sorted([o for o in out if o["eval"]["pass_"]], key=lambda o: o["eval"]["areal_mass"])
    return passing, out
