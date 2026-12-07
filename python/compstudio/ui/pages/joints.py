"""Joints: open hole, bolted and bonded."""
from __future__ import annotations

import numpy as np

from ... import project as prj
from ...core.failure import CRITERIA
from ...core.structures import FASTENERS, bolted_joint, bonded_joint, open_hole
from ..common import (Combo, Flow, Num, Page, PlotView, Table, Tiles, card, fmt, hbox, layout, note, tone_sf)


class OpenHolePage(Page):
    title = "Open-hole strength"
    wiki = "22-open-hole"

    def build(self):
        f = Flow(6)
        self.lam = f.add("Laminate", Combo(width=260))
        self.crit = f.add("Un-notched strength criterion", Combo(CRITERIA, "maxStress"))
        self.D = f.add("Hole diameter D", Num(6.35), "mm")
        self.W = f.add("Width W (0 = infinite)", Num(38.1), "mm")
        self.d0 = f.add("Point-stress distance d0", Num(1.0), "mm")
        self.a0 = f.add("Average-stress distance a0", Num(3.8), "mm")
        for w in (self.lam, self.crit):
            w.picked.connect(lambda _v: self.schedule())
        for w in (self.D, self.W, self.d0, self.a0):
            w.value.connect(lambda _v: self.schedule())
        self.add(card("Open hole under uniaxial Nx", f, note("Lekhnitskii orthotropic Kt; Whitney-Nuismer point (PSC) and average (ASC) stress criteria. "
                                                             "Calibrate d0 / a0 from open-hole tests of your laminate family (typical 1 mm / 3.8 mm for carbon/epoxy).")))
        self.tiles = Tiles(6)
        self.add(self.tiles)
        self.plot = PlotView(400)
        self.add(card("Stress concentration ahead of the hole", self.plot))

    def refresh(self):
        self.lam.sync(self.lam_items(), self.lam.id() or self.store.p.get("activeLaminate"))
        L = prj.laminate(self.store.p, self.lam.id())
        r = open_hole(L, self.D.get(), self.W.get(), self.d0.get(), self.a0.get(), self.crit.id())
        self.tiles.set([("Kt (infinite plate)", r["KtInf"]), ("Kt (finite width)", r["Kt"]), ("Un-notched strength", r["sigma0"], "MPa"),
                        ("Notched strength PSC", r["sigmaPSC"], "MPa"), ("Notched strength ASC", r["sigmaASC"], "MPa"),
                        ("Strength retention PSC", r["retPSC"] * 100, "%"), ("Notched Nx (PSC)", r["NxPSC"], "N/mm")])
        self.plot.show_fig(dict(data=[dict(type="scatter", x=r["x"].tolist(), y=r["ratio"].tolist(), name="σx / σ∞")],
                                layout=layout(None, "distance from hole centre (mm)", "σx / σ∞",
                                              shapes=[dict(type="line", x0=self.D.get() / 2 + self.d0.get(), x1=self.D.get() / 2 + self.d0.get(), yref="paper", y0=0, y1=1, line=dict(dash="dot", color="#888"))])))


class BoltedPage(Page):
    title = "Bolted joint"
    wiki = "23-bolted"

    def build(self):
        f = Flow(6)
        self.p1 = f.add("Plate 1 laminate", Combo(width=240))
        self.p1br = f.add("Plate 1 bearing allowable", Num(600), "MPa")
        self.p2kind = f.add("Plate 2", Combo([("metal", "Metal"), ("lam", "Laminate")], "metal"))
        self.p2 = f.add("Plate 2 laminate", Combo(width=240))
        self.p2t = f.add("Plate 2 metal t", Num(3), "mm")
        self.p2E = f.add("Plate 2 metal E", Num(71000), "MPa")
        self.p2br = f.add("Plate 2 bearing allowable", Num(900), "MPa")
        self.lap = f.add("Joint", Combo([("single", "Single lap"), ("double", "Double lap")], "single"))
        self.rows = f.add("Rows (across width)", Num(1, 60))
        self.cols = f.add("Columns (along load)", Num(2, 60))
        self.d = f.add("Bolt Ø", Num(6), "mm")
        self.fast = f.add("Fastener", Combo([(k, v[0]) for k, v in FASTENERS.items()], "ti64"))
        self.e = f.add("Edge distance e", Num(18), "mm")
        self.pitch = f.add("Pitch (along load)", Num(24), "mm")
        self.side = f.add("Side distance", Num(15), "mm")
        self.rp = f.add("Row pitch", Num(24), "mm")
        self.F = f.add("Line load across width", Num(70), "N/mm")
        self.ke = f.add("Environmental factor ke", Num(1.0))
        self.kcs = f.add("Countersink factor", Num(1.0))
        for w in (self.p1, self.p2kind, self.p2, self.lap, self.fast):
            w.picked.connect(lambda _v: self.schedule())
        for w in (self.p1br, self.p2t, self.p2E, self.p2br, self.rows, self.cols, self.d, self.e, self.pitch, self.side, self.rp, self.F, self.ke, self.kcs):
            w.value.connect(lambda _v: self.schedule())
        self.add(card("Lap joint", f, note("Huth fastener flexibility + spring chain gives the load share between bolt columns. Margins MS = allowable/applied − 1.")))
        self.tiles = Tiles(6)
        self.add(self.tiles)
        self.tm = Table()
        self.plot = PlotView(320)
        self.add(hbox(card("Margins of safety", self.tm), card("Bolt load share", self.plot), stretches=[1, 1]))

    def refresh(self):
        p = self.store.p
        self.p1.sync(self.lam_items(), self.p1.id() or p.get("activeLaminate"))
        self.p2.sync(self.lam_items())
        L1 = prj.laminate(p, self.p1.id())
        pl1 = dict(L=L1, Fbr=self.p1br.get(), composite=True)
        pl2 = dict(L=prj.laminate(p, self.p2.id()), Fbr=self.p2br.get(), composite=True) if self.p2kind.id() == "lam" else \
            dict(t=self.p2t.get(), E=self.p2E.get(), Fbr=self.p2br.get(), composite=False)
        r = bolted_joint(pl1, pl2, self.lap.id() == "double", int(self.rows.get()), int(self.cols.get()), self.e.get(), self.pitch.get(), self.side.get(),
                         self.rp.get(), self.d.get(), self.fast.id(), self.F.get(), self.ke.get(), self.kcs.get())
        g = r["governing"]
        self.tiles.set([("Joint width", r["W"], "mm"), ("Load per row", r["Frow"], "N"), ("Fastener stiffness", r["kb"], "N/mm"),
                        ("Governing", g[0]), ("Min MS", g[1], "", "ok" if g[1] >= 0.2 else ("warn" if g[1] >= 0 else "bad")),
                        ("Warnings", "; ".join(r["warnings"]) or "none", "", "warn" if r["warnings"] else "ok")])
        self.tm.set_rows([[n, (fmt(ms), "ok" if ms >= 0.2 else ("warn" if ms >= 0 else "bad"))] for n, ms in r["margins"]], ["Check", "MS"])
        self.plot.show_fig(dict(data=[dict(type="bar", x=[f"bolt {i + 1}" for i in range(len(r["loads"]))], y=r["loads"])],
                                layout=layout(None, None, "bolt load (N)", legend=False)))


class BondedPage(Page):
    title = "Bonded joint"
    wiki = "24-bonded"

    def build(self):
        f = Flow(6)
        self.lam = f.add("Adherend laminate", Combo(width=260))
        self.kind = f.add("Joint", Combo([("single", "Single lap (Goland-Reissner)"), ("double", "Balanced double lap (Volkersen)")], "single"))
        self.Ga = f.add("Adhesive Ga", Num(800), "MPa")
        self.Ea = f.add("Adhesive Ea", Num(2500), "MPa")
        self.ta = f.add("Bondline ta", Num(0.2), "mm")
        self.l = f.add("Overlap l", Num(25), "mm")
        self.b = f.add("Width b", Num(25), "mm")
        self.P = f.add("Load P", Num(5000), "N")
        self.tau = f.add("Shear allowable", Num(30), "MPa")
        self.peel = f.add("Peel allowable", Num(40), "MPa")
        for w in (self.lam, self.kind):
            w.picked.connect(lambda _v: self.schedule())
        for w in (self.Ga, self.Ea, self.ta, self.l, self.b, self.P, self.tau, self.peel):
            w.value.connect(lambda _v: self.schedule())
        self.add(card("Adhesive joint", f))
        self.tiles = Tiles(6)
        self.add(self.tiles)
        self.plot = PlotView(380)
        self.add(card("Adhesive shear stress along the overlap", self.plot))

    def refresh(self):
        self.lam.sync(self.lam_items(), self.lam.id() or self.store.p.get("activeLaminate"))
        L = prj.laminate(self.store.p, self.lam.id())
        r = bonded_joint(L, self.kind.id(), self.Ga.get(), self.Ea.get(), self.ta.get(), self.l.get(), self.b.get(), self.P.get(), self.tau.get(), self.peel.get())
        self.tiles.set([("Average shear", r["tau_avg"], "MPa"), ("Peak shear", r["tau_max"], "MPa"), ("Peak peel", r["peel_max"], "MPa"),
                        ("SF shear", r["SFshear"], "", tone_sf(r["SFshear"])), ("SF peel", r["SFpeel"], "", tone_sf(r["SFpeel"])),
                        ("Bending factor k", r["k"]), ("Method", r["method"])])
        self.plot.show_fig(dict(data=[dict(type="scatter", x=np.asarray(r["x"]).tolist(), y=np.asarray(r["tau"]).tolist(), fill="tozeroy", name="τ")],
                                layout=layout(None, "x along overlap (mm)", "τ (MPa)", legend=False)))
