"""Laminate analysis: response, ply stresses, first-ply & progressive failure, envelopes and design charts."""
from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import QCheckBox

from ... import project as prj
from ...core.clt import LoadCase, Teps, build_laminate, solve_response
from ...core.failure import CRITERIA, MODE_LABEL, failure_envelope, first_ply_failure, progressive_failure
from ...core.structures import carpet, polar_stiffness
from ..common import (C, PALETTE, Combo, Flow, Num, Page, PlotView, Row, Table, Tiles, button, card, exportable, fmt, layout,
                      note, tabs, tone_sf, vbox)

COMP = [(0, "Nx"), (1, "Ny"), (2, "Nxy"), (3, "Mx"), (4, "My"), (5, "Mxy")]


def _denoise(vals, rel=1e-9):
    """Zero floating-point noise (e.g. 1e-19 curvatures of a symmetric laminate) relative to the largest value."""
    a = np.asarray(vals, dtype=float)
    m = np.abs(a).max() if a.size else 0.0
    return np.where(np.abs(a) < rel * (m or 1.0), 0.0, a)


def _midplane(v6, h):
    """Mid-plane strains/curvatures with noise removed (curvatures compared as κ·h/2 against the strains)."""
    v = np.asarray(v6, dtype=float)
    scale = np.concatenate([np.ones(3), np.full(3, h / 2)])
    return _denoise(v * scale) / scale


PROFILE_LABELS = {("strain", "xy"): ("εx", "εy", "γxy"), ("strain", "12"): ("ε1", "ε2", "γ12"),
                  ("stress", "xy"): ("σx", "σy", "τxy"), ("stress", "12"): ("σ1", "σ2", "τ12")}


def _profile_values(ply, pr, mech6, kind, axes):
    """(total, mechanical-only) values at the top and bottom of one ply, shape (2, 3); strains in µε, stresses in MPa.
    ply: the laminate's PlyState (for Q̄), pr: its PlyResponse."""
    zs = pr.z[[0, 2]]
    em = mech6[None, :3] + zs[:, None] * mech6[None, 3:]  # mechanical strain in laminate axes
    if kind == "strain":
        tot = (pr.strainG if axes == "xy" else pr.strain12)[[0, 2]] * 1e6
        mech = (em if axes == "xy" else em @ Teps(pr.angle).T) * 1e6
    else:
        tot = (pr.stressG if axes == "xy" else pr.stress12)[[0, 2]]
        mech = em @ ply.Qb.T if axes == "xy" else pr.mech12[[0, 2]]
    return tot, mech


def profile_fig(L, r, kind="strain", axes="xy", title=None, gov=None):
    """Through-thickness profiles, one panel per component sharing the z axis.

    Ply bands are shaded (cores in a different tone) and labelled with ply number and angle. Strain in laminate axes is
    linear through the thickness; in material axes, and every stress, it jumps at the ply interfaces, so each ply is
    drawn from its top to its bottom and consecutive plies are joined by a horizontal step. When a thermal or moisture
    load acts, the mechanical-only part is drawn dashed: the difference is the residual (free-expansion) part.
    gov: the governing ply of the first-ply failure check (highlighted in red), or None."""
    labels = PROFILE_LABELS[(kind, axes)]
    unit = "µε" if kind == "strain" else "MPa"
    hygro = bool(np.any(np.abs(r.thermal) > 0) or np.any(np.abs(r.moisture) > 0))
    z, tot, mech, info = [], [], [], []
    for pr in r.plies:
        t_, m_ = _profile_values(L.plies[pr.index], pr, r.mech, kind, axes)
        z += [float(pr.z[0]), float(pr.z[2])]
        tot += list(t_); mech += list(m_)
        info += [[pr.index + 1, f"{pr.angle:g}°" if not pr.is_core else "core", pr.name]] * 2
    tot, mech = np.array(tot), np.array(mech)
    n, gap, right = 3, 0.045, 0.9
    w = (right - gap * (n - 1)) / n
    data, ann, lay_axes = [], [], {}
    for c in range(n):
        xa = "x" if c == 0 else f"x{c + 1}"
        vt, vm = _denoise(tot[:, c]), _denoise(mech[:, c])
        vals = np.concatenate([vt, vm if hygro else vt, [0.0]])
        lo, hi = float(vals.min()), float(vals.max())
        pad = 0.08 * (hi - lo) if hi > lo else 1.0
        hov = f"ply %{{customdata[0]}} (%{{customdata[1]}})<br>z = %{{y:.4g}} mm<br>{labels[c]} = %{{x:.4g}} {unit}<extra>%{{fullData.name}}</extra>"
        data.append(dict(type="scatter", x=vt.tolist(), y=z, xaxis=xa, yaxis="y", mode="lines", name="total" if hygro else labels[c],
                         line=dict(width=2.4, color=PALETTE[c]), customdata=info, hovertemplate=hov, showlegend=False))
        if hygro:
            data.append(dict(type="scatter", x=vm.tolist(), y=z, xaxis=xa, yaxis="y", mode="lines", name="mechanical only",
                             line=dict(width=1.6, color=PALETTE[c], dash="dash"), customdata=info, hovertemplate=hov,
                             showlegend=False))
        x0 = c * (w + gap)
        lay_axes["xaxis" if c == 0 else f"xaxis{c + 1}"] = dict(
            domain=[x0, x0 + w], anchor="y", range=[lo - pad, hi + pad], zeroline=True, zerolinecolor="#6a7488", zerolinewidth=1.2,
            gridcolor=C["border"], linecolor=C["border"], title=dict(text=f"{labels[c]} ({unit})"))
    if hygro:  # neutral legend entries for the two line styles (each panel has its own colour)
        for nm, dash in (("total (with residual thermal/moisture part)", "solid"), ("mechanical only", "dash")):
            data.append(dict(type="scatter", x=[None], y=[None], mode="lines", name=nm, hoverinfo="skip",
                             line=dict(color=C["muted"], width=2, dash=dash)))
    zmin, zmax = float(min(z)), float(max(z))
    zp = 0.02 * ((zmax - zmin) or 1.0)
    shapes = []
    for k, pr in enumerate(r.plies):
        crit = gov is not None and gov.index == pr.index
        fill = ("rgba(255,92,92,0.16)" if crit else "rgba(243,178,74,0.10)" if pr.is_core
                else "rgba(255,255,255,0.035)" if k % 2 == 0 else "rgba(0,0,0,0)")
        shapes.append(dict(type="rect", xref="paper", x0=0, x1=right, y0=float(pr.z[2]), y1=float(pr.z[0]), fillcolor=fill,
                           line=dict(width=0), layer="below"))
        shapes.append(dict(type="line", xref="paper", x0=0, x1=right, y0=float(pr.z[0]), y1=float(pr.z[0]),
                           line=dict(color=C["border"], width=1)))
    # labels: one per ply when there is room (≥ 3 % of the height), otherwise one per run of thin plies
    span = (zmax - zmin) or 1.0
    run = []

    def flush():
        if run:
            a_, b_ = run[0], run[-1]
            hit = gov is not None and any(q.index == gov.index for q in run)
            txt = f"plies {a_.index + 1}–{b_.index + 1}" if len(run) > 1 else f"{a_.index + 1} · {a_.angle:g}°"
            ann.append(dict(xref="paper", x=right + 0.01, y=float((a_.z[0] + b_.z[2]) / 2), xanchor="left", showarrow=False,
                            text=txt + (f" ◀ FPF ply {gov.index + 1}" if hit else ""), font=dict(size=10, color=C["bad"] if hit else C["muted"])))
            run.clear()

    for pr in r.plies:
        crit = gov is not None and gov.index == pr.index
        if pr.is_core or (pr.z[0] - pr.z[2]) >= 0.03 * span:
            flush()
            ann.append(dict(xref="paper", x=right + 0.01, y=float(pr.z[1]), xanchor="left", showarrow=False,
                            text=f"{pr.index + 1} · {'core' if pr.is_core else f'{pr.angle:g}°'}" + (" ◀ FPF" if crit else ""),
                            font=dict(size=10, color=C["bad"] if crit else C["muted"])))
        else:
            run.append(pr)
    flush()
    lay = layout(title, None, "z (mm)", legend=hygro, shapes=shapes, annotations=ann,
                 yaxis=dict(range=[zmin - zp, zmax + zp], zeroline=False), margin=dict(r=20))
    lay.update(lay_axes)
    if hygro:
        lay["legend"] = dict(orientation="h", x=right, xanchor="right", y=1.0, yanchor="bottom", bgcolor="rgba(0,0,0,0)")
        lay["margin"] = {**lay["margin"], "t": 62}
    lay["hovermode"] = "closest"
    return dict(data=data, layout=lay)


PROFILE_NOTE = ("Strain in laminate axes is linear through the thickness (ε0 + z·κ); ply stresses, and strains in each ply's "
                "material axes, jump at every ply interface. With ΔT or ΔM, dashed lines show the mechanical part only; the "
                "difference to the total is the residual part from the plies' constrained thermal and moisture expansion. "
                "Shaded bands: plies (orange: core, red: the ply that fails first, FPF); hover for values.")


class AnalysisPage(Page):
    title = "Laminate analysis"
    wiki = "5-01-response"

    def build(self):
        f = Flow(6)
        self.lam = f.add("Laminate", Combo(width=260))
        self.crit = f.add("Failure criterion", Combo(CRITERIA, "tsaiWu"))
        self.N = [f.add(lbl, Num(v), u) for lbl, v, u in (("Nx", 100, "N/mm"), ("Ny", 0, "N/mm"), ("Nxy", 0, "N/mm"))]
        self.Mm = [f.add(lbl, Num(0), u) for lbl, u in (("Mx", "N·mm/mm"), ("My", "N·mm/mm"), ("Mxy", "N·mm/mm"))]
        self.dT = f.add("ΔT", Num(0), "K")
        self.dM = f.add("ΔM moisture", Num(0), "%")
        self.pre = QCheckBox("Thermal/moisture stresses act as a pre-stress (not scaled by SF)")
        self.pre.setChecked(True)
        self.lam.picked.connect(lambda _v: self.schedule())
        self.crit.picked.connect(lambda _v: self.schedule())
        self.pre.toggled.connect(lambda _v: self.schedule())
        for w in self.N + self.Mm + [self.dT, self.dM]:
            w.value.connect(lambda _v: self.schedule())
        self.add(card("Load case", f, self.pre))
        self.summary = Tiles(6)
        self.add(self.summary)
        # response
        self.tResp = Table()
        self.respAxes = Combo([("xy", "Laminate axes (x-y)"), ("12", "Material axes (1-2)")], "xy")
        self.respAxes.picked.connect(lambda _v: self.schedule())
        self.pResp = PlotView(460)
        self.pRespS = PlotView(460)
        # stresses
        self.axes = Combo([("12", "Material axes (1-2)"), ("xy", "Laminate axes (x-y)")], "12")
        self.axes.picked.connect(lambda _v: self.schedule())
        self.tStress = Table()
        self.pStress = PlotView(460)
        # fpf
        self.tFPF = Table()
        # pfa
        self.pPF = PlotView(380)
        self.tPF = Table()
        # envelope
        self.ei, self.ej = Combo(COMP, 0), Combo(COMP, 1)
        self.envcrit = {c: QCheckBox(n) for c, n in CRITERIA}
        for c in ("tsaiWu", "maxStress", "puck"):
            self.envcrit[c].setChecked(True)
        for w in (self.ei, self.ej):
            w.picked.connect(lambda _v: self.schedule())
        for w in self.envcrit.values():
            w.toggled.connect(lambda _v: self.schedule())
        self.pEnv = PlotView(520)
        # charts
        self.pPolar = PlotView(420)
        self.cprop = Combo([("Ex", "Ex"), ("Ey", "Ey"), ("Gxy", "Gxy"), ("nuxy", "νxy")], "Ex")
        self.cprop.picked.connect(lambda _v: self.schedule())
        self.pCarpet = PlotView(420)
        self.tabs = tabs(
            (vbox(self.tResp, Row(self.respAxes), note(PROFILE_NOTE), self.pResp, self.pRespS), "Response"),
            (vbox(Row(self.axes, button("Export ply stresses CSV", self.export_stress)), self.tStress, self.pStress), "Ply stresses & strains"),
            (vbox(note("Strength ratio SF: the mechanical load can be multiplied by SF before the ply fails (FI = 1/SF). "
                       "Checked at the top, middle and bottom of each ply."), self.tFPF), "First-ply failure"),
            (vbox(note("Ply-discount progressive failure along the proportional mechanical load path (load factor × load case). "
                       "Matrix/shear failure: E2, G12 × 0.01; fibre failure: E1, E2, G12 × 1e-4. Ultimate = first fibre failure."), self.pPF, self.tPF), "Progressive failure"),
            (vbox(Row(self.ei, self.ej, *self.envcrit.values()), self.pEnv), "Failure envelope"),
            (vbox(self.pPolar, Row(self.cprop), self.pCarpet), "Design charts"),
        )
        self.tabs.currentChanged.connect(lambda _i: self.schedule())
        self.add(self.tabs, 1)

    def open_arg(self, lam_id):
        self.lam.set(lam_id)

    def lc(self):
        return LoadCase(N=tuple(w.get() for w in self.N), M=tuple(w.get() for w in self.Mm), dT=self.dT.get(), dM=self.dM.get())

    def refresh(self):
        p = self.store.p
        self.lam.sync(self.lam_items(), self.lam.id() or p.get("activeLaminate"))
        layers = prj.laminate_layers(p, self.lam.id())
        L = build_laminate(layers)
        lc = self.lc()
        crit = self.crit.id()
        r = solve_response(L, lc)
        fpf = first_ply_failure(L, lc, crit, residual_as_prestress=self.pre.isChecked())
        g = fpf.governing
        mid = _midplane(np.concatenate([r.eps0, r.kappa]), L.h)
        self.summary.set([("First-ply SF", fpf.SF, "", tone_sf(fpf.SF)), ("Governing ply", f"{g.index + 1} ({g.angle:g}°)" if g else "—"),
                          ("Mode", MODE_LABEL.get(g.mode, g.mode) if g else "—"), ("Where", g.where if g else "—"),
                          ("ε0x", mid[0] * 1e6, "µε"), ("κx", mid[3], "1/mm")])
        tab = self.tabs.currentIndex()
        if tab == 0:
            names = ["ε0x", "ε0y", "γ0xy", "κx [1/mm]", "κy [1/mm]", "κxy [1/mm]"]
            mech, therm, moist = (_midplane(v, L.h) for v in (r.mech, r.thermal, r.moisture))
            tot = _midplane(r.mech + r.thermal + r.moisture, L.h)
            self.tResp.set_rows([[names[i], fmt(mech[i] * (1e6 if i < 3 else 1)), fmt(therm[i] * (1e6 if i < 3 else 1)),
                                  fmt(moist[i] * (1e6 if i < 3 else 1)), fmt(tot[i] * (1e6 if i < 3 else 1))] for i in range(6)],
                                ["Mid-plane (strains in µε)", "Mechanical", "Thermal", "Moisture", "Total"])
            ax = self.respAxes.id()
            where = "laminate axes x-y" if ax == "xy" else "material axes 1-2 of each ply"
            self.pResp.show_fig(profile_fig(L, r, "strain", ax, f"Strain through the thickness ({where})", g))
            self.pRespS.show_fig(profile_fig(L, r, "stress", ax, f"Ply stress through the thickness ({where})", g))
        elif tab == 1:
            xy = self.axes.id() == "xy"
            rows = []
            lbl = ("σx", "σy", "τxy", "εx", "εy", "γxy") if xy else ("σ1", "σ2", "τ12", "ε1", "ε2", "γ12")
            Sall = np.array([pr.stressG if xy else pr.stress12 for pr in r.plies])
            Eall = np.array([pr.strainG if xy else pr.strain12 for pr in r.plies])
            tol = lambda A: 1e-9 * (np.abs(A).max(axis=(0, 1)) + 1e-300)  # noqa: E731  per component
            Sall = np.where(np.abs(Sall) < tol(Sall), 0.0, Sall)
            Eall = np.where(np.abs(Eall) < tol(Eall), 0.0, Eall)
            for pr, S, E in zip(r.plies, Sall, Eall):
                pr_z = np.where(np.abs(pr.z) < 1e-9 * L.h, 0.0, pr.z)
                for k, w in enumerate(("top", "mid", "bot")):
                    rows.append([f"{pr.index + 1}", f"{pr.angle:g}", w, fmt(pr_z[k], 4)] + [fmt(v, 4) for v in S[k]] + [fmt(v * 1e6, 4) for v in E[k]])
            self.stress_rows = ([("Ply", "Angle", "Pos", "z mm") + tuple(f"{l} [MPa]" for l in lbl[:3]) + tuple(f"{l} [µε]" for l in lbl[3:])], rows)
            self.tStress.set_rows(rows, list(self.stress_rows[0][0]))
            where = "laminate axes x-y" if xy else "material axes 1-2 of each ply"
            self.pStress.show_fig(profile_fig(L, r, "stress", "xy" if xy else "12", f"Ply stress through the thickness ({where})", g))
        elif tab == 2:
            rows = []
            for pf in fpf.plies:
                rows.append([str(pf.index + 1), f"{pf.angle:g}", pf.name, (fmt(pf.SF), tone_sf(pf.SF)), fmt(pf.FI), MODE_LABEL.get(pf.mode, pf.mode), pf.where])
            self.tFPF.set_rows(rows, ["Ply", "Angle", "Material", "SF", "FI", "Mode", "At"])
        elif tab == 3:
            pf = progressive_failure(layers, LoadCase(lc.N, lc.M), crit)
            lf = [c[0] for c in pf.curve]
            st = [c[1] * 1e6 for c in pf.curve]
            self.pPF.show_fig(dict(data=[dict(type="scatter", x=st, y=lf, mode="lines+markers", name="load path", line=dict(shape="linear"))],
                                   layout=layout(f"First ply ×{fmt(pf.first_ply)} · ultimate ×{fmt(pf.ultimate)} ({pf.reason})",
                                                 "strain along the load direction (µε)", "load factor")))
            self.tPF.set_rows([[str(e["step"]), fmt(e["load"]), fmt(e["strain"] * 1e6), ", ".join(f"ply {i + 1} ({a:g}°) {MODE_LABEL.get(m, m)}" for i, a, m in e["plies"])]
                               for e in pf.events], ["Step", "Load factor", "Strain µε", "Plies failing"])
        elif tab == 4:
            i, j = self.ei.id(), self.ej.id()
            if i == j:
                raise ValueError("Pick two different load components for the envelope.")
            data = []
            for k, (c, n) in enumerate(CRITERIA):
                if not self.envcrit[c].isChecked():
                    continue
                x, y, _ply, _m = failure_envelope(L, i, j, c, 144)
                data.append(dict(type="scatter", x=x.tolist(), y=y.tolist(), mode="lines", name=n, line=dict(color=PALETTE[k])))
            v = [*lc.N, *lc.M]
            data.append(dict(type="scatter", x=[v[i]], y=[v[j]], mode="markers", name="load case", marker=dict(size=10, color="white", symbol="x")))
            u = dict(COMP)
            unit = lambda c: "N/mm" if c < 3 else "N·mm/mm"
            self.pEnv.show_fig(dict(data=data, layout=layout("First-ply failure envelope (no thermal pre-stress)", f"{u[i]} ({unit(i)})", f"{u[j]} ({unit(j)})",
                                                             yaxis=dict(scaleanchor="x" if (i < 3) == (j < 3) else None))))
        elif tab == 5:
            pol = polar_stiffness(layers, 5)
            th = [q["theta"] for q in pol]
            self.pPolar.show_fig(dict(data=[dict(type="scatterpolar", theta=th, r=[q[k] for q in pol], name=n, mode="lines")
                                            for k, n in (("Ex", "Ex(θ)"), ("Exf", "Ex flexural(θ)"), ("Gxy", "Gxy(θ)"))],
                                      layout={**layout("Stiffness vs. in-plane rotation (MPa)"),
                                              "polar": dict(bgcolor=C["panel"], radialaxis=dict(gridcolor=C["border"]), angularaxis=dict(gridcolor=C["border"]))}))
            ply = next((l for l, _a in layers if not l.is_core), None)
            if ply:
                cp = carpet(ply, self.cprop.id(), 10)
                data = [dict(type="scatter", x=[q[0] for q in pts], y=[q[1] for q in pts], name=f"{p0}% 0°", mode="lines+markers") for p0, pts in cp.items()]
                self.pCarpet.show_fig(dict(data=data, layout=layout(f"Carpet plot — {ply.name}: [0/±45/90] family", "% ±45° plies", self.cprop.currentText())))

    def export_stress(self):
        if hasattr(self, "stress_rows"):
            exportable(self, "ply-stresses.csv", self.stress_rows[0][0], self.stress_rows[1])
