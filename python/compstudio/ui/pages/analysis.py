"""Laminate analysis: response, ply stresses, first-ply & progressive failure, envelopes and design charts."""
from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import QCheckBox

from ... import project as prj
from ...core.clt import LoadCase, build_laminate, solve_response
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


def thickness_fig(title, xlabel, z, series, z_ifaces):
    """Through-thickness profile of several quantities against z. The x range is padded and always includes 0 —
    otherwise a constant profile (vertical line) sits exactly on the plot border and is invisible.
    Dotted lines mark the ply interfaces."""
    vals = [_denoise(v) for v, _n in series]
    allv = np.concatenate(vals) if vals else np.zeros(1)
    lo, hi = min(float(allv.min()), 0.0), max(float(allv.max()), 0.0)
    pad = 0.08 * (hi - lo) if hi > lo else 1.0
    zmin, zmax = float(min(z_ifaces)), float(max(z_ifaces))
    zp = 0.03 * ((zmax - zmin) or 1.0)
    data = [dict(type="scatter", x=v.tolist(), y=[float(t) for t in z], name=n, mode="lines+markers", marker=dict(size=5), line=dict(width=2.2))
            for v, (_v, n) in zip(vals, series)]
    shapes = [dict(type="line", xref="paper", x0=0, x1=1, y0=float(t), y1=float(t), line=dict(color=C["border"], width=1, dash="dot")) for t in z_ifaces]
    return dict(data=data, layout=layout(title, xlabel, "z (mm)", xaxis=dict(range=[lo - pad, hi + pad], zeroline=True, zerolinecolor="#5a6478"),
                                         yaxis=dict(range=[zmin - zp, zmax + zp]), shapes=shapes))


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
        self.pResp = PlotView(380)
        # stresses
        self.axes = Combo([("12", "Material axes (1-2)"), ("xy", "Laminate axes (x-y)")], "12")
        self.axes.picked.connect(lambda _v: self.schedule())
        self.tStress = Table()
        self.pStress = PlotView(420)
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
            (vbox(self.tResp, self.pResp), "Response"),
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
            z, ex, ey, gxy = [], [], [], []
            for pr in r.plies:
                for k in (0, 2):
                    z.append(pr.z[k]); ex.append(pr.strainG[k, 0] * 1e6); ey.append(pr.strainG[k, 1] * 1e6); gxy.append(pr.strainG[k, 2] * 1e6)
            zi = sorted({float(pr.z[0]) for pr in r.plies} | {float(pr.z[2]) for pr in r.plies})
            self.pResp.show_fig(thickness_fig("Strain through the thickness (global x-y)", "strain (µε)", z, [(ex, "εx"), (ey, "εy"), (gxy, "γxy")], zi))
        elif tab == 1:
            xy = self.axes.id() == "xy"
            rows, z, s1, s2, s3 = [], [], [], [], []
            lbl = ("σx", "σy", "τxy", "εx", "εy", "γxy") if xy else ("σ1", "σ2", "τ12", "ε1", "ε2", "γ12")
            for pr in r.plies:
                S = pr.stressG if xy else pr.stress12
                E = pr.strainG if xy else pr.strain12
                for k, w in enumerate(("top", "mid", "bot")):
                    rows.append([f"{pr.index + 1}", f"{pr.angle:g}", w, fmt(pr.z[k], 4)] + [fmt(v, 4) for v in S[k]] + [fmt(v * 1e6, 4) for v in E[k]])
                for k in (0, 2):
                    z.append(pr.z[k]); s1.append(S[k, 0]); s2.append(S[k, 1]); s3.append(S[k, 2])
            self.stress_rows = ([("Ply", "Angle", "Pos", "z mm") + tuple(f"{l} [MPa]" for l in lbl[:3]) + tuple(f"{l} [µε]" for l in lbl[3:])], rows)
            self.tStress.set_rows(rows, list(self.stress_rows[0][0]))
            zi = sorted({float(pr.z[0]) for pr in r.plies} | {float(pr.z[2]) for pr in r.plies})
            self.pStress.show_fig(thickness_fig("Ply stresses through the thickness", "stress (MPa)", z, [(s1, lbl[0]), (s2, lbl[1]), (s3, lbl[2])], zi))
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
