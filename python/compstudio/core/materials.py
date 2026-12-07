"""Material data model and built-in starter library.

Units: stiffness & strength in MPa, thickness in mm, density in g/cm^3 (plies/fibres/resins) or kg/m^3 (cores),
CTE in 1/K, CME (moisture swelling) in 1/(%M): strain per 1 % absorbed moisture by weight, e.g. 0.004 for
the transverse swelling of carbon/epoxy (0.4 per unit moisture fraction).

Built-in values are typical datasheet/handbook-level numbers for early design only. Replace them with your
supplier datasheets or coupon test results before signing anything off.

Materials are plain dicts so that projects serialise straight to JSON.
"""
from __future__ import annotations

import copy
import random
import string

PLY_FIELDS = [
    ("name", "Name", ""), ("kind", "Kind (ud/fabric)", ""),
    ("E1", "E1", "MPa"), ("E2", "E2", "MPa"), ("G12", "G12", "MPa"), ("nu12", "ν12", ""),
    ("G13", "G13", "MPa"), ("G23", "G23", "MPa"), ("t", "t ply", "mm"), ("rho", "ρ", "g/cm³"),
    ("Xt", "Xt", "MPa"), ("Xc", "Xc", "MPa"), ("Yt", "Yt", "MPa"), ("Yc", "Yc", "MPa"), ("S12", "S12", "MPa"),
    ("S23", "S23", "MPa"), ("ILSS", "ILSS", "MPa"), ("Sps", "τ punch", "MPa"),
    ("a1", "α1", "1/K"), ("a2", "α2", "1/K"), ("b1", "β1", "1/%M"), ("b2", "β2", "1/%M"),
    ("FAW", "FAW", "g/m²"), ("Vf", "Vf", ""), ("source", "Source", ""),
]
CORE_FIELDS = [
    ("name", "Name", ""), ("type", "Type (honeycomb/foam/balsa)", ""), ("rho", "ρ", "kg/m³"),
    ("Ec", "Ec (through-thickness)", "MPa"), ("GL", "G_L (ribbon)", "MPa"), ("GW", "G_W", "MPa"),
    ("FcU", "Fc crush", "MPa"), ("FsL", "Fs L", "MPa"), ("FsW", "Fs W", "MPa"), ("cell", "Cell size", "mm"),
    ("source", "Source", ""),
]
FIBER_FIELDS = [
    ("name", "Name", ""), ("E1", "E1f", "MPa"), ("E2", "E2f", "MPa"), ("G12", "G12f", "MPa"), ("nu12", "ν12f", ""),
    ("G23", "G23f", "MPa"), ("a1", "α1f", "1/K"), ("a2", "α2f", "1/K"), ("rho", "ρf", "g/cm³"), ("Xt", "Xtf", "MPa"),
]
MATRIX_FIELDS = [
    ("name", "Name", ""), ("E", "Em", "MPa"), ("nu", "νm", ""), ("a", "αm", "1/K"), ("rho", "ρm", "g/cm³"),
    ("Xt", "Xt m", "MPa"), ("Xc", "Xc m", "MPa"), ("S", "S m", "MPa"), ("b", "βm", "1/%M"),
]

BUILTIN_PLIES = [
    dict(id="ply-t700-ud", name="T700 / epoxy UD prepreg (150 gsm)", kind="ud",
         E1=132000, E2=9000, G12=4800, nu12=0.3, G13=4800, G23=3200, t=0.15, rho=1.55,
         Xt=2150, Xc=1200, Yt=50, Yc=200, S12=80, S23=70, ILSS=80, Sps=120,
         a1=-0.3e-6, a2=30e-6, b1=0, b2=0.004, FAW=150, Vf=0.58,
         source="Typical T700S/epoxy prepreg handbook values", builtIn=True),
    dict(id="ply-im7-8552", name="IM7 / 8552 UD prepreg", kind="ud",
         E1=161000, E2=11400, G12=5170, nu12=0.32, G13=5170, G23=3980, t=0.131, rho=1.57,
         Xt=2560, Xc=1590, Yt=73, Yc=185, S12=90, S23=57, ILSS=120, Sps=130,
         a1=-0.1e-6, a2=29e-6, b1=0, b2=0.005, FAW=190, Vf=0.57,
         source="Published IM7/8552 B-basis-level averages (approx.)", builtIn=True),
    dict(id="ply-t300-twill", name="T300 3K 2x2 twill / epoxy prepreg (200 gsm)", kind="fabric",
         E1=60000, E2=60000, G12=4500, nu12=0.05, G13=4000, G23=4000, t=0.22, rho=1.5,
         Xt=650, Xc=550, Yt=650, Yc=550, S12=95, S23=60, ILSS=60, Sps=110,
         a1=2.5e-6, a2=2.5e-6, b1=0.002, b2=0.002, FAW=200, Vf=0.52,
         source="Typical woven carbon prepreg values", builtIn=True),
    dict(id="ply-t700-ud-300", name="T700 / epoxy UD prepreg (300 gsm)", kind="ud",
         E1=130000, E2=8800, G12=4600, nu12=0.3, G13=4600, G23=3100, t=0.3, rho=1.55,
         Xt=2100, Xc=1150, Yt=48, Yc=195, S12=78, S23=68, ILSS=78, Sps=115,
         a1=-0.3e-6, a2=30e-6, b1=0, b2=0.004, FAW=300, Vf=0.57,
         source="Typical T700S/epoxy prepreg handbook values", builtIn=True),
    dict(id="ply-eglass-ud", name="E-glass / epoxy UD", kind="ud",
         E1=39000, E2=8600, G12=3800, nu12=0.28, G13=3800, G23=3000, t=0.2, rho=2.0,
         Xt=1080, Xc=620, Yt=39, Yc=128, S12=89, S23=60, ILSS=60, Sps=90,
         a1=7e-6, a2=21e-6, b1=0, b2=0.006, FAW=300, Vf=0.55,
         source="Daniel & Ishai / Tsai textbook values", builtIn=True),
    dict(id="ply-eglass-woven", name="E-glass 7781 woven / epoxy", kind="fabric",
         E1=22000, E2=21000, G12=4000, nu12=0.13, G13=3500, G23=3500, t=0.23, rho=1.85,
         Xt=400, Xc=360, Yt=380, Yc=340, S12=70, S23=50, ILSS=45, Sps=80,
         a1=12e-6, a2=12e-6, b1=0.0025, b2=0.0025, FAW=300, Vf=0.48,
         source="Typical 7781 glass prepreg values", builtIn=True),
    dict(id="ply-aramid-woven", name="Kevlar 49 woven / epoxy", kind="fabric",
         E1=30000, E2=30000, G12=2000, nu12=0.08, G13=1800, G23=1800, t=0.25, rho=1.33,
         Xt=500, Xc=150, Yt=500, Yc=150, S12=45, S23=35, ILSS=30, Sps=70,
         a1=-2e-6, a2=-2e-6, b1=0.003, b2=0.003, FAW=170, Vf=0.5,
         source="Typical aramid fabric values (anti-intrusion layers)", builtIn=True),
]

BUILTIN_CORES = [
    dict(id="core-al-3.1", name='Al 5052 honeycomb 3/16"-0.001 (50 kg/m³)', type="honeycomb", rho=50, Ec=517, GL=310, GW=152,
         FcU=2.0, FsL=1.45, FsW=0.90, cell=4.8, source="Typical Al 5052 honeycomb datasheet (stabilised compression)", builtIn=True),
    dict(id="core-al-4.4", name='Al 5052 honeycomb 1/8"-0.0010 (70 kg/m³)', type="honeycomb", rho=72, Ec=1000, GL=483, GW=214,
         FcU=3.9, FsL=2.3, FsW=1.5, cell=3.2, source="Typical Al 5052 honeycomb datasheet", builtIn=True),
    dict(id="core-al-6.1", name='Al 5052 honeycomb 1/8"-0.0015 (98 kg/m³)', type="honeycomb", rho=98, Ec=1650, GL=655, GW=262,
         FcU=6.0, FsL=3.4, FsW=2.1, cell=3.2, source="Typical Al 5052 honeycomb datasheet", builtIn=True),
    dict(id="core-nomex-48", name='Aramid (Nomex) honeycomb 1/8" 48 kg/m³', type="honeycomb", rho=48, Ec=138, GL=40, GW=25,
         FcU=2.24, FsL=1.21, FsW=0.69, cell=3.2, source="Typical HRH-10-1/8-3.0 datasheet", builtIn=True),
    dict(id="core-nomex-64", name='Aramid (Nomex) honeycomb 1/8" 64 kg/m³', type="honeycomb", rho=64, Ec=190, GL=55, GW=33,
         FcU=3.9, FsL=1.85, FsW=0.97, cell=3.2, source="Typical HRH-10-1/8-4.0 datasheet", builtIn=True),
    dict(id="core-pmi-51", name="PMI foam 52 kg/m³ (Rohacell 51 WF class)", type="foam", rho=52, Ec=75, GL=24, GW=24,
         FcU=0.8, FsL=0.8, FsW=0.8, cell=None, source="Typical PMI foam datasheet", builtIn=True),
    dict(id="core-pmi-71", name="PMI foam 75 kg/m³ (Rohacell 71 WF class)", type="foam", rho=75, Ec=105, GL=42, GW=42,
         FcU=1.7, FsL=1.3, FsW=1.3, cell=None, source="Typical PMI foam datasheet", builtIn=True),
    dict(id="core-pvc-80", name="PVC foam 80 kg/m³ (H80 class)", type="foam", rho=80, Ec=95, GL=27, GW=27,
         FcU=1.4, FsL=1.15, FsW=1.15, cell=None, source="Typical cross-linked PVC foam datasheet", builtIn=True),
]

BUILTIN_FIBERS = [
    dict(id="fib-t700", name="T700S carbon", E1=230000, E2=15000, G12=27000, nu12=0.2, G23=7000, a1=-0.38e-6, a2=10e-6, rho=1.8, Xt=4900, builtIn=True),
    dict(id="fib-t300", name="T300 carbon", E1=230000, E2=15000, G12=15000, nu12=0.2, G23=7000, a1=-0.41e-6, a2=10e-6, rho=1.76, Xt=3530, builtIn=True),
    dict(id="fib-m40j", name="M40J carbon", E1=377000, E2=6000, G12=20000, nu12=0.2, G23=4000, a1=-0.83e-6, a2=10e-6, rho=1.77, Xt=4400, builtIn=True),
    dict(id="fib-eglass", name="E-glass", E1=73000, E2=73000, G12=30000, nu12=0.22, G23=30000, a1=5e-6, a2=5e-6, rho=2.58, Xt=2400, builtIn=True),
    dict(id="fib-k49", name="Kevlar 49", E1=124000, E2=5400, G12=2900, nu12=0.36, G23=2000, a1=-4e-6, a2=59e-6, rho=1.44, Xt=3600, builtIn=True),
]

BUILTIN_MATRICES = [
    dict(id="mat-epoxy", name="Epoxy (generic 120°C cure)", E=3500, nu=0.35, a=55e-6, rho=1.2, Xt=80, Xc=120, S=60, b=0.0033, builtIn=True),
    dict(id="mat-toughened", name="Toughened epoxy (8552 class)", E=4670, nu=0.37, a=52e-6, rho=1.3, Xt=121, Xc=200, S=90, b=0.0033, builtIn=True),
    dict(id="mat-vinylester", name="Vinyl ester", E=3300, nu=0.35, a=65e-6, rho=1.12, Xt=80, Xc=120, S=50, b=0.003, builtIn=True),
]


def uid(prefix: str) -> str:
    return prefix + "-" + "".join(random.choices(string.ascii_lowercase + string.digits, k=7))


def clone(m: dict, **patch) -> dict:
    out = copy.deepcopy(m)
    out.pop("builtIn", None)
    out.update(patch)
    return out


# ---------------------------------------------------------------- user-editable seed cores
# Plascore PAMG-XR1 5056 aluminium honeycomb, datasheet Rev 4.6.2021 (tested at 0.625" T per AMS-STD-401, room temperature).
# Columns: cell (in), cell (mm), density (pcf), density (kg/m³), Fc bare typ/min (psi), Fs L typ/min (psi), G L typ (ksi),
#          Fs W typ/min (psi), G W typ (ksi) — transcribed as printed.
_PAMG5056 = [
    ('1/8', 3.2, 3.1, 50, 350, 260, 283, 200, 50, 147, 110, 23),
    ('1/8', 3.2, 4.5, 72, 690, 500, 431, 350, 80, 251, 205, 34),
    ('1/8', 3.2, 6.1, 98, 1150, 825, 737, 525, 120, 403, 305, 50),
    ('1/8', 3.2, 8.1, 130, 1753, 1300, 880, 740, 160, 530, 440, 60),
    ('3/16', 4.8, 2.0, 32, 198, 120, 154, 105, 34, 95, 50, 17),
    ('3/16', 4.8, 3.1, 50, 400, 260, 277, 200, 50, 157, 110, 26),
    ('3/16', 4.8, 4.4, 70, 675, 490, 401, 340, 85, 237, 198, 37),
    ('3/16', 4.8, 5.7, 91, 1000, 735, 532, 480, 108, 330, 280, 48),
    ('5/32', 4.0, 2.6, 42, 267, 185, 194, 152, 41, 130, 80, 16),
    ('5/32', 4.0, 3.8, 61, 511, 375, 342, 272, 60, 195, 155, 30),
    ('1/4', 6.4, 1.6, 26, 122, 80, 105, 78, 21, 70, 38, 9.5),
    ('1/4', 6.4, 2.3, 37, 248, 155, 170, 130, 37, 108, 62, 18),
    ('1/4', 6.4, 3.4, 54, 426, 315, 296, 230, 52, 161, 130, 22),
    ('1/4', 6.4, 4.3, 69, 650, 465, 374, 325, 78, 220, 190, 29),
    ('1/4', 6.4, 5.2, 83, 840, 645, 423, 425, 84, 306, 245, 32),
    ('3/8', 9.6, 1.0, 16, 55, 35, 55, 45, 13, 35, 25, 6.1),
    ('3/8', 9.6, 1.6, 26, 118, 80, 113, 78, 21, 64, 38, 9.5),
    ('3/8', 9.6, 2.3, 37, 230, 155, 170, 130, 32, 95, 62, 15),
    ('3/8', 9.6, 3.0, 48, 380, 250, 245, 190, 60, 145, 100, 19),
]
_PSI = 0.006894757  # MPa
_KSI = 6.894757  # MPa


def _ec_estimate(rho):
    """Through-thickness modulus is NOT on the datasheet: estimated from the Al 5052 built-ins (Ec ≈ 517·(ρ/50)^1.75 MPa)."""
    return round(517 * (rho / 50) ** 1.75)


def _pamg(cell_in, cell_mm, pcf, rho, fct, fcm, fslt, fslm, gl, fswt, fswm, gw):
    return dict(
        id=f"core-pamg5056-{cell_in.replace('/', '')}-{pcf}", name=f'PAMG-XR1 5056 honeycomb {cell_in}"-{pcf} ({rho} kg/m³)', type="honeycomb",
        rho=rho, Ec=_ec_estimate(rho), GL=round(gl * _KSI, 1), GW=round(gw * _KSI, 1),
        FcU=round(fcm * _PSI, 3), FsL=round(fslm * _PSI, 3), FsW=round(fswm * _PSI, 3), cell=cell_mm,
        source=(f"Plascore PAMG-XR1 5056 datasheet Rev 4.6.2021, 0.625\" T, AMS-STD-401, RT. Strengths = MINIMUM values "
                f"(typical: Fc {fct * _PSI:.2f}, Fs L {fslt * _PSI:.2f}, Fs W {fswt * _PSI:.2f} MPa); Fc is bare compression. "
                f"G = typical. Ec not on the datasheet — estimated from Al 5052 data, replace with supplier/test value."),
        builtIn=False)


SEED_CORES = [_pamg(*row) for row in _PAMG5056]

# Swelling coefficients were once entered per unit moisture fraction (0.4) although ΔM is entered in % (needs 0.004).
BETA_FIX_TAG = "beta-per-percent-2026-11"
BETA_MAX = 0.05  # 1/%M; real values are ≤ ~0.01, so anything above this is the old per-fraction value


def fix_beta(m: dict, keys) -> bool:
    """Divide swelling coefficients above BETA_MAX by 100. Returns True if anything changed."""
    hit = False
    for k in keys:
        v = m.get(k)
        if isinstance(v, (int, float)) and abs(v) > BETA_MAX:
            m[k] = v / 100
            hit = True
    if hit and "source" in m:
        m["source"] = (m.get("source") or "") + " [β ÷ 100: unit fix to 1/%M]"
    return hit
SEED_TAG = "plascore-pamg-xr1-5056-rev2021"
