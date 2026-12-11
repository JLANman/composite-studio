"""Regenerate the figures of the wiki pages (compstudio/assets/wiki/*.svg) from the app's own solvers.

    .venv\\Scripts\\python tools\\make_wiki_figures.py

All numbers come from the built-in typical material data (T700/epoxy UD, Al honeycomb), so the figures show
trends, not design values. Re-run after changing a solver the figures depend on.
"""
from __future__ import annotations

import math
import os
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import matplotlib  # noqa: E402

matplotlib.use("svg")
import matplotlib.pyplot as plt  # noqa: E402

from compstudio.core import materials as M  # noqa: E402
from compstudio.core import shell as S  # noqa: E402
from compstudio.core.clt import Lamina, build_laminate, eng_constants, parse_layup, ply_to_lamina  # noqa: E402
from compstudio.core.failure import LoadCase, progressive_failure, strength_ratio  # noqa: E402
from compstudio.core.plate import ss_buckling_nx  # noqa: E402
from compstudio.core.structures import bolted_joint, bonded_joint, open_hole  # noqa: E402

OUT = ROOT / "compstudio" / "assets" / "wiki"
# wiki surfaces (match ui.common.C); series colours: a categorical order checked for colour-vision deficiency
# separation and 3:1 contrast on the dark panel colour, always used in this order
BG, PANEL, BORDER, TEXT, MUTED = "#13161c", "#1a1e26", "#2b3240", "#d9dee8", "#8b95a7"
PAL = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23", "#9887ef"]
DASH = ["-", "--", "-.", ":", (0, (5, 1, 1, 1, 1, 1))]  # second encoding where many lines share a plot

plt.rcParams.update({
    "figure.facecolor": BG, "axes.facecolor": PANEL, "savefig.facecolor": BG, "axes.edgecolor": BORDER,
    "axes.labelcolor": TEXT, "xtick.color": MUTED, "ytick.color": MUTED, "text.color": TEXT, "grid.color": BORDER,
    "axes.grid": True, "grid.linewidth": 0.6, "font.size": 10.5, "font.family": ["Segoe UI", "DejaVu Sans"],
    "legend.frameon": False, "axes.prop_cycle": matplotlib.cycler(color=PAL), "lines.linewidth": 2.0,
    "svg.fonttype": "none", "svg.hashsalt": "composite-studio",
})

T700 = ply_to_lamina(next(p for p in M.BUILTIN_PLIES if p["id"] == "ply-t700-ud"))
HC = next(c for c in M.BUILTIN_CORES if c["id"] == "core-al-3.1")


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.svg", bbox_inches="tight", metadata={"Date": None, "Creator": None})
    if os.environ.get("WIKI_FIG_PNG"):  # preview copies for checking the layout
        fig.savefig(Path(os.environ["WIKI_FIG_PNG"]) / f"{name}.png", bbox_inches="tight", dpi=110)
    plt.close(fig)
    print("wrote", name)


def lam(code, ply=T700):
    return build_laminate([(ply, a) for a in parse_layup(code)])


# ---------------------------------------------------------------- 06 off-axis UD lamina
def fig_offaxis():
    th = np.linspace(0, 90, 181)
    E, G, nu, eta = [], [], [], []
    for a in th:
        e = eng_constants(build_laminate([(T700, float(a))]))
        E.append(e["Ex"] / 1000); G.append(e["Gxy"] / 1000); nu.append(e["nuxy"]); eta.append(-e["etaxyx"])
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.2, 3.5))
    a1.plot(th, E, label="$E_x$")
    a1.plot(th, G, label="$G_{xy}$")
    a1.set_yscale("log"); a1.set_xlabel("ply angle θ (°)"); a1.set_ylabel("modulus (GPa)")
    a1.set_xticks(range(0, 91, 15)); a1.legend()
    a1.annotate(f"$E_x$ halves by {th[np.argmax(np.array(E) < E[0] / 2)]:.0f}°", xy=(th[np.argmax(np.array(E) < E[0] / 2)], E[0] / 2),
                xytext=(25, 60), color=MUTED, arrowprops=dict(arrowstyle="->", color=MUTED))
    a2.plot(th, nu, label=r"$\nu_{xy}$")
    a2.plot(th, eta, label=r"$-\eta_{xy,x}$ (shear coupling)")
    a2.set_xlabel("ply angle θ (°)"); a2.set_xticks(range(0, 91, 15)); a2.legend()
    fig.suptitle("Single T700/epoxy ply loaded off-axis", color=TEXT, fontsize=11)
    save(fig, "4-02-offaxis")


# ---------------------------------------------------------------- 11 failure envelopes
def fig_envelopes():
    phi = np.radians(np.linspace(0, 360, 721))
    dirs = np.stack([np.zeros_like(phi), np.cos(phi), np.sin(phi)], 1)  # σ2–τ12 plane, σ1 = 0
    dirs1 = np.stack([np.cos(phi), np.sin(phi), np.zeros_like(phi)], 1)  # σ1–σ2 plane
    crits = [("maxStress", "Max stress"), ("tsaiWu", "Tsai-Wu"), ("hashin", "Hashin"), ("puck", "Puck"), ("cuntze", "Cuntze")]
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.6, 4.2))
    for (c, lbl), ls in zip(crits, DASH):
        R, _m = strength_ratio(c, dirs, None, T700)
        a1.plot(R * dirs[:, 1], R * dirs[:, 2], label=lbl, ls=ls)
        R1, _m = strength_ratio(c, dirs1, None, T700)
        a2.plot(R1 * dirs1[:, 0], R1 * dirs1[:, 1], label=lbl, ls=ls)
    a1.set_xlabel("σ₂ (MPa)"); a1.set_ylabel("τ₁₂ (MPa)"); a1.set_title("matrix plane (σ₁ = 0)", color=MUTED, fontsize=10)
    a1.set_xlim(-230, 80); a1.set_ylim(0, 140)
    a1.annotate("moderate σ₂ compression\nraises the shear strength\n(Puck, Cuntze, Tsai-Wu)", xy=(-105, 102), xytext=(-225, 118),
                color=MUTED, fontsize=9, arrowprops=dict(arrowstyle="->", color=MUTED))
    a2.set_xlabel("σ₁ (MPa)"); a2.set_ylabel("σ₂ (MPa)"); a2.set_title("fibre–transverse plane (τ₁₂ = 0)", color=MUTED, fontsize=10)
    a2.set_ylim(-230, 80)
    h, lb = a1.get_legend_handles_labels()
    fig.legend(h, lb, loc="lower center", ncol=5, fontsize=9.5, bbox_to_anchor=(0.5, -0.06))
    fig.suptitle("Failure envelopes of a T700/epoxy ply", color=TEXT, fontsize=11)
    save(fig, "5-04-envelopes")


# ---------------------------------------------------------------- 16 sandwich 3-point bend: shear share
def fig_sandwich_shear():
    face = lam("[0/90]s")
    Ef, tf = eng_constants(face)["Ex"], face.h
    L = np.linspace(100, 1000, 200)
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    for (c, G, lbl), col in zip([(10, HC["GL"], "Al honeycomb, c = 10 mm"), (25, HC["GL"], "Al honeycomb, c = 25 mm"),
                                 (25, 30.0, "PMI-type foam G = 30 MPa, c = 25 mm")], PAL):
        d = c + tf
        D, Sx = Ef * tf * d * d / 2, G * d * d / c
        b = L ** 3 / (48 * D); s = L / (4 * Sx)
        ax.plot(L, 100 * s / (b + s), label=lbl, color=col)
    ax.set_xlabel("span L (mm)"); ax.set_ylabel("core shear share of δ (%)"); ax.set_ylim(0, 100)
    ax.set_title(f"3-point bend, {face.h:.2f} mm [0/90]s T700 faces: shear part of the mid-span deflection", color=TEXT, fontsize=10.5)
    ax.legend(fontsize=9)
    save(fig, "6-03-shear-share")


# ---------------------------------------------------------------- 18 plate buckling coefficient
def fig_buckling_k():
    b = 200.0
    ar = np.linspace(0.3, 5, 400)
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    for code, lbl in [("[0/±45/90]s", "quasi-isotropic [0/±45/90]s"), ("[±45]2s", "[±45]2s"), ("[0/90]2s", "cross-ply [0/90]2s")]:
        Lm = lam(code)
        D = Lm.D
        k = [ss_buckling_nx(D, a * b, b) * b * b / (math.pi ** 2 * math.sqrt(D[0][0] * D[1][1])) for a in ar]
        ax.plot(ar, k, label=lbl)
    ax.set_xlabel("aspect ratio a / b (a along the load)"); ax.set_ylabel(r"$k = N_{x,cr} b^2 / (\pi^2\sqrt{D_{11}D_{22}})$")
    ax.set_ylim(0, 12)
    ax.annotate("kinks: the number of half-waves\nalong the load steps m → m + 1", xy=(1.97, 4.5), xytext=(2.4, 9.6), color=MUTED,
                fontsize=9, arrowprops=dict(arrowstyle="->", color=MUTED))
    ax.set_title("Simply supported plate under uniaxial compression: one half-wave per ~b", color=TEXT, fontsize=10.5)
    ax.legend(fontsize=9, loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=3)
    save(fig, "6-05-buckling-k")


# ---------------------------------------------------------------- 20 SP-8007 knock-down
def fig_knockdown():
    Rt = np.linspace(10, 1500, 400)
    ph = np.sqrt(Rt) / 16
    fig, ax = plt.subplots(figsize=(7.2, 3.6))
    ax.plot(Rt, 1 - 0.901 * (1 - np.exp(-ph)), label="axial compression γ")
    ax.plot(Rt, 1 - 0.731 * (1 - np.exp(-ph)), label="bending γ_b")
    ax.axhline(0.67, color=PAL[2], ls="--", lw=1.5, label="torsion γ_t (constant)")
    ax.axhline(0.56, color=PAL[3], ls="--", lw=1.5, label="external pressure γ_p (constant)")
    ax.axvspan(10, 60, color=PAL[0], alpha=0.08)
    ax.text(14, 0.18, "typical FS\nCFRP tubes", color=MUTED, fontsize=9)
    ax.set_xscale("log"); ax.set_ylim(0, 1); ax.set_xlabel("R / t"); ax.set_ylabel("knock-down factor")
    ax.set_title("NASA SP-8007 knock-down factors on the classical buckling load", color=TEXT, fontsize=10.5)
    ax.legend(fontsize=9, loc="upper right")
    save(fig, "6-07-knockdown")


# ---------------------------------------------------------------- 21 shell mesh convergence
def fig_shell_convergence():
    E, nu, t, a, q = 70000.0, 0.3, 4.0, 400.0, 0.01
    G = E / 2.6
    Liso = build_laminate([(Lamina("iso", "Isotropic", False, E, E, G, nu, G, G, t, 2.7, 1, 1, 1, 1, 1, 1), 0.0)])
    ref = 0.00406235 * q * a ** 4 / (E * t ** 3 / (12 * (1 - nu * nu)))
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.4, 3.6))
    for tri, lbl in ((False, "quads (MITC4)"), (True, "triangles (MITC3)")):
        n_side, err = [], []
        for n in (2, 4, 6, 8, 12, 16, 24, 32):
            m = S.surface_mesh("flat", a, a, size=a / n, tri=tri)
            r = S.solve_shell(m, Liso, [(g, "pinned") for k, g in m.groups.items() if k.startswith("Edge")], S.ShellLoads(p=q))
            n_side.append(n); err.append(100 * (r["umax"] / ref - 1))
        a1.plot(n_side, err, "o-", label=lbl, ms=4)
    a1.axhline(0, color=MUTED, lw=1)
    a1.set_xlabel("elements per side"); a1.set_ylabel("error of w_max vs Navier (%)"); a1.set_ylim(-30, 5)
    a1.set_title("SS square plate, uniform pressure", color=MUTED, fontsize=10); a1.legend(fontsize=9)
    # facets on a cylinder: radial expansion error vs degrees per element
    R, Lc = 100.0, 200.0
    Lt = build_laminate([(Lamina("iso", "Isotropic", False, E, E, G, nu, G, G, 2.0, 2.7, 1, 1, 1, 1, 1, 1), 0.0)])
    refc = R * R * Lt.abd[1, 1]
    deg, errc = [], []
    for n in (8, 12, 16, 24, 36, 48, 72):
        m = S.surface_mesh("cyl", Lc, R=R, arc=360, size=2 * math.pi * R / n)
        e0, X = m.groups["End x = 0"], m.nodes
        top, bot, side = e0[np.argmax(X[e0, 2])], e0[np.argmin(X[e0, 2])], e0[np.argmax(X[e0, 1])]
        r = S.solve_shell(m, Lt, [(e0, "x"), ([top, bot], "y"), ([side], "z")], S.ShellLoads(p=1.0))
        deg.append(360 / m.grid[1]); errc.append(100 * (r["un"].mean() / refc - 1))
    a2.plot(deg, errc, "o-", color=PAL[2], ms=4)
    a2.axhline(0, color=MUTED, lw=1)
    a2.set_xlabel("arc per element (°)"); a2.set_ylabel("error of radial w vs pR²a₂₂ (%)")
    a2.set_title("closed tube, internal pressure (flat facets)", color=MUTED, fontsize=10)
    fig.suptitle("Shell elements: mesh convergence", color=TEXT, fontsize=11)
    save(fig, "6-08-convergence")


# ---------------------------------------------------------------- 22 hole size effect
def fig_hole_size():
    D = np.linspace(0.5, 30, 300)
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    for code, col in (("[0/±45/90]s", PAL[0]), ("[0_3/±45]s", PAL[1])):
        Lm = lam(code)
        rr = [open_hole(Lm, d, 1e5, 1.0, 3.8) for d in D]  # very wide plate: no finite-width correction
        Kt = rr[0]["KtInf"]
        ax.plot(D, [r["sigmaPSC"] / r["sigma0"] for r in rr], color=col, label=f"{code}, $K_t$ = {Kt:.1f}: point stress (d₀ = 1 mm)")
        ax.plot(D, [r["sigmaASC"] / r["sigma0"] for r in rr], color=col, ls="--", label="… average stress (a₀ = 3.8 mm)")
        ax.axhline(1 / Kt, color=col, ls=":", lw=1)
        ax.text(0.5, 1 / Kt - 0.045, f"1 / $K_t$ = {1 / Kt:.2f}", color=MUTED, fontsize=9)
    ax.text(30, 0.03, "dotted: fully notch-sensitive limit (large holes)", color=MUTED, fontsize=9, ha="right")
    ax.set_xlabel("hole diameter D (mm), infinite plate"); ax.set_ylabel("σ_N / σ₀"); ax.set_ylim(0, 1)
    ax.set_title("Whitney–Nuismer hole size effect: small holes retain more strength", color=TEXT, fontsize=10.5)
    ax.legend(fontsize=8.5, loc="upper right")
    save(fig, "7-01-hole-size")


# ---------------------------------------------------------------- 23 bolt load share
def fig_bolt_share():
    Lq = lam("[0/±45/90]2s")
    fig, ax = plt.subplots(figsize=(7.2, 3.8))
    for n, col in zip((2, 3, 4, 6), PAL):
        r = bolted_joint(dict(L=Lq, Fbr=600, composite=True), dict(t=3, E=71000, Fbr=900, composite=False), False, 1, n,
                         18, 24, 15, 24, 6, "ti64", 70, 1, 1)
        share = np.array(r["loads"]) / r["Frow"] * 100
        ax.plot(np.arange(1, n + 1), share, "o-", color=col, label=f"{n} columns")
        ax.axhline(100 / n, color=col, ls=":", lw=1)
    ax.set_xlabel("bolt column (1 = where the composite plate's load enters)"); ax.set_ylabel("share of the row load (%)")
    ax.set_xticks(range(1, 7))
    ax.set_title("Single lap, 2.4 mm QI CFRP to 3 mm aluminium, Ø6 Ti bolts: end bolts carry the most\n(dotted: equal share)",
                 color=TEXT, fontsize=10.5)
    ax.legend(fontsize=9)
    save(fig, "7-02-bolt-share")


# ---------------------------------------------------------------- 24 bonded overlap
def fig_overlap():
    Lq = lam("[0/±45/90]2s")
    b, Ga, Ea, ta, tau_a, peel_a = 25.0, 800.0, 2500.0, 0.2, 30.0, 40.0
    ls = np.linspace(5, 80, 60)

    def fail_load(kind, l, which):
        lo, hi = 1.0, 1e6
        for _ in range(60):
            mid = math.sqrt(lo * hi)
            r = bonded_joint(Lq, kind, Ga, Ea, ta, l, b, mid, tau_a, peel_a)
            sf = r["SFshear"] if which == "shear" else r["SFpeel"]
            lo, hi = (mid, hi) if sf > 1 else (lo, mid)
        return lo / 1000

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.6, 3.8))
    for l, col in zip((10, 25, 50), PAL):
        r = bonded_joint(Lq, "double", Ga, Ea, ta, l, b, 5000, tau_a, peel_a)
        a1.plot(np.asarray(r["x"]) / l + 0.5, np.asarray(r["tau"]) / r["tau_avg"], color=col, label=f"l = {l} mm")
    a1.set_xlabel("position along the overlap x / l"); a1.set_ylabel("τ / τ_avg"); a1.legend(fontsize=9)
    a1.set_title("double lap: shear concentrates at the ends", color=MUTED, fontsize=10)
    a2.plot(ls, [fail_load("double", l, "shear") for l in ls], label="double lap, adhesive shear")
    a2.plot(ls, [fail_load("single", l, "shear") for l in ls], label="single lap, adhesive shear")
    a2.plot(ls, [fail_load("single", l, "peel") for l in ls], label="single lap, peel", ls="--")
    a2.set_xlabel("overlap l (mm)"); a2.set_ylabel("failure load (kN)"); a2.legend(fontsize=9)
    a2.set_title("strength stops growing beyond a few load-transfer lengths", color=MUTED, fontsize=10)
    fig.suptitle(f"Bonded 2.4 mm QI CFRP, b = 25 mm, G_a = {Ga:g} MPa, t_a = {ta} mm, τ_allow = {tau_a:g} MPa, "
                 f"σ_peel,allow = {peel_a:g} MPa", color=TEXT, fontsize=10.5)
    save(fig, "7-03-overlap")


# ---------------------------------------------------------------- 00d specific properties
def fig_specific():
    uq = [(T700, a) for a in parse_layup("[0/±45/90]s")]
    q = build_laminate(uq)
    pf = progressive_failure(uq, LoadCase(N=(1, 0, 0)), "puck")
    rho_c = T700.rho
    Eq, Sq = eng_constants(q)["Ex"] / 1000, pf.ultimate / q.h
    mats = [  # (label, group, density g/cm³, E GPa, tensile strength MPa) — typical room-temperature values
        ("Steel S355", 0, 7.85, 210, 510), ("Steel 4130 (normalised)", 0, 7.85, 205, 670),
        ("Al 6061-T6", 0, 2.70, 69, 310), ("Al 7075-T6", 0, 2.81, 72, 570),
        ("Ti-6Al-4V", 0, 4.43, 114, 950), ("Mg AZ31B", 0, 1.77, 45, 260),
        ("CFRP UD 0° (T700 class)", 1, 1.55, T700.E1 / 1000, T700.Xt), ("CFRP quasi-isotropic", 1, rho_c, Eq, Sq),
        ("CFRP fabric 0/90", 1, 1.55, 60, 600),
        ("GFRP UD 0° (E-glass)", 2, 2.0, 40, 1000), ("GFRP quasi-isotropic", 2, 2.0, 19, 400),
        ("Aramid UD 0°", 3, 1.38, 76, 1380),
    ]
    groups = ["metals", "carbon/epoxy", "glass/epoxy", "aramid/epoxy"]
    fig, ax = plt.subplots(figsize=(7.6, 4.6))
    off = {"Steel S355": (-30, -16), "Steel 4130 (normalised)": (-40, 9), "Al 6061-T6": (-14, -16), "Mg AZ31B": (8, 9),
           "Al 7075-T6": (-24, -16), "Ti-6Al-4V": (9, -4), "CFRP fabric 0/90": (6, -4), "GFRP quasi-isotropic": (6, -4)}
    for g, name in enumerate(groups):
        pts = [m for m in mats if m[1] == g]
        ax.scatter([m[4] / m[2] for m in pts], [m[3] / m[2] for m in pts], s=46, color=PAL[g], label=name, zorder=3,
                   edgecolors=PANEL, linewidths=1.5)
        for m in pts:
            ax.annotate(m[0], (m[4] / m[2], m[3] / m[2]), xytext=off.get(m[0], (6, 3)), textcoords="offset points",
                        fontsize=8.5, color=TEXT)
    ax.axhspan(23.5, 27, color=PAL[0], alpha=0.10, lw=0)
    ax.annotate("all common metals:\nE/ρ ≈ 25 GPa per g/cm³", xy=(75, 23.6), xytext=(44, 14.5), color=MUTED, fontsize=9,
                arrowprops=dict(arrowstyle="->", color=MUTED))
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.set_xlim(40, 2500); ax.set_ylim(8, 130)
    ax.set_xlabel("specific tensile strength σ/ρ (MPa per g/cm³)"); ax.set_ylabel("specific stiffness E/ρ (GPa per g/cm³)")
    ax.set_title("Stiffness and strength per unit mass (typical values; composites along the fibres or in-plane)",
                 color=TEXT, fontsize=10)
    ax.legend(fontsize=9, loc="lower right")
    save(fig, "2-01-specific-properties")


# ---------------------------------------------------------------- 00i stress-strain
def fig_stress_strain():
    eps = np.linspace(0, 3.0, 600)  # %
    fig, ax = plt.subplots(figsize=(7.4, 4.2))

    def metal(E, sy, su, eu):  # elastic + power-law hardening to (eu, su), eps in %
        ey = sy / E / 10
        out = np.where(eps < ey, eps / 100 * E * 1000, sy + (su - sy) * np.clip((eps - ey) / (eu - ey), 0, 1) ** 0.35)
        return out

    ax.plot(eps, metal(210, 355, 510, 18), color=PAL[0], label="steel S355 (continues to ~20 %)")
    ax.plot(eps, metal(71.7, 503, 572, 10), color=PAL[0], ls="--", label="Al 7075-T6 (continues to ~10 %)")
    ax.plot(eps, metal(69, 276, 310, 10), color=PAL[0], ls=":", label="Al 6061-T6 (continues to ~10 %)")
    # carbon UD and glass UD: linear to failure
    e_ud = T700.Xt / T700.E1 * 100
    ax.plot([0, e_ud], [0, T700.Xt], color=PAL[1], label="CFRP UD 0° (T700 class)")
    ax.plot([e_ud], [T700.Xt], "x", color=PAL[1], ms=9, mew=2)
    ax.plot([0, 2.5], [0, 1000], color=PAL[2], label="GFRP UD 0° (E-glass)")
    ax.plot([2.5], [1000], "x", color=PAL[2], ms=9, mew=2)
    # quasi-isotropic carbon: progressive failure from the app
    uq = [(T700, a) for a in parse_layup("[0/±45/90]s")]
    q = build_laminate(uq)
    pf = progressive_failure(uq, LoadCase(N=(1, 0, 0)), "puck")
    cv = np.array([(0.0, 0.0)] + [tuple(c) for c in pf.curve])
    ax.plot(cv[:, 1] * 100, cv[:, 0] / q.h, color=PAL[3], label="CFRP quasi-isotropic [0/±45/90]s")
    ax.plot([cv[-1, 1] * 100], [cv[-1, 0] / q.h], "x", color=PAL[3], ms=9, mew=2)
    fp = pf.first_ply / q.h
    efp = np.interp(pf.first_ply, cv[:, 0], cv[:, 1]) * 100
    ax.annotate("first-ply failure\n(90° plies crack)", xy=(efp, fp), xytext=(efp + 0.35, fp - 230), color=MUTED, fontsize=9,
                arrowprops=dict(arrowstyle="->", color=MUTED))
    ax.set_xlim(0, 3); ax.set_ylim(0, 2300)
    ax.set_xlabel("strain (%)"); ax.set_ylabel("stress (MPa)")
    ax.set_title("Tension: composites are linear to brittle failure (×), metals yield", color=TEXT, fontsize=10.5)
    ax.legend(fontsize=8.5, loc="upper right")
    save(fig, "2-06-stress-strain")


# ---------------------------------------------------------------- 4-01 CLT through the thickness
def fig_through_thickness():
    Lq = lam("[0/±45/90]s")
    cases = [("in-plane tension, Nx = 100 N/mm", np.array([100.0, 0, 0, 0, 0, 0])),
             ("bending, Mx = 10 N·mm/mm", np.array([0, 0, 0, 10.0, 0, 0]))]
    fig, axs = plt.subplots(2, 2, figsize=(9.0, 6.4), sharey=True)
    for row, (title, load) in enumerate(cases):
        r = Lq.abd @ load
        e0, k = r[:3], r[3:]
        ae, asg = axs[row]
        zs, ss = [], []
        for p in Lq.plies:  # top to bottom: one continuous line with a step at every interface
            z = np.linspace(p.zt, p.zb, 12)
            zs += list(z); ss += [float((p.Qb @ (e0 + zz * k))[0]) for zz in z]
        zs, ss = np.array(zs), np.array(ss)
        ae.plot((e0[0] + zs * k[0]) * 100, zs, color=PAL[0])
        asg.plot(ss, zs, color=PAL[1])
        asg.fill_betweenx(zs, 0, ss, color=PAL[1], alpha=0.18, lw=0)
        for p in Lq.plies:
            for a_ in (ae, asg):
                a_.axhline(p.zt, color=BORDER, lw=0.8)
            asg.text(1.02, (p.zb + p.zt) / 2, f"{p.angle:+.0f}°".replace("+0°", "0°").replace("+90°", "90°"),
                     transform=asg.get_yaxis_transform(), va="center", fontsize=8.5, color=MUTED)
        ae.axvline(0, color=MUTED, lw=0.8); asg.axvline(0, color=MUTED, lw=0.8)
        ae.set_ylabel("z (mm)"); ae.set_title(f"{title}: strain εx", color=MUTED, fontsize=10)
        asg.set_title("ply stress σx", color=MUTED, fontsize=10)
        ae.set_xlabel("εx (%)"); asg.set_xlabel("σx (MPa)")
    fig.suptitle("Quasi-isotropic [0/±45/90]s T700/epoxy, 1.2 mm: strain is continuous, stress jumps between plies",
                 color=TEXT, fontsize=11)
    fig.tight_layout()
    save(fig, "4-01-through-thickness")


FIGS = [fig_through_thickness, fig_specific, fig_stress_strain, fig_offaxis, fig_envelopes, fig_sandwich_shear, fig_buckling_k, fig_knockdown, fig_shell_convergence, fig_hole_size,
        fig_bolt_share, fig_overlap]

if __name__ == "__main__":
    for f in FIGS:
        f()
