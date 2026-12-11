"""Solver tests: closed-form checks for CLT, failure criteria, Ritz plate, sandwich, FS (SES) and test correlation."""
import math

import numpy as np
import pytest

from compstudio import project as prj
from compstudio.core import materials as M
from compstudio.core.clt import Lamina, LoadCase, build_laminate, classify, eng_constants, parse_layup, ply_to_lamina, solve_response, to_layup_code
from compstudio.core.failure import (CRITERIA, effort, failure_envelope, first_ply_failure, laminate_failure_body, laminate_sf_directions,
                                     ply_failure_body, progressive_failure, strength_ratio, MODES)
from compstudio.core.fs import DEFAULT_ZONES, baseline_3pt, evaluate_zone, tube_props
from compstudio.core.micromechanics import coupon_check, micromechanics, ply_thickness
from compstudio.core.plate import PlateInput, plate_buckling, plate_deflection, plate_vibration, section_from_laminate, ss_buckling_nx, ss_frequency
from compstudio.core.sandwich import SandwichInput, sandwich_beam, sandwich_props, sandwich_section, two_span
from compstudio.core.structures import bolted_joint, bonded_joint, carpet, open_hole_kt, tube_analysis
from compstudio.core import testdata as td

ISO = Lamina("al", "iso", False, 70000, 70000, 70000 / 2.6, 0.3, 70000 / 2.6, 70000 / 2.6, 0.5, 2.7, 300, 300, 300, 300, 170, 170, 23e-6, 23e-6)
CFRP = ply_to_lamina(M.BUILTIN_PLIES[0])
TWILL = ply_to_lamina(M.BUILTIN_PLIES[2])


def near(a, b, rel=1e-6):
    assert abs(a - b) / max(abs(b), 1e-30) < rel, (a, b)


# ---------------- layup codes ----------------
def test_layup_codes():
    assert parse_layup("[0/±45/90]s") == [0, 45, -45, 90, 90, -45, 45, 0]
    assert parse_layup("[0_2/90]") == [0, 0, 90]
    assert parse_layup("[(0/90)2/45]s") == [0, 90, 0, 90, 45, 45, 90, 0, 90, 0]
    assert parse_layup("[45/-45]3") == [45, -45] * 3
    assert parse_layup("[0/45/90*]s") == [0, 45, 90, 45, 0]
    a = [0, 45, -45, 90, 90, -45, 45, 0]
    assert parse_layup(to_layup_code(a)) == a


# ---------------- CLT ----------------
def test_isotropic_laminate():
    L = build_laminate([(ISO, a) for a in (0, 30, 60, 90)])
    e = eng_constants(L)
    near(e["Ex"], 70000); near(e["nuxy"], 0.3)
    near(L.D[0, 0], 70000 * 2 ** 3 / (12 * (1 - 0.09)))
    near(e["cteX"], 23e-6)
    assert np.abs(L.B).max() < 1e-6


def test_quasi_isotropic():
    L = build_laminate([(CFRP, a) for a in parse_layup("[0/45/-45/90]s")])
    c = classify(L)
    assert c["quasi_isotropic"] and c["symmetric"] and c["balanced"]
    e = eng_constants(L)
    near(e["Ex"], e["Ey"], 1e-9)


def test_unsymmetric_B():
    L1 = build_laminate([(CFRP, 0), (CFRP, 90)])
    L2 = build_laminate([(CFRP, 90), (CFRP, 0)])
    assert abs(L1.B[0, 0]) > 1
    near(L1.B[0, 0], -L2.B[0, 0])


def test_uniaxial_stress():
    L = build_laminate([(CFRP, 0), (CFRP, 0)])
    r = solve_response(L, LoadCase(N=(100, 0, 0)))
    near(r.plies[0].stress12[1, 0], 100 / L.h, 1e-9)


# ---------------- failure ----------------
@pytest.mark.parametrize("crit", [c for c, _ in CRITERIA])
def test_criteria_at_Xt_and_S(crit):
    sf, mode = strength_ratio(crit, np.array([CFRP.Xt, 0, 0]), np.zeros(3), CFRP)
    near(float(sf), 1, 1e-6)
    assert MODES[int(mode)] == "FT" or crit in ("tsaiHill", "tsaiWu")
    near(float(strength_ratio(crit, np.array([0, 0, CFRP.S12]), None, CFRP)[0]), 1, 1e-6)


def test_tsai_wu_Yc():
    near(float(effort("tsaiWu", np.array([0, -CFRP.Yc, 0]), CFRP)[0]), 1, 1e-9)


def test_bisection_matches_homogeneous_fast_path():
    s = np.array([800.0, 20.0, 30.0])
    tiny = np.array([0.0, 0.0, 1e-300])
    for c in ("maxStress", "tsaiHill", "puck"):
        fast = float(strength_ratio(c, s, None, CFRP)[0])
        slow = float(strength_ratio(c, s, tiny, CFRP)[0])
        near(fast, slow, 1e-6)


def test_fpf_and_progressive():
    layers = [(CFRP, a) for a in parse_layup("[0/45/-45/90]s")]
    L = build_laminate(layers)
    f = first_ply_failure(L, LoadCase(N=(1, 0, 0)), "tsaiWu")
    assert f.governing.angle == 90
    pf = progressive_failure(layers, LoadCase(N=(1, 0, 0)), "maxStress")
    assert pf.ultimate > pf.first_ply


def test_vectorised_directions_match_fpf():
    L = build_laminate([(CFRP, a) for a in parse_layup("[0/±45/90]s")])
    dirs = np.array([[1, 0, 0, 0, 0, 0], [0.3, -1, 0.5, 0, 0, 0], [0, 0, 0, 1, 0.2, 0]], float)
    sf, _ply, _m = laminate_sf_directions(L, dirs, "hashin")
    for k, d in enumerate(dirs):
        ref = first_ply_failure(L, LoadCase(N=tuple(d[:3]), M=tuple(d[3:])), "hashin", residual_as_prestress=False).SF
        near(sf[k], ref, 1e-6)


def test_failure_bodies():
    X, Y, Z, mode = ply_failure_body(CFRP, "maxStress", n_theta=25, n_phi=49)
    assert X.shape == (25, 49)
    assert np.nanmax(X) == pytest.approx(CFRP.Xt, rel=0.05)
    assert np.nanmin(X) == pytest.approx(-CFRP.Xc, rel=0.05)
    L = build_laminate([(CFRP, a) for a in parse_layup("[0/±45/90]s")])
    bx, by, bz, ply, m = laminate_failure_body(L, (0, 1, 2), "tsaiWu", n_theta=13, n_phi=25)
    assert np.isfinite(bx).all() and bx.max() > 0 > bx.min()
    x, y, _p, _m = failure_envelope(L, 0, 1, "tsaiWu", n=36)
    assert np.nanmax(x) > 0


# ---------------- plate ----------------
AL4 = build_laminate([(ISO.copy(t=1), 0)] * 4)
SEC = section_from_laminate(AL4)


def test_plate_buckling_ss():
    r = plate_buckling(PlateInput(400, 300, ["S"] * 4, SEC, "original", 7), [-1, 0, 0])
    ex = ss_buckling_nx(AL4.D, 400, 300)
    assert abs(r.SF - ex) / ex < 0.02


def test_plate_frequency_ss():
    r = plate_vibration(PlateInput(400, 300, ["S"] * 4, SEC, "original", 6))
    ex = ss_frequency(AL4.D, 400, 300, AL4.I0)
    assert abs(r.modes[0]["f"] - ex) / ex < 0.02


def test_plate_deflection_ss():
    r = plate_deflection(PlateInput(300, 300, ["S"] * 4, SEC, "original", 7), q=0.01)
    ex = 0.00406 * 0.01 * 300 ** 4 / AL4.D[0, 0]
    assert abs(abs(r.w_max) - ex) / ex < 0.02


def test_plate_clamped_stiffer():
    ss = plate_buckling(PlateInput(400, 300, ["S"] * 4, SEC, "original", 6), [-1, 0, 0])
    cc = plate_buckling(PlateInput(400, 300, ["C"] * 4, SEC, "original", 6), [-1, 0, 0])
    assert cc.SF > 1.5 * ss.SF


# ---------------- sandwich ----------------
FACE = [(TWILL, 0), (TWILL, 90)]
SW = SandwichInput(FACE, FACE[::-1], M.BUILTIN_CORES[0], 20, "x")
SP = sandwich_props(SW)


def test_sandwich_D():
    approx = SP.E1x * SP.t1 * SP.d ** 2 / 2
    assert abs(SP.Dx - approx) / approx < 0.01
    assert abs(SP.full.D[0, 0] * (1 - 0.0025) - SP.Dx) / SP.Dx < 0.05


def test_sandwich_beam_split():
    r = sandwich_beam(SW, SP, 275, 400, 1000, "ss-center")
    near(r["delta_bend"], 1000 * 400 ** 3 / (48 * SP.Dx * 275), 1e-9)
    near(r["delta_shear"], 1000 * 400 / (4 * SP.Sx * 275), 1e-9)


def test_two_span():
    D, U = 5e8, 1e5
    k = lambda L: 1 / (L ** 3 / (48 * D) + L / (4 * U))
    r = two_span(200, k(200), 400, k(400))
    near(r["D"], D); near(r["U"], U)


def test_sandwich_plate_shear_effect():
    r = plate_buckling(PlateInput(500, 400, ["S"] * 4, sandwich_section(SP), "original", 6), [-1, 0, 0])
    assert r.SF < r.SF_bend_only


# ---------------- Formula Student ----------------
def test_fs_tubes_and_zone():
    t = tube_props(25.4, 1.65)
    near(t["I"], math.pi / 64 * (25.4 ** 4 - 22.1 ** 4))
    assert baseline_3pt(DEFAULT_ZONES[2], 400)["EI"] > 0
    face = [(TWILL, a) for a in (0, 45, 0, 45)]
    e = evaluate_zone(DEFAULT_ZONES[2], SandwichInput(face, face[::-1], M.BUILTIN_CORES[0], 25, "x"), 400)
    assert e["ratios"]["EI"] > 0 and e["mass"] > 0


# ---------------- test data ----------------
def test_curve_processing_recovers_stiffness():
    k, P1 = 900.0, 9000.0
    d = np.linspace(0, 12, 300)
    toe = 0.4
    P = np.where(d < toe, 0, k * (d - toe))
    P = np.where(P > P1, P1 * 0.4, P)
    pr = td.analyse_curve(d, P, (0.1, 0.5))
    near(pr["k"], k, 1e-6)
    near(pr["d0"], toe, 1e-6)
    near(pr["Pmax"], P[np.argmax(P)], 1e-12)
    near(pr["energy"], 0.5 * pr["Pmax"] ** 2 / k, 0.02)


def test_evaluate_test_ratios():
    p = prj.default_project()
    s, sp = prj.sandwich(p, "sw-sis")
    th = td.theory_3pb(s, sp, 275, 400)
    d = np.linspace(0, th["d"] * 1.5, 400)
    Pc = np.minimum(th["k"] * 0.9 * d, th["P"] * 0.95)
    Pc[d > th["d"] * 1.2] *= 0.3
    r = td.evaluate_test(dict(type="3pb", kMethod="fit", params=dict(b=275, L=400, pad=25)), d, Pc, th)
    assert r["ratio_k"] == pytest.approx(0.9, rel=1e-3)
    assert r["ratio_P"] == pytest.approx(0.95, rel=1e-3)
    assert r["ratio_E"] == pytest.approx(0.95 ** 2 / 0.9, rel=0.02)  # E = P²/2k up to the peak


def test_fit_thickness():
    t = [1.0, 1.0, 2.0, 3.0]
    lin = td.fit_thickness(t, [0.7 + 0.1 * x for x in t], "linear")
    assert lin["kind"] == "linear" and lin["a"] == pytest.approx(0.7) and lin["b"] == pytest.approx(0.1) and lin["r2"] == pytest.approx(1.0)
    pw = td.fit_thickness(t, [0.8 * x ** 0.2 for x in t], "power")
    assert pw["kind"] == "power" and pw["a"] == pytest.approx(0.8) and pw["b"] == pytest.approx(0.2)
    mean = td.fit_thickness(t, [0.8, 1.0, 0.9, 0.9], "mean")
    assert mean["a"] == pytest.approx(0.9) and mean["b"] == 0
    one = td.fit_thickness([1.5, 1.5], [0.8, 1.0], "linear")  # one thickness only → mean
    assert one["kind"] == "mean" and one["a"] == pytest.approx(0.9)
    assert td.fit_thickness([], [], "linear") is None
    assert td.eval_fit(lin, 5.0) == (pytest.approx(1.0), True) and td.eval_fit(lin, 2.0) == (pytest.approx(0.9), False)


def test_correlation_through_skin_thickness_and_layup_knockdowns():
    from compstudio import testpanels as tp
    p = prj.default_project()
    gs = lambda sid: prj.sandwich(p, sid)
    lays = [s["id"] for s in p["sandwiches"]][:3]
    for i, sid in enumerate(lays):  # each layup: measured = f · theory with f growing with skin thickness
        pn = tp.new_panel(f"P{i}", sid)
        p["panels"].append(pn)
        for typ in ("3pb", "ps"):
            th = td.series_theory(tp.setup_for(p, pn, typ), gs)
            f = 0.6 + 0.1 * (gs(sid)[1].t1 + gs(sid)[1].t2)
            d = np.linspace(0, th["d"] * f * 2, 600)
            P = np.minimum(th["k"] * f * d, th["P_first"] * f)
            P[d > th["d"] * 1.3] *= 0.3
            pn["tests"][typ]["curve"] = dict(d=d.tolist(), P=P.tolist())
    tp.corr_settings(p)["setup"]["3pb"]["kMethod"] = "fit"
    rows = tp.correlation_rows(p, gs)
    assert len(rows) == 2 * len(lays) and all("error" not in r for r in rows)
    r0 = next(r for r in rows if r["test"] == "3pb")
    assert r0["ratio_k"] == pytest.approx(0.6 + 0.1 * r0["t_skin"], rel=2e-3) and r0["t_skin"] == pytest.approx(r0["t_out"] + r0["t_in"])
    fits = tp.thickness_fits(rows, "linear")
    if len({round(r["t_skin"], 6) for r in rows}) > 1:
        assert fits[("3pb", "ratio_P")]["b"] == pytest.approx(0.1, rel=0.02)
    # excluding a test removes it from the fit; every sandwich layup gets kd from the fit at its own skin thickness
    tp.set_excluded(p, rows[0]["panel"], "3pb", True)
    assert tp.correlation_rows(p, gs)[0]["excluded"] and tp.thickness_fits(tp.correlation_rows(p, gs), "linear")[("3pb", "ratio_k")]["n"] == len(lays) - 1
    tp.set_excluded(p, rows[0]["panel"], "3pb", False)
    import copy
    zones_before = copy.deepcopy(p["fs"]["zones"])
    kd = tp.layup_knockdowns(p, fits, gs)
    assert p["fs"]["zones"] == zones_before  # the SES zones are not an input
    assert [r["sandwich"] for r in kd] == [s["id"] for s in p["sandwiches"]] and set(kd[0]["kd"]) == {"stiffness", "strength", "perimeter"}
    assert sum(r["tests"] for r in kd) == 2 * len(lays)
    by = {r["sandwich"]: r["kd"] for r in kd}
    hit = tp.apply_knockdowns(p, kd)  # SES zones only as the target
    lay = next(l for z in p["fs"]["zones"] for l in z["layups"])
    assert hit and lay["kd"]["strength"] == pytest.approx(by[lay["sandwich"]]["strength"], abs=1e-4)


def test_corr_setup_taken_over_from_old_series():
    from compstudio import testpanels as tp
    p = prj.default_project()
    p.pop("corr", None)
    p["tests"] = [dict(id="s1", type="3pb", name="a", sandwich="sw-sis", panels=["x"], exclude=["x"], params=dict(b=300, L=500, pad=30),
                       kMethod="fit", window=[0.2, 0.5], drop=0.2)]
    c = tp.corr_settings(p)
    assert c["setup"]["3pb"]["params"] == dict(b=300, L=500, pad=30) and c["setup"]["3pb"]["kMethod"] == "fit"
    assert c["exclude"]["3pb"] == ["x"] and c["setup"]["ps"]["params"]["dPunch"] == 25 and c["fit"] == "linear"


def test_perimeter_shear_theory():
    p = prj.default_project()
    s, sp = prj.sandwich(p, "sw-sis")
    th = td.theory_ps(s, sp, 25, 32)
    assert th["k"] > 0 and th["P_first"] > 0 and th["P"] >= th["P_first"]
    assert abs(sum(th["parts"].values()) - 1) < 1e-9


def test_annular_plate_limit():
    """Small punch, SS edge → approaches point-load SS plate w = P a² (3+ν)/(16 π D (1+ν))."""
    D, nu, a = 1e6, 0.3, 100.0
    w = td._annular_plate_deflection(1.0, D, nu, 1e-3, a)
    ref = a * a * (3 + nu) / (16 * math.pi * D * (1 + nu))
    assert abs(w - ref) / ref < 1e-3


def test_parse_table_formats():
    h, a = td.parse_table("Disp (mm);Load (kN)\n0,0;0,0\n0,5;1,25\n1,0;2,5\n")
    assert h[0].startswith("Disp") and a[2, 1] == 2.5
    _h, d, P = td.curve_from_text("0\t0\n0.5\t1.2\n1\t2.4\n1.5\t3.6\n2\t4.8\n", P_unit="kN")
    assert P[-1] == 4800


# ---------------- misc ----------------
def test_misc():
    r = micromechanics(M.BUILTIN_FIBERS[0], M.BUILTIN_MATRICES[0], 0.6, "rom")
    near(r["E1"], 230000 * 0.6 + 3500 * 0.4)
    near(ply_thickness(200, 1.8, 0.5), 200 / 900)
    assert coupon_check(3, 100, 25, 1, 5, 200, 1.8, 1.2)["Vf"] > 0.3
    near(open_hole_kt(build_laminate([(ISO, 0)]).A), 3, 1e-6)
    v = carpet(CFRP, "Ex")[100][0][1]
    assert abs(v - CFRP.E1) / CFRP.E1 < 0.01
    L = build_laminate([(CFRP, a) for a in parse_layup("[0/±45/90]s")])
    t = tube_analysis(L, 20, 500, F=-1000, T=10000, M=50000, closed_ends=False)
    assert t["worst"]["SF"] > 0
    bj = bolted_joint(dict(L=L, Fbr=600, composite=True), dict(t=3, E=71000, Fbr=900, composite=False), False, 1, 2, 18, 24, 15, 24, 6, "ti64", 70, 1, 1, "tsaiWu")
    near(sum(bj["loads"]), bj["Frow"], 1e-6)
    bd = bonded_joint(L, "single", 800, 2500, 0.2, 25, 25, 5000, 30, 40)
    assert bd["tau_max"] > bd["tau_avg"]


def test_two_peak_perimeter_curve_uses_first_failure():
    """Perimeter shear: a second hump higher than the first peak must not pollute the stiffness fit."""
    d = np.linspace(0, 4, 400)
    k, P1 = 5000.0, 6000.0
    P = np.where(d <= P1 / k, k * d, 0.45 * P1 + 0.8 * P1 * np.sin(np.clip((d - P1 / k) / (4 - P1 / k), 0, 1) * np.pi) ** 1.5)
    pr = td.analyse_curve(d, P)
    assert pr["P_first"] == pytest.approx(P1, rel=0.01)
    assert pr["k"] == pytest.approx(k, rel=1e-3)
    assert pr["Pmax"] > pr["P_first"]


# ---------------- multiple layups per zone ----------------


def test_zone_layups_and_heights_migration():
    old = prj.default_project()
    z = old["fs"]["zones"][2]
    z.pop("layups"); z.update(sandwich="sw-sis", areaM2=0.42, heightMm=300, kd=dict(stiffness=0.9, strength=0.8))
    old["monocoque"] = dict(stations=[])  # the simplified monocoque was removed
    p = prj.migrate(old)
    lay = p["fs"]["zones"][2]["layups"]
    assert len(lay) == 1 and lay[0]["sandwich"] == "sw-sis" and lay[0]["areaM2"] == 0.42 and lay[0]["kd"]["stiffness"] == 0.9
    assert lay[0]["heights"] == [300.0] and lay[0]["testPanels"] is None  # zone panel height → layup heights
    assert "sandwich" not in p["fs"]["zones"][2] and "heightMm" not in p["fs"]["zones"][2] and "monocoque" not in p
    assert prj.migrate(p)["fs"] == p["fs"]  # runs once
    assert all(l["heights"] for z in prj.default_project()["fs"]["zones"] for l in z["layups"])


def test_tested_zone_scaling():
    """Measured 3PB of a b_t wide specimen over L_t, scaled to panel height h and compared with the tubes at L_t."""
    from compstudio.core import fs
    z = dict(fs.DEFAULT_ZONES[2], perimeterShearReq=7500)
    k, P, E = 900.0, 9000.0, 9000.0 ** 2 / (2 * 900.0)
    r = fs.tested_zone(z, 320, dict(k=k, P=P, E=E), b_test=275, L_test=500, punch=8000)
    sw = 320 / 275
    assert r["span"] == 500
    assert r["values"]["EI"] == pytest.approx(k * 500 ** 3 / 48 * sw)
    assert r["values"]["P"] == pytest.approx(P * sw) and r["values"]["E"] == pytest.approx(E * sw)
    base = fs.baseline_3pt(z, 500)  # the tubes over the panel's own test span
    assert r["base"]["Pu"] == pytest.approx(base["Pu"])
    assert r["ratios"]["strength"] == pytest.approx(P * sw / base["Pu"]) and r["ratios"]["perimeter"] == pytest.approx(8000 / 7500)
    assert r["pass_"] == all(v >= 1 for v in r["ratios"].values())
    with pytest.raises(ValueError):
        fs.tested_zone(z, 320, dict(k=k, P=P, E=E), L_test=0)
    # a missing perimeter-shear test leaves the result undecided unless something already fails
    big = fs.tested_zone(z, 320, dict(k=1e5, P=1e6, E=1e9))
    assert big["pass_"] is None and big["missing"] == ["perimeter"]
    assert fs.tested_zone(z, 320, dict(k=1.0, P=1.0, E=1.0))["pass_"] is False
    assert fs.tested_zone(dict(z, perimeterShearReq=0), 320, dict(k=1e5, P=1e6, E=1e9))["pass_"] is True
    # theory: one evaluation per height, EI ∝ height
    s = prj.sandwich_input(prj.default_project(), "sw-sis")
    e1, e2 = fs.evaluate_zone(z, s, 400, height=200), fs.evaluate_zone(z, s, 400, height=400)
    assert e2["panel"]["EI"] == pytest.approx(2 * e1["panel"]["EI"])
    with pytest.raises(ValueError):
        fs.evaluate_zone(z, s, 400, height=0)


def test_zone_energy_check_and_value():
    from compstudio.core import fs
    s = prj.sandwich_input(prj.default_project(), "sw-sis")
    z = dict(fs.DEFAULT_ZONES[2])
    tubes = fs.evaluate_zone(z, s, 400, height=320)
    assert tubes["energy_req"] == pytest.approx(tubes["base"]["energy"])  # 0 J = the baseline tubes (as before)
    j65 = fs.evaluate_zone(dict(z, energyReq=65), s, 400, height=320)
    assert j65["energy_req"] == 65000 and j65["ratios"]["energy"] == pytest.approx(j65["panel"]["energy"] / 65000)
    off = fs.evaluate_zone(dict(z, energyCheck=False, energyReq=1e9), s, 400, height=320)
    assert off["ratios"]["energy"] is None and off["energy_req"] is None
    t = fs.tested_zone(dict(z, energyCheck=False, perimeterShearReq=0), 320, dict(k=1e5, P=1e6, E=1.0))
    assert t["pass_"] is True and t["ratios"]["energy"] is None  # a tiny measured energy no longer matters
    assert fs.tested_zone(dict(z, energyReq=65, perimeterShearReq=0), 320, dict(k=1e5, P=1e6, E=1.0))["pass_"] is False
    m = prj.migrate(dict(prj.default_project(), fs=dict(prj.default_project()["fs"], zones=[
        {k: v for k, v in prj.default_project()["fs"]["zones"][2].items() if k not in ("energyCheck", "energyReq")}])))
    assert m["fs"]["zones"][0]["energyCheck"] is True and m["fs"]["zones"][0]["energyReq"] == 0


def test_optimise_layup_fixed_plies_materials_and_angles():
    from compstudio.core import fs
    from compstudio.core.clt import resolve_layers
    p = prj.default_project()
    L = lambda m, a: resolve_layers(dict(layers=[dict(mat=m, angle=a)]), p["plies"], p["cores"])[0]
    opts = [("0 UD", [L("ply-t700-ud", 0)]), ("±45 twill", [L("ply-t300-twill", 45), L("ply-t300-twill", -45)])]
    outer, inner = [L("ply-t300-twill", 45)], [L("ply-t300-twill", 0)]
    core = p["cores"][:1]
    assert fs.layup_search_size(2, 0, 3, 1, 10, 20, 5) == (1 + 2 + 3 + 4) * 3
    passing, allc = fs.optimise_layup(p["fs"]["zones"][2], outer, inner, opts, 0, 3, core, 400, 10, 20, 5, height=320)
    assert len(allc) == 30 and all(c["plies"] == 2 + sum(len(opts[i][1]) for i in c["combo"]) for c in allc)
    assert [c["eval"]["areal_mass"] for c in passing] == sorted(c["eval"]["areal_mass"] for c in passing)
    # the stack really is outer + middle + inner, mirrored about the core
    c = max(allc, key=lambda c: len(c["combo"]))
    face = outer + [pl for i in c["combo"] for pl in opts[i][1]] + inner
    ref = fs.evaluate_zone(p["fs"]["zones"][2], SandwichInput(face, face[::-1], c["core"], c["c"], "x"), 400, height=320)
    assert ref["panel"]["EI"] == pytest.approx(c["eval"]["panel"]["EI"])
    with pytest.raises(ValueError, match="too many"):
        fs.optimise_layup(p["fs"]["zones"][2], outer, inner, opts * 20, 0, 8, p["cores"], 400, height=320)
    with pytest.raises(InterruptedError):
        fs.optimise_layup(p["fs"]["zones"][2], outer, inner, opts, 0, 3, core, 400, height=320, progress=lambda d, t: False)


def test_insert_check_bears_on_metal_insert():
    from compstudio.core import fs
    s, sp = prj.sandwich(prj.default_project(), "sw-sis")
    r8 = fs.insert_check(sp, s.core, 110, 20, 8, 600, 15000, 15000)
    r12 = fs.insert_check(sp, s.core, 110, 20, 12, 600, 15000, 15000)
    assert r12["shear"] == pytest.approx(600 * 12 * (sp.t1 + sp.t2)) and r12["shear"] == pytest.approx(1.5 * r8["shear"])
    assert r12["pull"] == r8["pull"]  # pull-out depends on the potting Ø only


def test_ses_rows_theory_and_tested_panels():
    from compstudio import testpanels as tp
    from compstudio.ui.pages.fs import ses_rows, tested_candidates, zone_status
    p = prj.default_project()
    d = list(np.linspace(0, 5, 60)); P = [2000 * x for x in d]
    for n in ("T1", "T2", "T3"):
        pn = tp.new_panel(n, "sw-sis")
        pn["tests"]["3pb"]["curve"] = dict(d=d, P=P, source="")
        p["panels"].append(pn)
    t1, t2, t3 = p["panels"]
    tp.set_excluded(p, t3["id"], "3pb", True)
    z = p["fs"]["zones"][2]
    lay = z["layups"][0]
    lay.update(sandwich="sw-sis", heights=[275.0, 320.0])
    assert [on for _pn, on in tested_candidates(p, lay)] == [True, True, False]  # automatic: excluded panels unticked
    rows = [r for r in ses_rows(p) if r["layup"] is lay]
    assert [(r["height"], r["basis"], r["panel"] and r["panel"]["name"]) for r in rows] == [
        (275.0, "theory", None), (275.0, "test", "T1"), (275.0, "test", "T2"), (320.0, "theory", None), (320.0, "test", "T1"), (320.0, "test", "T2")]
    t320 = rows[4]["ev"]
    assert t320["values"]["EI"] == pytest.approx(rows[1]["ev"]["values"]["EI"] * 320 / 275)
    assert t320["missing"] == ["perimeter"] and t320["pass_"] in (None, False)  # no PS curve
    lay["testPanels"] = [t3["id"]]
    assert [r["panel"]["name"] for r in ses_rows(p) if r["layup"] is lay and r["basis"] == "test"] == ["T3", "T3"]
    lay["testPanels"] = []
    assert all(r["basis"] == "theory" for r in ses_rows(p) if r["layup"] is lay)
    st = zone_status(p)
    assert st[z["id"]]["test"] is None and isinstance(st[z["id"]]["theory"], bool)


def test_max_gradient_300_points():
    """Toe + linear + softening curve: the highest 2-point gradient ≥ 1 mm apart is the linear slope; brute force agrees."""
    rng = np.random.default_rng(1)
    d = np.linspace(0, 12, 5000)
    k = 950.0
    P = np.where(d < 0.6, 300 * d ** 2 / 0.6, 0)  # toe
    P = np.where(d >= 0.6, 180 + k * (d - 0.6), P)
    P = np.where(d > 7, P[np.searchsorted(d, 7)] + 200 * (d - 7), P)  # softening
    P = P + rng.normal(0, 3, len(d))
    g = td.max_gradient(d, P, 300, 1.0)
    pd_, pP, idx = td.pick_points(d, P, 300)
    assert len(pd_) == 300 and idx[0] == 0 and idx[-1] == len(d) - 1
    best = max((pP[j] - pP[i]) / (pd_[j] - pd_[i]) for i in range(300) for j in range(300) if pd_[j] - pd_[i] >= 1.0)
    near(g["k"], best, 1e-12)
    assert g["d2"] - g["d1"] >= 1.0
    assert g["k"] == pytest.approx(k, rel=0.02)
    pr = td.analyse_curve(d, P, method="gradient")
    near(pr["k"], g["k"], 1e-12)
    assert pr["grad"]["P1"] == pytest.approx(pr["k"] * pr["grad"]["d1"], abs=1e-6)  # toe-corrected line passes through the origin
    with pytest.raises(ValueError):
        td.max_gradient([0, 0.2, 0.4, 0.6], [0, 1, 2, 3], 300, 1.0)


def test_gradient_chart_export(tmp_path):
    from compstudio.ui.gradient_chart import chart_info, plotly_fig, points_csv_rows, save_matplotlib
    d = np.linspace(0, 6, 1500)
    P = np.minimum(900 * d, 4000.0)
    pr = td.analyse_curve(d, P, method="gradient")
    ci = chart_info("S1", dict(name="Series", minDx=1.0), pr, dict(k=1000.0))
    fig = plotly_fig(ci)
    assert len(fig["data"]) == 7  # incl. the highlighted linear segment
    assert ci["d"][0] == 0 and ci["g"]["pd"][0] == 0 and ci["P"][0] == 0 and ci["g"]["pP"][0] == 0  # starts at (0, 0)
    assert abs(ci["x0"] - pr["d0"]) < 1e-6  # the curve starts at P = 0 here, so the stiffness line starts at the toe point
    rows = points_csv_rows(ci)
    from compstudio.ui.gradient_chart import points_txt
    f_txt, d_txt = points_txt(ci)
    assert f_txt.splitlines() == [r[0] for r in rows] and d_txt.splitlines() == [r[1] for r in rows] and f_txt.splitlines()[0] == "0"
    assert abs(float(d_txt.splitlines()[0].replace(",", ".")) - pr["d"][0]) < 1e-5  # toe-corrected, not shifted to 0
    f0, d0 = points_txt(ci, d_zero=True)  # toggled per test: displacement from 0, force unchanged
    assert d0.splitlines()[0] == "0" and f0 == f_txt and len(d0.splitlines()) == 300
    assert len(rows) == 300 and all(len(r) == 2 and "." not in r[0] + r[1] for r in rows) and any("," in r[0] for r in rows) and max(float(r[0].replace(",", ".")) for r in rows) <= 4.0
    for ext in ("png", "svg", "pdf"):
        f = tmp_path / f"c.{ext}"
        save_matplotlib(ci, str(f), dpi=80)
        assert f.stat().st_size > 1000


def test_pamg5056_seed_cores():
    c = {x["id"]: x for x in M.SEED_CORES}
    assert len(c) == 19 and not any(x["builtIn"] for x in c.values())
    a = c["core-pamg5056-18-3.1"]  # 1/8" 3.1 pcf row: 50 kg/m³, Fc min 260 psi, Fs L min 200 psi, G L 50 ksi, Fs W min 110 psi, G W 23 ksi
    assert a["rho"] == 50 and a["cell"] == 3.2
    assert a["FcU"] == pytest.approx(1.79, abs=0.01) and a["FsL"] == pytest.approx(1.38, abs=0.01) and a["FsW"] == pytest.approx(0.76, abs=0.01)
    assert a["GL"] == pytest.approx(345, abs=1) and a["GW"] == pytest.approx(159, abs=1)
    # added once to old projects, and a deleted seed core stays deleted
    p = prj.default_project()
    old = {k: v for k, v in p.items() if k != "seeds"}
    old["cores"] = [x for x in p["cores"] if "pamg" not in x["id"]]
    q = prj.migrate(old)
    assert sum("pamg" in x["id"] for x in q["cores"]) == 19
    q["cores"] = [x for x in q["cores"] if x["id"] != "core-pamg5056-18-3.1"]
    assert sum("pamg" in x["id"] for x in prj.migrate(q)["cores"]) == 18


def test_zone_equivalency_uses_user_geometry_only():
    from compstudio.core import fs
    z = dict(fs.DEFAULT_ZONES[2], od=30.0, wall=2.0, tubeCount=2, heightMm=300, baseI=1.0, minEnergy=1e9)
    t = fs.tube_props(30.0, 2.0)
    assert t["I"] == pytest.approx(math.pi / 64 * (30 ** 4 - 26 ** 4))
    b = fs.baseline_3pt(z, 400)  # stray rule fields are ignored
    assert b["EI"] == pytest.approx(2 * 200000 * t["I"])
    p = prj.default_project()
    s = prj.sandwich_input(p, "sw-sis")
    e = fs.evaluate_zone(z, s, 400)
    assert "rules" not in e
    assert e["panel"]["EI"] == pytest.approx(sandwich_props(s).Dx * 300)
    r = e["ratios"]
    assert e["pass_"] == (r["EI"] >= 1 and r["strength"] >= 1 and r["energy"] >= 1 and r["perimeter"] >= 1)
    old = dict(p, fs=dict(p["fs"], zones=[dict(p["fs"]["zones"][0], baseI=8509.0, baseA=119.0, minEnergy=65.0)]))
    zq = prj.migrate(old)["fs"]["zones"][0]
    assert not any(k in zq for k in ("baseI", "baseA", "minEnergy"))


def test_max_gradient_linear_elastic_region():
    # chord R² from prefix sums equals the brute-force value
    rng = np.random.default_rng(1)
    d = np.sort(rng.uniform(0, 5, 40))
    P = 900 * d + rng.normal(0, 30, 40)
    r2, m = td._chord_r2(d, P)
    for i, j in ((0, 39), (3, 17), (5, 30)):
        x, y = d[i:j + 1], P[i:j + 1]
        k = (P[j] - P[i]) / (d[j] - d[i])
        ref = 1 - ((y - (P[i] + k * (x - d[i]))) ** 2).sum() / ((y - y.mean()) ** 2).sum()
        assert r2[i, j] == pytest.approx(ref, abs=1e-9) and m[i, j] == j - i + 1
    # 1000 N/mm with a slip (plateau then a steep 3000 N/mm re-seating jump): the steepest 1 mm chord spans the jump and is not linear
    d = np.linspace(0, 6, 3000)
    P = np.interp(d, [0, 2, 2.5, 3, 6], [0, 2000, 2000, 3500, 6500])
    free = td.max_gradient(d, P, 300, 1.0, r2_min=0.0)
    lin = td.max_gradient(d, P, 300, 1.0, r2_min=0.995)
    assert free["k"] > 1400 and free["r2"] < 0.995
    assert lin["linear"] and lin["k"] == pytest.approx(1000, rel=0.05) and lin["r2"] >= 0.995
    # nothing after the end of the elastic region is used
    e = td.max_gradient(d, P, 300, 1.0, r2_min=0.995, i_end=1500)
    assert e["d2"] <= d[1500] + 1e-9 and e["d_end"] <= d[1500] + 1e-9
    # no linear pair at all: unconstrained maximum, flagged
    dq = np.linspace(0, 3, 400)
    q = td.max_gradient(dq, 500 * dq ** 3, 300, 1.0, r2_min=0.99999)
    assert not q["linear"] and q["k"] > 0



def test_swelling_coefficients_per_percent_moisture():
    from compstudio import project as prj
    from compstudio.core import materials as mats
    # built-ins: ΔM is entered in %, so β is strain per 1 % moisture (≤ ~0.01)
    assert all(abs(p.get(k, 0)) <= mats.BETA_MAX for p in mats.BUILTIN_PLIES for k in ("b1", "b2"))
    assert all(m["b"] <= mats.BETA_MAX for m in mats.BUILTIN_MATRICES)
    # old project with a user copy carrying the per-fraction value: fixed once, and not again on the next load
    old = prj.default_project()
    old["seeds"] = [mats.SEED_TAG]
    old["plies"].append(dict(mats.clone(mats.BUILTIN_PLIES[0], id="ply-user", name="copy"), b1=0, b2=0.4))
    old["matrices"].append(dict(mats.clone(mats.BUILTIN_MATRICES[0], id="mat-user"), b=0.33))
    new = prj.migrate(old)
    u = next(p for p in new["plies"] if p["id"] == "ply-user")
    r = next(m for m in new["matrices"] if m["id"] == "mat-user")
    assert u["b2"] == pytest.approx(0.004) and u["b1"] == 0 and r["b"] == pytest.approx(0.0033)
    assert mats.BETA_FIX_TAG in new["seeds"]
    u["b2"] = 0.3  # a later edit is kept
    assert next(p for p in prj.migrate(new)["plies"] if p["id"] == "ply-user")["b2"] == 0.3


def test_pfoerd_file_format(tmp_path):
    import gzip, json as js
    from compstudio import convert
    p = prj.default_project()
    f = tmp_path / "team.pfoerd"
    prj.save(p, f)
    data = f.read_bytes()
    assert data.startswith(b"PFOERD/1\n")
    doc = js.loads(gzip.decompress(data.split(b"\n", 1)[1]))
    assert doc["format"] == "pfoerd" and doc["formatVersion"] == 1
    assert prj.load(f)["fs"] == prj.migrate(p)["fs"] and not prj.is_legacy(f)
    assert prj.with_ext("a/b.csproj.json").name == "b.pfoerd" and prj.with_ext("x").name == "x.pfoerd"
    # damaged / newer files give clear errors
    (tmp_path / "cut.pfoerd").write_bytes(data[:-20])
    with pytest.raises(ValueError, match="damaged"):
        prj.load(tmp_path / "cut.pfoerd")
    (tmp_path / "new.pfoerd").write_bytes(b"PFOERD/9\n" + data.split(b"\n", 1)[1])
    with pytest.raises(ValueError, match="version 9"):
        prj.load(tmp_path / "new.pfoerd")
    # old .csproj.json: still opens, and converts losslessly with a backup
    old = tmp_path / "sub" / "old.csproj.json"
    old.parent.mkdir()
    raw = dict(p, monocoque=dict(stations=[], frontStation=1, rearStation=4))  # an old file with the removed monocoque
    old.write_text(js.dumps(raw), encoding="utf-8")
    assert prj.is_legacy(old) and "monocoque" not in prj.load(old)
    assert convert.find_legacy([tmp_path]) == [old]
    status, dst = convert.convert_file(old)
    assert status == "converted" and dst == tmp_path / "sub" / "old.pfoerd" and not old.exists()
    assert (tmp_path / "sub" / "_old_csproj_json" / "old.csproj.json").exists()
    assert prj.load_raw(dst) == js.loads(js.dumps(raw))
    assert convert.find_legacy([tmp_path]) == []  # the backup folder is skipped


def test_test_panels_migration_combine_and_media(tmp_path):
    import shutil
    from compstudio import testpanels as tp
    from compstudio.core.fs import evaluate_zone, DEFAULT_ZONES
    p = prj.default_project()
    d = list(np.linspace(0, 5, 50)); P = [900 * x for x in d]
    sp = lambda n, en=True: dict(name=n, d=d, P=P, enabled=en, source="")
    p["tests"] = [dict(id="t1", type="3pb", name="3pb", sandwich="sw-sis", params={}, specimens=[sp("A"), sp("B", False)]),
                  dict(id="t2", type="ps", name="ps", sandwich="sw-sis", params={}, specimens=[sp("A"), sp("C")]),
                  dict(id="t3", type="3pb", name="other", sandwich="sw-gen", params={}, specimens=[sp("A")]),
                  dict(id="t4", type="c273", name="core", core="core-al-3.1", params={}, specimens=[sp("K")])]
    m = prj.migrate(p)
    names = sorted(x["name"] for x in m["panels"])
    assert names == ["A", "B", "C", "other / A"]  # same name + layup + other test → one panel (A); other layup → own panel
    A = next(x for x in m["panels"] if x["name"] == "A")
    assert tp.has_curve(A, "3pb") and tp.has_curve(A, "ps")
    t1, t2, t4 = (next(s for s in m["tests"] if s["id"] == i) for i in ("t1", "t2", "t4"))
    assert len(t1["panels"]) == 2 and len(t1["exclude"]) == 1 and len(t2["panels"]) == 2 and "specimens" in t4
    assert m["corr"]["exclude"]["3pb"] == t1["exclude"]  # set-up and exclusions taken over from the old series
    assert prj.migrate(m)["panels"] == m["panels"]  # runs once
    # combine C (ps only) into B (3pb only): B gets both, exclusions follow
    B = next(x for x in m["panels"] if x["name"] == "B"); C = next(x for x in m["panels"] if x["name"] == "C")
    tp.set_excluded(m, C["id"], "ps", True)
    assert tp.combine_panels(m, B["id"], C["id"]) == []
    assert tp.has_curve(B, "ps") and len(m["panels"]) == 3 and m["corr"]["exclude"]["ps"] == [B["id"]]
    res = tp.panel_results(m, B, lambda sid: prj.sandwich(m, sid))
    assert set(res) == {"3pb", "ps"} and res["3pb"]["k"] == pytest.approx(900, rel=0.01)
    # media: found again through the relative path after the project folder moves
    proj = tmp_path / "a" / "team.pfoerd"; proj.parent.mkdir()
    photo = tmp_path / "a" / "pics" / "p1.jpg"; photo.parent.mkdir(); photo.write_bytes(b"x")
    mm = tp.new_media(photo, project_path=proj)
    assert mm["kind"] == "image" and mm["rel"] == "pics/p1.jpg"
    B["media"].append(mm)
    shutil.move(str(tmp_path / "a"), str(tmp_path / "b"))
    assert tp.resolve_media(mm, tmp_path / "b" / "team.pfoerd") == str(tmp_path / "b" / "pics" / "p1.jpg")
    n, missing = tp.collect_media(m, tmp_path / "b" / "team.pfoerd")
    assert n == 1 and not missing and (tmp_path / "b" / "team_media" / "B" / "panel" / "p1.jpg").exists()
    assert tp.media_kind("x.MP4") == "video" and tp.media_kind("x.csv") == "raw"
    # SES: kd perimeter scales the perimeter-shear capacity
    z = dict(DEFAULT_ZONES[2])
    s_, _ = prj.sandwich(m, "sw-sis")
    r1 = evaluate_zone(z, s_, 400, dict(stiffness=1, strength=1))
    r2 = evaluate_zone(z, s_, 400, dict(stiffness=1, strength=1, perimeter=0.5))
    assert r2["ratios"]["perimeter"] == pytest.approx(0.5 * r1["ratios"]["perimeter"]) and r2["ratios"]["EI"] == r1["ratios"]["EI"]


def test_time_column_video_sync_and_panel_export(tmp_path):
    import json as js
    from compstudio import testpanels as tp
    text = "Zeit [s];Weg [mm];Kraft [kN]\n" + "\n".join(f"{0.5 * i:.1f};{0.1 * i:.2f};{0.9 * i:.3f}".replace(".", ",") for i in range(50))
    c = td.read_curve(text, d_col=1, P_col=2, P_unit="kN", t_col=0, t_unit="s")
    assert c["t"][10] == pytest.approx(5.0) and c["P"][10] == pytest.approx(9000)
    d, P, t = td.decimate(c["d"], c["P"], c["t"], n=20)
    assert len(t) == len(d) <= 21 and P[-1] == pytest.approx(max(c["P"]))
    assert td.curve_from_text(text, 1, 2, t_col=0)[1][3] == pytest.approx(0.3)  # old 3-value form still works
    curve = dict(d=list(c["d"]), P=list(c["P"]), t=list(c["t"]))
    assert tp.has_time(curve) and not tp.has_time(dict(d=[0, 1], P=[0, 1]))
    # hand sync: video 2.0 s = data 0 s, video 6.0 s = data 20 s → 5 data s per video s
    rate, off = tp.rate_from_two(2.0, 0.0, 6.0, 20.0)
    assert (rate, off) == pytest.approx((5.0, 2.0))
    sy = dict(offset=off, rate=rate)
    assert tp.data_time(4.0, sy) == pytest.approx(10.0) and tp.video_time(10.0, sy) == pytest.approx(4.0)
    at = tp.curve_at(curve, tp.data_time(4.05, sy))  # data 10.25 s: between samples 20 and 21
    assert at["state"] == "during" and at["d"] == pytest.approx(2.05) and at["P"] == pytest.approx(18450)
    assert tp.curve_at(curve, -1)["state"] == "before" and tp.curve_at(curve, 99)["state"] == "after"
    assert tp.offset_for(3.0, 10.0, 5.0) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        tp.rate_from_two(2.0, 5.0, 3.0, 1.0)
    # export: curve CSV with time, media copies, info and json
    vid = tmp_path / "src" / "run.mp4"; vid.parent.mkdir(); vid.write_bytes(b"v" * 10)
    pn = tp.new_panel("P/1", "sw-sis")
    pn["tests"]["3pb"]["curve"] = curve
    m = tp.new_media(vid); m["sync"] = dict(offset=2.0, rate=5.0, test="3pb")
    pn["tests"]["3pb"]["media"].append(m)
    pn["media"].append(tp.new_media(tmp_path / "missing.jpg"))
    n, missing = tp.export_panel({}, pn, tmp_path / "out", layup_name="SIS")
    root = tmp_path / "out" / "P_1"
    assert (root / "3pb" / "run.mp4").read_bytes() == b"v" * 10 and missing == ["P/1: missing.jpg"]
    assert (root / "3pb" / "curve.csv").read_text().startswith("time_s,displacement_mm,load_N\n0.0000,")
    assert "video sync: offset 2.000 s" in (root / "info.txt").read_text(encoding="utf-8")
    assert js.loads((root / "panel.json").read_text(encoding="utf-8"))["tests"]["3pb"]["media"][0]["sync"]["rate"] == 5.0


def test_select_columns_machine_csv_format():
    """Format of the team's testing machine: metadata lines, header RecNo;TIME[ms];CH1…, semicolons, decimal commas,
    load and displacement recorded negative."""
    rows = "\n".join(f"{i};{100 * i};{-90.5 * i:.3f};0,001;{-0.05 * i:.4f}".replace(".", ",") for i in range(40))
    text = "﻿Store;0;;;\nTime;0;;;\nPrepType;0;;;\nRecNo;TIME[ms];CH1;CH2;INC1\n" + rows
    h, a = td.parse_table(text)
    assert h[:3] == ["RecNo", "TIME[ms]", "CH1"] and a.shape == (40, 5)
    c = td.select_columns(a, d_col=4, P_col=2, t_col=1, t_unit="ms", neg_d=True, neg_P=True, row0=3, row1=30)
    assert len(c["d"]) == 28 and c["t"][0] == pytest.approx(0.2) and c["P"][-1] == pytest.approx(90.5 * 29) and c["d"][-1] == pytest.approx(0.05 * 29)
    only_P = td.select_columns(a, 4, 2, neg_d=False, neg_P=True)  # signs per axis
    assert only_P["d"][-1] < 0 < only_P["P"][-1]
    old = td.read_curve(text, 4, 2)  # no sign flags: old automatic flip of a negative load (both axes)
    assert old["P"][-1] > 0 and old["d"][-1] > 0
    with pytest.raises(ValueError):
        td.select_columns(a, 4, 2, row0=40, row1=40)


def test_perimeter_shear_peaks_parsed_and_marked():
    from compstudio import testpanels as tp
    # two-skin punch curve: rise → 1st peak 10 kN → drop → rise → 2nd peak 14 kN, peaks deliberately between even picks
    d = np.linspace(0, 20, 1301)
    plain = set(td.pick_points(d, d, 300)[2].tolist())
    k1 = next(k for k in range(390, 400) if k not in plain)  # peak samples the even picks skip
    k2 = next(k for k in range(1170, 1180) if k not in plain)
    P = np.interp(d, [0, d[k1], d[k1] + 0.2, 12, d[k2], d[k2] + 0.3, 20], [0, 10000, 4000, 3000, 14000, 6000, 5000])
    pk1, pk2 = P[d < 9].max(), P.max()  # the sampled peaks (the corners lie between samples)
    _d, _P, idx0 = td.pick_points(d, P, 300)
    assert P[idx0].max() < pk2  # plain picking misses the true maximum here
    pd_, pP, idx, peaks = td.pick_points_peaks(d, P, 300)
    assert len(idx) == 300 and pP.max() == pk2 and set(peaks) <= set(idx.tolist())
    i1, i2 = td.auto_peaks(P, 0.15)
    assert P[i1] == pk1 and P[i2] == pk2 and i1 < i2
    a = td.analyse_curve(d, P, drop=0.15)
    assert a["P_first"] == pk1 and a["P_second"] == pk2
    j = int(np.argmin(abs(d - 5.0)))  # hand mark below the automatic peak
    b = td.analyse_curve(d, P, drop=0.15, peak1=j, peak2=i2)
    assert b["P_first"] == pytest.approx(P[j]) and b["peak1_marked"] and b["peak2_marked"] and b["energy_first"] < a["energy_first"]
    # marks stored on a panel feed the panel's results and the series specimens
    p = prj.default_project()
    pn = tp.new_panel("PS1", "sw-sis")
    pn["tests"]["ps"]["curve"] = dict(d=d.tolist(), P=P.tolist())
    p["panels"].append(pn)
    r0 = tp.panel_results(p, pn, lambda s: prj.sandwich(p, s))["ps"]["P"]
    pn["tests"]["ps"]["peaks"] = dict(p1=j, p2=99999)  # out-of-range index is ignored
    assert tp.marked_peaks(pn, "ps") == (j, None)
    r1 = tp.panel_results(p, pn, lambda s: prj.sandwich(p, s))["ps"]["P"]
    assert r0 == pytest.approx(pk1) and r1 == pytest.approx(P[j])
    info = tp.peak_info(p, pn)
    assert info["p1"] == j and info["auto"][0] == i1 and info["n"] == 300


def test_export_project_with_media_zip(tmp_path):
    import zipfile
    from compstudio import package, testpanels as tp
    proj = tmp_path / "team" / "demo.pfoerd"
    proj.parent.mkdir()
    media = tmp_path / "elsewhere"
    media.mkdir()
    photo, video, raw = media / "panel.jpg", media / "run.mp4", media / "Panel_A.csv"
    photo.write_bytes(b"J" * 100); video.write_bytes(b"V" * 5000); raw.write_text("a;b\n1;2\n")
    other = media / "sub"; other.mkdir(); (other / "panel.jpg").write_bytes(b"K" * 10)  # same name, other file
    p = prj.default_project()
    pn = tp.new_panel("Panel/A", "sw-fbh")
    pn["media"] += [tp.new_media(photo, project_path=proj), tp.new_media(other / "panel.jpg", project_path=proj)]
    vid = tp.new_media(video, project_path=proj)
    vid["overlays"] = [dict(media=pn["media"][0]["id"], x=0.1, y=0.1, w=0.2)]
    pn["tests"]["3pb"]["media"] += [vid, tp.new_media(raw, project_path=proj), tp.new_media(media / "gone.png", project_path=proj)]
    p["panels"].append(pn)
    prj.save(p, proj)
    before = prj.load_raw(proj)
    res = package.export_zip(p, proj, tmp_path / "out.zip")
    assert res["files"] == 4 and len(res["missing"]) == 1 and "gone.png" in res["missing"][0]
    assert prj.load_raw(proj) == before  # the open project is not changed
    names = zipfile.ZipFile(tmp_path / "out.zip").namelist()
    assert "demo.pfoerd" in names and "README.txt" in names
    assert {"demo_media/Panel_A/panel/panel.jpg", "demo_media/Panel_A/panel/panel_1.jpg", "demo_media/Panel_A/3pb/run.mp4",
            "demo_media/Panel_A/3pb/Panel_A.csv"} <= set(names)
    # unzip somewhere else, with the original files gone: every link resolves into the media folder
    dst = tmp_path / "unzipped"
    zipfile.ZipFile(tmp_path / "out.zip").extractall(dst)
    for f in (photo, video, raw, other / "panel.jpg"):
        f.unlink()
    q = prj.load(dst / "demo.pfoerd")
    qp = next(x for x in q["panels"] if x["name"] == "Panel/A")
    found = {m["name"]: tp.resolve_media(m, dst / "demo.pfoerd") for _p, _k, m in tp.all_media({"panels": [qp]})}
    assert open(found["run.mp4"], "rb").read() == b"V" * 5000 and open(found["panel_1.jpg"], "rb").read() == b"K" * 10
    assert found["gone.png"] is None
    assert qp["tests"]["3pb"]["media"][0]["overlays"][0]["media"] == qp["media"][0]["id"]  # overlays keep their pictures
    assert not (tmp_path / "out.zip.part").exists()



def test_peak_points_csv_two_columns_from_zero():
    from compstudio.ui.peak_chart import csv_rows
    d = np.linspace(0.5, 4.5, 2000)
    P = 200 + 3000 * np.sin(d)
    info = dict(d=d, P=P, idx=np.unique(np.round(np.linspace(0, len(d) - 1, 300)).astype(int)), peaks=[], p1=None, p2=None)
    rows = csv_rows(info)
    assert len(rows) == 300 and all(len(r) == 2 and "." not in r[0] + r[1] for r in rows)
    assert rows[0] == ["0", "0,5"] and abs(float(rows[-1][1].replace(",", ".")) - 4.5) < 1e-6  # force from 0, raw displacement
    rz = csv_rows(info, d_zero=True)
    assert rz[0] == ["0", "0"] and abs(float(rz[-1][1].replace(",", ".")) - 4.0) < 1e-6 and [r[0] for r in rz] == [r[0] for r in rows]
    assert abs(float(rows[-1][0].replace(",", ".")) - 3.0 * (np.sin(4.5) - np.sin(0.5))) < 1e-4  # kN


def test_autosave_remembers_project_file_and_unsaved_changes(tmp_path):
    import os
    from compstudio import project as prj
    f = tmp_path / "p.pfoerd"
    p = prj.default_project()
    prj.save(p, f)
    a = tmp_path / "autosave.pfoerd"
    prj.save(p, a, session=dict(path=str(f), unsaved=True, sig=prj.file_sig(f)))
    r = prj.load_autosave(a)
    assert r["path"] == str(f) and r["unsaved"] and not r["changed"] and r["project"]["version"] == prj.load(f)["version"]
    st = os.stat(f)
    os.utime(f, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000_000))  # the file was replaced by a newer copy
    assert prj.load_autosave(a)["changed"]
    prj.save(p, a, session=dict(path=str(tmp_path / "gone.pfoerd"), unsaved=False))
    assert prj.load_autosave(a)["path"] is None  # the file was moved or deleted
    prj.save(p, a, session=dict(path=None, unsaved=True))
    assert prj.load_autosave(a)["unsaved"]  # untitled work stays marked unsaved
    prj.save(p, a)  # an old autosave without session info still loads
    assert prj.load_autosave(a)["path"] is None


def test_combine_panels_keeps_peaks_and_moves_exclusions_with_the_curve():
    from compstudio import project as prj, testpanels as tp
    p = prj.default_project()
    sw = p["sandwiches"][0]["id"]
    a, b = tp.new_panel("A", sw), tp.new_panel("B", sw)
    p.setdefault("panels", []).extend([a, b])
    curve = dict(d=[0, 1, 2], P=[0, 10, 5])
    a["tests"]["3pb"]["curve"] = dict(curve)
    b["tests"]["3pb"]["curve"] = dict(curve)
    b["tests"]["ps"]["curve"] = dict(curve)
    b["tests"]["ps"]["peaks"] = dict(p1=1, p2=None)
    tp.set_excluded(p, b["id"], "3pb", True)   # B's 3PB is dropped in the merge: A's own 3PB must stay used
    tp.set_excluded(p, b["id"], "ps", True)    # B's PS comes over: its exclusion follows it
    tp.combine_panels(p, a["id"], b["id"])
    assert a["tests"]["ps"]["peaks"] == dict(p1=1, p2=None)
    assert not tp.is_excluded(p, a, "3pb") and tp.is_excluded(p, a, "ps")
    assert b["id"] not in sum(tp.corr_settings(p)["exclude"].values(), [])


def test_panel_fixture_overrides_span():
    """A panel can have its own support span: its theory and SES check use it, other panels keep the set-up's."""
    from compstudio import testpanels as tp
    from compstudio.ui.pages import fs as fsp
    p = prj.default_project()
    pa, pb = tp.new_panel("A", "sw-sis"), tp.new_panel("B", "sw-sis")
    p["panels"] = [pa, pb]
    tp.set_panel_fixture(p, pa, "3pb", "L", 500)
    assert tp.setup_for(p, pa, "3pb")["params"]["L"] == 500 and tp.setup_for(p, pb, "3pb")["params"]["L"] == 400
    tp.set_panel_fixture(p, pa, "3pb", "L", 400)  # equal to the set-up: the panel's own value goes
    assert "fixture" not in pa["tests"]["3pb"]
    tp.set_panel_fixture(p, pa, "3pb", "L", 500)
    with pytest.raises(ValueError):
        tp.set_panel_fixture(p, pa, "3pb", "b", -1)
    tp.corr_settings(p)["setup"]["3pb"]["params"]["L"] = 350  # the default changes, the panel's own value stays
    assert tp.panel_fixture(p, pa, "3pb")["L"] == 500 and tp.panel_fixture(p, pb, "3pb")["L"] == 350
    # SES: theory at the SES span, a tested panel at its own span
    d = np.linspace(0, 10, 200)
    for pn in (pa, pb):
        pn["tests"]["3pb"]["curve"] = dict(d=list(d), P=list(np.minimum(900 * d, 6000.0)))
    z = p["fs"]["zones"][0]
    z["layups"] = [prj.new_layup("sw-sis", 0.1, None, "", [300.0])]
    rows = fsp.ses_rows(p)
    spans = {(r["basis"], r["panel"]["name"] if r["panel"] else None): r["ev"]["span"] for r in rows if r["ev"]}
    assert spans[("theory", None)] == p["fs"]["span"]
    assert spans[("test", "A")] == 500 and spans[("test", "B")] == 350


def test_tube_column_external_pressure_and_field():
    """Tube: Euler column buckling, external-pressure shell buckling (isotropic closed forms) and the surface fields."""
    from compstudio.core.structures import tube_field
    Li = build_laminate([(ISO, 0)] * 4)
    t, R = Li.h, 50.0
    # Euler: π²·E·πR³t/(K L)²
    c = tube_analysis(Li, R, 1000, F=-1000, K=2.0)["column"]
    near(c["PE"], math.pi ** 2 * 70000 * math.pi * R ** 3 * t / 2000 ** 2, 1e-9)
    assert c["SF"] == pytest.approx(c["PE"] / 1000)
    assert math.isinf(tube_analysis(Li, R, 1000, F=1000)["column"]["SF"])  # tension: no column buckling
    # external pressure: long tube → ring buckling E t³ / (4 (1-ν²) R³); moderate length → 0.92 E (t/R)^2.5 R/L
    long = tube_analysis(Li, R, 1e6, p=-0.01)["buckling"]
    near(long["pcr"] / long["gammaP"], 70000 * t ** 3 / (4 * (1 - 0.09) * R ** 3), 1e-6)
    mod = tube_analysis(Li, R, 200, p=-0.01)["buckling"]
    assert mod["pcr"] / mod["gammaP"] == pytest.approx(0.92 * 70000 * (t / R) ** 2.5 * R / 200, rel=0.01)
    assert mod["Rp"] == pytest.approx(0.01 / mod["pcr"]) and tube_analysis(Li, R, 200, p=0.5)["buckling"]["Rp"] == 0
    # fields: beam curvature M/EI, tip deflection M L²/2EI, hoop strain from pressure, twist from torque
    f = tube_field(Li, R, 500, M=1e6, T=1e5, p=0.5, closed_ends=False, n_phi=37, n_x=11)
    EI = 70000 * math.pi * R ** 3 * t
    near(f["kappa"], 1e6 / EI, 1e-6)
    near(f["v"][-1, 0], -1e6 * 500 ** 2 / (2 * EI), 1e-6)
    assert f["phi"][9] == 90 and f["eth"][9] == pytest.approx(0.5 * R / (70000 * t), rel=1e-6)  # no bending strain at φ = 90°
    G = 70000 / 2.6
    assert f["uth"][-1, 5] == pytest.approx(1e5 / (2 * math.pi * R * R * t * G) * 500, rel=1e-6)
    assert f["SF"].shape == (37,) and f["s1"].shape == (4, 37) and f["umag"].shape == (11, 37)


# ------------------------------------------------------------------ shell finite elements
def _iso_lam(E=70000.0, nu=0.3, t=4.0):
    from compstudio.core.clt import Lamina
    G = E / (2 * (1 + nu))
    return build_laminate([(Lamina("iso", "Iso", False, E, E, G, nu, G, G, t, 2.7, 300, 300, 300, 300, 170, 170), 0.0)])


def test_shell_plate_navier_and_cantilever():
    from compstudio.core import shell as S
    a, t, q, E, nu = 400.0, 4.0, 0.01, 70000.0, 0.3
    L = _iso_lam(E, nu, t)
    ref = 0.00406235 * q * a ** 4 / (E * t ** 3 / (12 * (1 - nu ** 2)))
    for tri in (False, True):
        m = S.surface_mesh("flat", a, a, size=12.5, tri=tri)
        r = S.solve_shell(m, L, [(g, "pinned") for k, g in m.groups.items() if k.startswith("Edge")], S.ShellLoads(p=q))
        assert abs(r["umax"] / ref - 1) < 0.006
    # cantilever strip with transverse shear, and a very thin one (no shear locking)
    for t, P in ((6.0, 100.0), (0.5, 1.0)):
        L = _iso_lam(E, 0.0, t)
        b, Lb = 30.0, 300.0
        ref = P * Lb ** 3 / (3 * E * b * t ** 3 / 12) + P * Lb / (5 / 6 * E / 2 * b * t)
        for tri in (False, True):
            m = S.surface_mesh("flat", Lb, b, size=5 if t > 1 else 10, tri=tri)
            tip = m.groups["Edge x = L"]
            mid = int(tip[np.argmin(np.abs(m.nodes[tip, 1] - b / 2))])
            r = S.solve_shell(m, L, [(m.groups["Edge x = 0"], "clamped")], S.ShellLoads(F=(0, 0, -P), at=mid))
            assert abs(r["stiff"]["defl"] / ref - 1) < 0.002  # along F and abs(r["stiff"]["k"] - P / ref) / (P / ref) < 0.002


def test_shell_cylinder_pressure_and_reference_direction():
    from compstudio.core import shell as S
    from compstudio.core.clt import Lamina
    L = _iso_lam(t=2.0)
    R, Lc = 100.0, 300.0
    for tri in (False, True):
        m = S.surface_mesh("cyl", Lc, R=R, arc=360, size=8, tri=tri)
        e0, X = m.groups["End x = 0"], m.nodes
        top, bot, side = e0[np.argmax(X[e0, 2])], e0[np.argmin(X[e0, 2])], e0[np.argmax(X[e0, 1])]
        r = S.solve_shell(m, L, [(e0, "x"), ([top, bot], "y"), ([side], "z")], S.ShellLoads(p=1.0))
        mid = np.abs(X[:, 0] - X[np.argmin(np.abs(X[:, 0] - Lc / 2)), 0]) < 1e-9
        assert np.allclose(r["un"][mid], R * R * L.abd[1, 1], rtol=0.003)
        assert np.all(r["normal"][:, 1] * X[m.elems[:, 0], 1] >= -1e-9)  # outward normals
    # 90° plies with the 0° reference along Y = 0° plies along X (= the cylinder's own length direction)
    ud = Lamina("cf", "UD", False, 130000, 9000, 5000, 0.3, 5000, 3500, 0.25, 1.55, 2000, 1200, 50, 200, 80, 60)
    m = S.surface_mesh("cyl", 300, R=150, arc=90, size=15)
    sup, lo = [(m.groups["End x = 0"], "clamped")], S.ShellLoads(F=(0, 0, -200), at=m.centre)
    a = S.solve_shell(m, build_laminate([(ud, 0)] * 8), sup, lo)
    b = S.solve_shell(m, build_laminate([(ud, 90)] * 8), sup, lo, ref=(0, 1, 0))
    assert a["stiff"]["defl"] == pytest.approx(b["stiff"]["defl"], rel=1e-9)
    assert np.nanmin(a["SF"]) == pytest.approx(np.nanmin(b["SF"]), rel=1e-9)


def q_area(mesh):
    from compstudio.core.shell import node_areas
    return node_areas(mesh).sum()


def test_shell_sandwich_shear_and_thermal():
    from compstudio.core import shell as S
    from compstudio.core.clt import Lamina, LoadCase, solve_response
    E, nu = 70000.0, 0.3
    face = Lamina("f", "Face", False, E, E, E / 2.6, nu, E / 2.6, E / 2.6, 0.5, 2.7, 300, 300, 300, 300, 170, 170)
    core = Lamina("c", "Core", True, 1.0, 1.0, 0.4, 0.3, 50.0, 30.0, 20.0, 0.05, 1e9, 1e9, 1e9, 1e9, 1e9, 1e9, src=dict(FsL=1.0, FsW=0.6))
    L = build_laminate([(face, 0), (core, 0), (face, 0)])
    Hs, g = S.shear_section(L)
    d, c = 20.5, 20.0
    assert Hs[0, 0] == pytest.approx(50 * d * d / c, rel=0.002) and Hs[1, 1] == pytest.approx(30 * d * d / c, rel=0.002)
    assert g[1, 0] == pytest.approx(1 / d, rel=0.002)  # core shear stress = Q / d
    assert _iso_lam(t=4.0).As[0, 0] == pytest.approx(S.shear_section(_iso_lam(t=4.0))[0][1, 1], rel=1e-3)  # 5/6 G h
    # 3-point bend of a sandwich strip: bending + core shear
    Lb, b, P = 400.0, 50.0, 1000.0
    ref = P * Lb ** 3 / (48 * b / L.abd[3, 3]) + P * Lb / (4 * b * Hs[0, 0])
    m = S.surface_mesh("flat", Lb, b, size=5)
    X = m.nodes
    c0, c1 = np.where((X[:, 0] == 0) & (X[:, 1] == 0))[0], np.where((X[:, 0] == 0) & (X[:, 1] == b))[0]
    sup = [(m.groups["Edge x = 0"], "z"), (m.groups["Edge x = L"], "z"), (c0, "x"), (c0, "y"), (c1, "y")]
    r = S.solve_shell(m, L, sup, S.ShellLoads(F=(0, 0, -P), at=m.centre))
    assert -r["u"][np.abs(X[:, 0] - Lb / 2) < 1e-9, 2].mean() == pytest.approx(ref, rel=0.01)
    cen = X[m.elems].mean(1)
    assert r["tau"][1][(cen[:, 0] > 80) & (cen[:, 0] < 120)].mean() == pytest.approx(P / 2 / (b * d), rel=0.01)
    band = (cen[:, 0] > 80) & (cen[:, 0] < 120)
    assert r["SF_core"][band].mean() == pytest.approx(1.0 / (P / 2 / (b * d)), rel=0.01)  # τ along the ribbon vs FsL
    assert np.all(r["core_gov"] == 1) and np.allclose(r["SF_ply"][1], r["SF_core"])
    r90 = S.solve_shell(m, build_laminate([(face, 0), (core, 90), (face, 0)]), sup, S.ShellLoads(F=(0, 0, -P), at=m.centre))
    assert r90["SF_core"][band].mean() == pytest.approx(0.6 / r90["tau"][1][band].mean(), rel=0.01)  # ribbon across: FsW
    # a sandwich panel of the project (faces + core from the Sandwich panels page)
    p = prj.default_project()
    sw = prj.sandwich(p, p["sandwiches"][0]["id"])[1]
    q = S.surface_mesh("cyl", 400, R=300, arc=60, size=20)
    rs = S.solve_shell(q, sw.full, [(q.groups["End x = 0"], "pinned"), (q.groups["End x = L"], "pinned")],
                       S.ShellLoads(F=(0, 0, -2000), at=q.centre, pad=25))
    assert rs["stiff"]["k"] > 0 and np.isfinite(rs["SF_core"]).all() and rs["mass"] == pytest.approx(q_area(q) * 1e-6 * sw.areal_mass, rel=1e-9)
    assert np.allclose(r["reaction"] + r["applied"], 0, atol=1e-6)
    # free unsymmetric [0/90] plate cooled: CLT curvature and residual stress
    ud = Lamina("cf", "UD", False, 130000, 9000, 5000, 0.3, 5000, 3500, 0.25, 1.55, 2000, 1200, 50, 200, 80, 60, a1=-0.5e-6, a2=30e-6)
    L2 = build_laminate([(ud, 0)] * 4 + [(ud, 90)] * 4)
    m = S.surface_mesh("flat", 100, 100, size=10)
    r = S.solve_shell(m, L2, [([m.centre], "clamped")], S.ShellLoads(dT=-100))
    cl = solve_response(L2, LoadCase(dT=-100))
    assert np.allclose(r["eps"][:, 3:], cl.kappa, atol=1e-9) and np.allclose(r["eps"][:, :3], cl.eps0, atol=1e-9)
    assert np.allclose(r["s1"][0], cl.plies[0].stress12[1][0], rtol=1e-6)


def test_shell_mesh_import_formats(tmp_path):
    import struct
    from compstudio.core import shell as S
    m = S.surface_mesh("cyl", 200, R=100, arc=90, size=20, tri=True)
    q = S.surface_mesh("cyl", 200, R=100, arc=90, size=20)
    X, E = m.nodes, m.elems[:, :3]
    (tmp_path / "a.stl").write_text("solid s\n" + "".join(
        " facet normal 0 0 0\n  outer loop\n" + "".join(f"   vertex {X[i, 0] / 1000} {X[i, 1] / 1000} {X[i, 2] / 1000}\n" for i in (t[::-1] if k == 3 else t))
        + "  endloop\n endfacet\n" for k, t in enumerate(E)) + "endsolid s\n")
    with open(tmp_path / "b.stl", "wb") as f:
        f.write(b"\0" * 80 + struct.pack("<I", len(E)))
        for t in E:
            f.write(struct.pack("<3f", 0, 0, 0) + b"".join(struct.pack("<3f", *X[i]) for i in t) + b"\0\0")
    (tmp_path / "c.obj").write_text("".join(f"v {a} {b} {c}\n" for a, b, c in q.nodes) + "".join("f " + " ".join(f"{i + 1}//1" for i in e) + "\n" for e in q.elems))
    (tmp_path / "d.inp").write_text("*NODE\n" + "".join(f"{i + 7}, {a}, {b}, {c}\n" for i, (a, b, c) in enumerate(q.nodes)) + "*ELEMENT, TYPE=S4R, ELSET=A\n"
                                    + "".join(f"{k + 1}, " + ", ".join(str(i + 7) for i in e) + "\n" for k, e in enumerate(q.elems)) + "*ELEMENT, TYPE=B31\n99, 7, 8\n")
    (tmp_path / "e.msh").write_text(
        "$MeshFormat\n4.1 0 8\n$EndMeshFormat\n$Nodes\n1 %d 1 %d\n2 1 0 %d\n" % (len(X), len(X), len(X)) + "".join(f"{i + 1}\n" for i in range(len(X)))
        + "".join(f"{a} {b} {c}\n" for a, b, c in X) + "$EndNodes\n$Elements\n2 %d 1 %d\n1 1 1 1\n%d 1\n2 1 2 %d\n" % (len(E) + 1, len(E) + 1, len(E) + 1, len(E))
        + "".join(f"{k + 1} " + " ".join(str(i + 1) for i in t) + "\n" for k, t in enumerate(E)) + "$EndElements\n")
    L = _iso_lam(t=2.0)

    def defl(mesh):
        at = int(np.argmin(np.linalg.norm(mesh.nodes - X[m.centre], axis=1)))
        sup = [(np.where(np.abs(mesh.nodes[:, 0]) < 1e-6)[0], "clamped")]
        return S.solve_shell(mesh, L, sup, S.ShellLoads(F=(0, 0, -100), at=at), ref=(1, 0, 0))["stiff"]["defl"]

    d_tri, d_quad = defl(m), defl(q)
    st = S.read_mesh(tmp_path / "a.stl", scale=1000)
    assert st.flipped == 1 and len(st.nodes) == len(X) and defl(st) == pytest.approx(d_tri, rel=1e-6)
    assert defl(S.read_mesh(tmp_path / "b.stl")) == pytest.approx(d_tri, rel=1e-5)
    assert defl(S.read_mesh(tmp_path / "e.msh")) == pytest.approx(d_tri, rel=1e-9)
    for f in ("c.obj", "d.inp"):
        mm = S.read_mesh(tmp_path / f)
        assert (~mm.tri).all() and defl(mm) == pytest.approx(d_quad, rel=1e-9)
    sub = S.read_mesh(tmp_path / "d.inp", subdivide=1)
    assert len(sub.elems) == 4 * len(q.elems) and len(sub.groups["Free edges (all)"]) == 2 * len(q.groups["Free edges (all)"])
    # unsupported and under-supported structures are reported, not solved
    with pytest.raises(ValueError, match="No supports"):
        S.solve_shell(q, L, [], S.ShellLoads(F=(0, 0, -1), at=q.centre))
    with pytest.raises(ValueError, match="not held"):
        S.solve_shell(q, L, [(q.groups["End x = 0"], "z")], S.ShellLoads(F=(0, 0, -1), at=q.centre))
    (tmp_path / "x.step").write_text("")
    with pytest.raises(ValueError, match="Unknown mesh format"):
        S.read_mesh(tmp_path / "x.step")


def test_joints_with_sandwich_sections():
    from compstudio.core.structures import has_core, open_hole, skin_thickness
    p = prj.default_project()
    sid = p["sandwiches"][0]["id"]
    s = prj.sandwich_input(p, sid)
    asis, skins = prj.joint_section(p, "sw", sid), prj.joint_section(p, "skins", sid)
    ts = build_laminate(list(s.top)).h + build_laminate(list(s.bot)).h
    assert has_core(asis) and not has_core(skins)
    assert asis.h == pytest.approx(ts + s.c) and skin_thickness(asis) == pytest.approx(ts) and skins.h == pytest.approx(ts)
    # open hole: a honeycomb core adds (almost) nothing in-plane, so both give the same notched line load
    o1, o2 = open_hole(asis, 6.35, 38.1, 1, 3.8), open_hole(skins, 6.35, 38.1, 1, 3.8)
    assert o1["NxPSC"] == pytest.approx(o2["NxPSC"], rel=0.01) and o1["t_skin"] == pytest.approx(ts)
    # bolted: the bolt bears on the skin next to the mating plate (single lap: the thinner skin; middle plate of a
    # double lap: both skins); net section on both skins; the thick sandwich makes the fastener more flexible (Huth)
    from compstudio.core.structures import face_thicknesses
    tt, tb = face_thicknesses(asis)
    assert tt + tb == pytest.approx(ts) and tt == pytest.approx(build_laminate(list(s.top)).h)
    pl = lambda L: dict(L=L, Fbr=600, composite=True)
    metal = dict(t=3, E=71000, Fbr=900, composite=False)
    b1 = bolted_joint(pl(asis), metal, False, 1, 1, 18, 24, 15, 24, 6, "ti64", 70, 1, 1)
    b2 = bolted_joint(pl(skins), metal, False, 1, 1, 18, 24, 15, 24, 6, "ti64", 70, 1, 1)
    assert b1["plate1"]["t_bear"] == pytest.approx(min(tt, tb)) and b2["plate1"]["t_bear"] == pytest.approx(ts)
    assert b1["plate1"]["sbr"] == pytest.approx(b1["Frow"] / (6 * min(tt, tb)))
    assert b1["plate1"]["sNet"] == pytest.approx(b1["Frow"] / ((b1["w"] - 6) * ts))
    assert b1["plate1"]["tso"] == pytest.approx(b1["Frow"] / (2 * 18 * min(tt, tb)))
    bd = bolted_joint(pl(asis), metal, True, 1, 1, 18, 24, 15, 24, 6, "ti64", 70, 1, 1)  # straps on both faces
    assert bd["plate1"]["t_bear"] == pytest.approx(ts)
    bd2 = bolted_joint(pl(skins), pl(asis), True, 1, 1, 18, 24, 15, 24, 6, "ti64", 70, 1, 1)  # sandwich straps
    assert bd2["plate2"]["t_bear"] == pytest.approx(min(tt, tb))
    assert b1["kb"] < b2["kb"] and any("sandwich core" in w for w in b1["warnings"])
    assert not any("sandwich core" in w for w in b2["warnings"])
    thin = dict(t=1.5, E=71000, Fbr=900, composite=False)  # t/D from the skins, not the 27 mm sandwich thickness
    assert not any("t/D" in w for w in bolted_joint(pl(asis), thin, False, 1, 1, 18, 24, 15, 24, 6, "ti64", 70, 1, 1)["warnings"])
    # bonded: the general form reduces to Goland-Reissner for a homogeneous adherend ...
    E, nu, t = 70000.0, 0.3, 2.0
    G = E / 2.6
    Liso = build_laminate([(Lamina("a", "Al", False, E, E, G, nu, G, G, t, 2.7, 1, 1, 1, 1, 1, 1), 0)])
    Ga, Ea, ta, l, b, P = 800, 2500, 0.2, 25, 25, 5000
    c, sb = l / 2, P / (b * t)
    k = 1 / (1 + 2 * math.sqrt(2) * math.tanh(math.sqrt(3 * (1 - nu * nu) / 2) / t * math.sqrt(sb / E) * c))
    bc = math.sqrt(8 * Ga * t / (E * ta)) * c / t
    gr = sb * t / (8 * c) * (bc * (1 + 3 * k) / math.tanh(bc) + 3 * (1 - k))
    r = bonded_joint(Liso, "single", Ga, Ea, ta, l, b, P, 30, 40)
    assert r["k"] == pytest.approx(k, rel=1e-12) and r["tau_max"] == pytest.approx(gr, rel=1e-12)
    # ... the skins of a sandwich bonded together are an ordinary adherend; a full sandwich is refused (load path via the core)
    rk = bonded_joint(skins, "single", Ga, Ea, ta, l, b, P, 30, 40)
    assert rk["tau_max"] > rk["tau_avg"] and 0 < rk["k"] < 1
    with pytest.raises(ValueError, match="core"):
        bonded_joint(asis, "single", Ga, Ea, ta, l, b, P, 30, 40)


def test_wiki_figures_exist():
    """Every image a wiki page shows is shipped in compstudio/assets (regenerate with tools/make_wiki_figures.py)."""
    import re
    from pathlib import Path
    root = Path(__file__).resolve().parents[1] / "compstudio"
    refs = [(f.name, m) for f in (root / "wiki").glob("*.md") for m in re.findall(r"!\[[^\]]*\]\(([^)]+)\)", f.read_text(encoding="utf-8"))]
    assert len(refs) >= 9
    missing = [(f, m) for f, m in refs if not (root / "assets" / m).is_file()]
    assert not missing, missing
