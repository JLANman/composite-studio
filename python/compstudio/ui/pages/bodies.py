"""3D failure bodies: ply failure surfaces in (σ1, σ2, τ12) space and laminate first-ply failure bodies in resultant space."""
from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import QCheckBox

from ... import project as prj
from ...core.clt import build_laminate, ply_to_lamina
from ...core.failure import CRITERIA, MODE_LABEL, MODES, laminate_failure_body, laminate_sf_directions, strength_ratio
from ..common import (PALETTE, Combo, ComboSlider, Flow, Num, Page, PlotView, Row, Tiles, card, hbox, layout, note, scene, tabs, tone_sf, vbox)

MODE_COL = {0: "#555b66", 1: "#4f8cff", 2: "#1f4fb8", 3: "#f3b24a", 4: "#b8731f", 5: "#3ccf91", 6: "#ff8f4f", 7: "#ff5c8a", 8: "#b57bff"}
COMP = [(0, "Nx"), (1, "Ny"), (2, "Nxy"), (3, "Mx"), (4, "My"), (5, "Mxy")]


def _mode_scale():
    cs = []
    for k in range(9):
        cs += [[k / 9, MODE_COL[k]], [(k + 1) / 9, MODE_COL[k]]]
    return cs


def mode_surface(X, Y, Z, mode, name, opacity=0.9, show_scale=True):
    present = sorted(set(np.unique(mode).tolist()))
    return dict(type="surface", x=X.tolist(), y=Y.tolist(), z=Z.tolist(), surfacecolor=(mode + 0.5).tolist(), cmin=0, cmax=9,
                colorscale=_mode_scale(), opacity=opacity, name=name, showscale=show_scale,
                customdata=np.vectorize(lambda m: MODE_LABEL.get(MODES[int(m)], ""))(mode).tolist(),
                hovertemplate="%{x:.4g}, %{y:.4g}, %{z:.4g}<br>%{customdata}<extra>" + name + "</extra>",
                colorbar=dict(title=dict(text="mode"), tickvals=[k + 0.5 for k in present],
                              ticktext=[MODES[k] for k in present], len=0.7, thickness=14),
                lighting=dict(ambient=0.55, diffuse=0.7, specular=0.25, roughness=0.6), contours=dict(z=dict(show=False)))


def flat_surface(X, Y, Z, name, color, opacity):
    return dict(type="surface", x=X.tolist(), y=Y.tolist(), z=Z.tolist(), surfacecolor=np.zeros_like(X).tolist(),
                colorscale=[[0, color], [1, color]], showscale=False, opacity=opacity, name=name, showlegend=True,
                hovertemplate="%{x:.4g}, %{y:.4g}, %{z:.4g}<extra>" + name + "</extra>",
                lighting=dict(ambient=0.55, diffuse=0.7, specular=0.2))


class BodiesPage(Page):
    title = "3D failure bodies"
    wiki = "5-07-failure-bodies"

    def build(self):
        # ---- ply body
        f = Flow(6)
        self.ply = f.add("Ply material", Combo(width=280))
        self.res = f.add("Resolution", Combo([("24", "coarse"), ("40", "medium"), ("64", "fine")], "40"))
        self.opa = f.add("Opacity", Num(0.55, 60))
        self.pt = [f.add(lbl, Num(v), "MPa") for lbl, v in (("σ1 point", 800), ("σ2 point", 20), ("τ12 point", 40))]
        self.chk = {c: QCheckBox(n) for c, n in CRITERIA}
        self.chk["tsaiWu"].setChecked(True)
        self.chk["maxStress"].setChecked(True)
        for w in [self.ply, self.res]:
            w.picked.connect(lambda _v: self.schedule())
        for w in [self.opa] + self.pt:
            w.value.connect(lambda _v: self.schedule())
        for w in self.chk.values():
            w.toggled.connect(lambda _v: self.schedule())
        self.plyTiles = Tiles(8)
        self.pPly = PlotView(640)
        ply_tab = vbox(card("", f, Row(*self.chk.values()),
                            note("One criterion: the surface is coloured by failure mode. Several: each body gets one colour so you can compare. "
                                 "The white marker is the stress point; the dashed ray shows where it would reach the first body."),
                            self.plyTiles), hbox(self.pPly, ComboSlider(self.ply, "Ply\nmaterial"), stretches=[1, 0]))
        # ---- laminate body
        g = Flow(6)
        self.lam = g.add("Laminate", Combo(width=280))
        self.lcrit = g.add("Criterion", Combo(CRITERIA, "tsaiWu"))
        self.ca, self.cb, self.cc = (g.add(lbl, Combo(COMP, d)) for lbl, d in (("Axis 1", 0), ("Axis 2", 1), ("Axis 3", 2)))
        self.color = g.add("Colour by", Combo([("mode", "failure mode"), ("ply", "governing ply")], "mode"))
        self.lres = g.add("Resolution", Combo([("20", "coarse"), ("32", "medium"), ("48", "fine")], "32"))
        self.lpt = [g.add(f"Load point, axis {k + 1}", Num(v)) for k, v in enumerate((300, 100, 50))]
        for w in [self.lam, self.lcrit, self.ca, self.cb, self.cc, self.color, self.lres]:
            w.picked.connect(lambda _v: self.schedule())
        for w in self.lpt:
            w.value.connect(lambda _v: self.schedule())
        self.lamTiles = Tiles(6)
        self.pLam = PlotView(640)
        lam_tab = vbox(card("", g, note("First-ply failure surface of the laminate in the space of three force/moment resultants "
                                        "(the other three are zero). Every point on the surface is a load combination that fails the first ply. "
                                        "Thermal residual stresses are not included here."), self.lamTiles), self.pLam)
        self.tabs = tabs((ply_tab, "Ply failure body (σ1, σ2, τ12)"), (lam_tab, "Laminate failure body (N / M space)"))
        self.tabs.currentChanged.connect(lambda _i: self.schedule())
        self.add(self.tabs, 1)

    def refresh(self):
        p = self.store.p
        self.ply.sync(self.ply_items())
        self.lam.sync(self.lam_items(), self.lam.id() or p.get("activeLaminate"))
        if self.tabs.currentIndex() == 0:
            self._ply()
        else:
            self._lam()

    def _ply(self):
        m = ply_to_lamina(prj.find(self.store.p["plies"], self.ply.id()))
        n = int(self.res.id())
        chosen = [(c, nm) for c, nm in CRITERIA if self.chk[c].isChecked()]
        if not chosen:
            raise ValueError("Tick at least one criterion.")
        from ...core.failure import ply_failure_body
        data = []
        pt = np.array([w.get() for w in self.pt])
        tiles = []
        for k, (c, nm) in enumerate(chosen):
            X, Y, Z, mode = ply_failure_body(m, c, n_theta=n, n_phi=2 * n)
            if len(chosen) == 1:
                data.append(mode_surface(X, Y, Z, mode, nm, self.opa.get()))
            else:
                data.append(flat_surface(X, Y, Z, nm, PALETTE[[cc for cc, _ in CRITERIA].index(c)], self.opa.get()))
            sf, md = strength_ratio(c, pt, None, m)
            tiles.append((f"SF {nm}", float(sf), f"mode {MODES[int(md)]}", tone_sf(float(sf))))
        sf_min = min(t[1] for t in tiles)
        data.append(dict(type="scatter3d", x=[pt[0]], y=[pt[1]], z=[pt[2]], mode="markers", marker=dict(size=6, color="white"), name="stress point"))
        if np.isfinite(sf_min) and sf_min > 0:
            q = pt * sf_min
            data.append(dict(type="scatter3d", x=[0, q[0]], y=[0, q[1]], z=[0, q[2]], mode="lines", line=dict(color="white", dash="dash", width=4), name="ray to failure"))
        self.plyTiles.set(tiles)
        lay = layout(f"{m.name}", legend=True, height=640)
        lay["scene"] = scene("σ1 (MPa)", "σ2 (MPa)", "τ12 (MPa)", aspect="cube")
        lay["margin"] = dict(l=0, r=0, t=34, b=0)
        self.pPly.show_fig(dict(data=data, layout=lay))

    def _lam(self):
        comps = (self.ca.id(), self.cb.id(), self.cc.id())
        if len(set(comps)) < 3:
            raise ValueError("Pick three different resultant components.")
        L = build_laminate(prj.laminate_layers(self.store.p, self.lam.id()))
        c = self.lcrit.id()
        n = int(self.lres.id())
        X, Y, Z, ply, mode = laminate_failure_body(L, comps, c, n_theta=n, n_phi=2 * n)
        if self.color.id() == "mode":
            surf = mode_surface(X, Y, Z, mode, "first-ply failure", 0.85)
        else:
            nply = len(L.plies)
            surf = dict(type="surface", x=X.tolist(), y=Y.tolist(), z=Z.tolist(), surfacecolor=(ply + 1).tolist(), cmin=1, cmax=max(nply, 2),
                        colorscale="Turbo", opacity=0.85, colorbar=dict(title=dict(text="ply"), len=0.7, thickness=14),
                        hovertemplate="%{x:.4g}, %{y:.4g}, %{z:.4g}<br>ply %{surfacecolor}<extra></extra>")
        names = dict(COMP)
        # load point: three chosen components from the inputs (labelled by the chosen axes)
        v = np.zeros(6)
        for k, w in zip(comps, self.lpt):
            v[k] = w.get()
        sf, gp, gm = laminate_sf_directions(L, v[None, :], c)
        data = [surf, dict(type="scatter3d", x=[v[comps[0]]], y=[v[comps[1]]], z=[v[comps[2]]], mode="markers", marker=dict(size=6, color="white"), name="load point")]
        if np.isfinite(sf[0]):
            q = v * sf[0]
            data.append(dict(type="scatter3d", x=[0, q[comps[0]]], y=[0, q[comps[1]]], z=[0, q[comps[2]]], mode="lines", line=dict(color="white", dash="dash", width=4), name="ray"))
        for w, k in zip(self.lpt, comps):
            w.setToolTip(f"{names[k]} value of the load point")
        self.lamTiles.set([("SF of load point", float(sf[0]), "", tone_sf(float(sf[0]))),
                           ("Governing ply", f"{int(gp[0]) + 1}" if gp[0] >= 0 else "—"), ("Mode", MODE_LABEL.get(MODES[int(gm[0])], "")),
                           ("Max " + names[comps[0]], float(np.nanmax(X)), ""), ("Max " + names[comps[1]], float(np.nanmax(Y)), ""),
                           ("Max " + names[comps[2]], float(np.nanmax(Z)), "")])
        unit = lambda k: "N/mm" if k < 3 else "N·mm/mm"
        lay = layout(f"{prj.find(self.store.p['laminates'], self.lam.id())['name']} — {dict(CRITERIA)[c]}", legend=True, height=640)
        lay["scene"] = scene(*(f"{names[k]} ({unit(k)})" for k in comps), aspect="cube")
        lay["margin"] = dict(l=0, r=0, t=34, b=0)
        self.pLam.show_fig(dict(data=data, layout=lay))
