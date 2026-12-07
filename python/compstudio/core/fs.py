"""Formula Student / FSAE monocoque sandwich-panel toolkit.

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
# Starting values only: tube geometry, tube count, panel height and perimeter-shear requirement are entered by the user per zone.
DEFAULT_ZONES = [
    dict(id="fbh", name="Front Bulkhead", od=25.0, wall=1.75, tubeCount=1, welded=False, perimeterShearReq=4000, heightMm=275, areaM2=0.09, note=""),
    dict(id="fbhs", name="Front Bulkhead Support", od=25.0, wall=1.5, tubeCount=3, welded=False, perimeterShearReq=4000, heightMm=275, areaM2=0.35,
         note="Per side"),
    dict(id="sis", name="Side Impact Structure", od=25.0, wall=1.75, tubeCount=2, welded=False, perimeterShearReq=7500, heightMm=320, areaM2=0.5,
         note="Per side; vertical side wall"),
    dict(id="mhbs", name="Main Hoop Bracing Support", od=25.0, wall=1.5, tubeCount=1, welded=False, perimeterShearReq=0, heightMm=200, areaM2=0.15, note=""),
    dict(id="floor", name="Side Impact Floor (half floor)", od=25.0, wall=1.75, tubeCount=1, welded=False, perimeterShearReq=7500, heightMm=275, areaM2=0.6,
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


def evaluate_zone(z: dict, s: SandwichInput, span, kd=None, perimeter_mode="minSkin", d_punch=25.0, area=None):
    """SES equivalency of one layup in zone z (area in m² for the mass; default z["areaM2"])."""
    p = sandwich_props(s)
    base = baseline_3pt(z, span)
    panel = panel_3pt(s, p, z["heightMm"], span, kd)
    per = perimeter_shear(p, s.top, s.bot, d_punch)
    pv = (per["minSkin"] if perimeter_mode == "minSkin" else per["combined"]) * float((kd or {}).get("perimeter", 1.0) or 1.0)
    ratios = dict(EI=panel["EI"] / base["EI"], strength=panel["Pfail"] / base["Pu"], energy=panel["energy"] / base["energy"],
                  perimeter=pv / z["perimeterShearReq"] if z["perimeterShearReq"] > 0 else None)
    ok = ratios["EI"] >= 1 and ratios["strength"] >= 1 and ratios["energy"] >= 1 and (ratios["perimeter"] is None or ratios["perimeter"] >= 1)
    return dict(zone=z, base=base, panel=panel, ratios=ratios, pass_=ok, mass=p.areal_mass * (z.get("areaM2", 0.0) if area is None else area), areal_mass=p.areal_mass,
                perimeter=per, props=p)


def correlate(pred_k, pred_P, test_k, test_P):
    return dict(stiffness=test_k / pred_k, strength=test_P / pred_P)


def insert_check(p: SandwichProps, core: dict, face_punch, d_pot, d_bolt, bearing, pull_load, shear_load, eta=0.5):
    """Potted insert screen: pull-out P = π D (t_face τ_ps + c Fs_core η); in-plane P = F_br d (t1 + t2)."""
    pull = math.pi * d_pot * (p.t1 * face_punch + p.c * min(core["FsL"], core["FsW"]) * eta)
    shear = bearing * d_bolt * (p.t1 + p.t2)
    return dict(pull=pull, shear=shear, SFpull=pull / pull_load, SFshear=shear / shear_load)


def optimise_zone(z, block, cores, span, max_blocks=4, c_min=10, c_max=35, c_step=2.5, ribbon="x", kd=None,
                  perimeter_mode="minSkin", d_punch=25.0):
    out = []
    for n in range(1, max_blocks + 1):
        face = list(block) * n
        for core in cores:
            c = c_min
            while c <= c_max + 1e-9:
                s = SandwichInput(face, face[::-1], core, c, ribbon)
                try:
                    out.append(dict(n=n, plies=len(face), core=core, c=round(c, 4),
                                    eval=evaluate_zone(z, s, span, kd, perimeter_mode, d_punch)))
                except Exception:
                    pass
                c += c_step
    passing = sorted([o for o in out if o["eval"]["pass_"]], key=lambda o: o["eval"]["areal_mass"])
    return passing, out
