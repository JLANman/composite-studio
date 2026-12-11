"""Joints: open hole, bolted and bonded."""
from __future__ import annotations

import numpy as np

from ... import project as prj
from ...core.failure import CRITERIA
from ...core.structures import FASTENERS, bolted_joint, bonded_joint, has_core, open_hole, skin_thickness
from ..common import (Combo, Flow, Num, Page, PlotView, Table, Tiles, card, fmt, hbox, layout, note, tone_sf)

SECTION_NOTE = ("Sandwich panels come from the Sandwich panels page. “As is”: faces + core; the core adds its (small) in-plane "
                "stiffness and its thickness (bolt bending), while strengths use the skins only. “Skins only”: the core is "
                "removed and the top and bottom skins are bonded directly onto each other into one laminate (e.g. where the "
                "core is ramped down at a joint).")
BOLT_NOTE = (" Bolt through a sandwich as is: bearing and shear-out on the skin next to the mating plate (the thinner skin, "
             "as the side is not set; both skins for the middle plate of a double lap), net section on both skins.")


class _Section:
    """Section picker of one joint plate: kind (laminate / sandwich as is / sandwich skins only) and which one."""

    def __init__(self, page: Page, f: Flow, label: str, kinds=prj.SECTION_KINDS, default="lam"):
        self.page = page
        self.kind = f.add(f"{label} section", Combo(kinds, default))
        self.sec = f.add(label, Combo(width=260))
        for w in (self.kind, self.sec):
            w.picked.connect(lambda _v: page.schedule())

    def laminate(self):
        p, kind = self.page.store.p, self.kind.id()
        items = self.page.lam_items() if kind == "lam" else self.page.sw_items()
        if not items:
            raise ValueError("No sandwich panels defined yet: add one on the Sandwich panels page." if kind != "lam"
                             else "No laminates defined yet.")
        ids = [k for k, _l in items]
        cur = self.sec.id()
        self.sec.sync(items, cur if cur in ids else (p.get("activeLaminate") if kind == "lam" else None))
        return prj.joint_section(p, kind, self.sec.id())


def _thickness_tiles(L, name="Laminate"):
    if has_core(L):
        return [(f"{name} t · skins", f"{L.h:.3g} · {skin_thickness(L):.3g}", "mm")]
    return [(f"{name} t", L.h, "mm")]


class OpenHolePage(Page):
    title = "Open-hole strength"
    wiki = "7-01-open-hole"

    def build(self):
        f = Flow(6)
        self.sec = _Section(self, f, "Laminate / sandwich")
        self.crit = f.add("Un-notched strength criterion", Combo(CRITERIA, "maxStress"))
        self.D = f.add("Hole diameter D", Num(6.35), "mm")
        self.W = f.add("Width W (0 = infinite)", Num(38.1), "mm")
        self.d0 = f.add("Point-stress distance d0", Num(1.0), "mm")
        self.a0 = f.add("Average-stress distance a0", Num(3.8), "mm")
        self.crit.picked.connect(lambda _v: self.schedule())
        for w in (self.D, self.W, self.d0, self.a0):
            w.value.connect(lambda _v: self.schedule())
        self.add(card("Open hole under uniaxial Nx", f, note("Lekhnitskii orthotropic Kt; Whitney-Nuismer point (PSC) and average (ASC) stress criteria. "
                                                             "Calibrate d0 / a0 from open-hole tests of your laminate family (typical 1 mm / 3.8 mm for carbon/epoxy). "
                                                             "Stresses are over the skin thickness; for a sandwich compare the notched line load Nx. "
                                                             + SECTION_NOTE + BOLT_NOTE)))
        self.tiles = Tiles(6)
        self.add(self.tiles)
        self.plot = PlotView(400)
        self.add(card("Stress concentration ahead of the hole", self.plot))

    def refresh(self):
        L = self.sec.laminate()
        r = open_hole(L, self.D.get(), self.W.get(), self.d0.get(), self.a0.get(), self.crit.id())
        self.tiles.set([("Kt (infinite plate)", r["KtInf"]), ("Kt (finite width)", r["Kt"]), ("Un-notched strength", r["sigma0"], "MPa"),
                        ("Notched strength PSC", r["sigmaPSC"], "MPa"), ("Notched strength ASC", r["sigmaASC"], "MPa"),
                        ("Strength retention PSC", r["retPSC"] * 100, "%"), ("Notched Nx (PSC)", r["NxPSC"], "N/mm")] + _thickness_tiles(L))
        self.plot.show_fig(dict(data=[dict(type="scatter", x=r["x"].tolist(), y=r["ratio"].tolist(), name="σx / σ∞")],
                                layout=layout(None, "distance from hole centre (mm)", "σx / σ∞",
                                              shapes=[dict(type="line", x0=self.D.get() / 2 + self.d0.get(), x1=self.D.get() / 2 + self.d0.get(), yref="paper", y0=0, y1=1, line=dict(dash="dot", color="#888"))])))


class BoltedPage(Page):
    title = "Bolted joint"
    wiki = "7-02-bolted"

    def build(self):
        f = Flow(6)
        self.p1 = _Section(self, f, "Plate 1")
        self.p1br = f.add("Plate 1 bearing allowable", Num(600), "MPa")
        self.p2 = _Section(self, f, "Plate 2", [("metal", "Metal")] + prj.SECTION_KINDS, "metal")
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
        for w in (self.lap, self.fast):
            w.picked.connect(lambda _v: self.schedule())
        for w in (self.p1br, self.p2t, self.p2E, self.p2br, self.rows, self.cols, self.d, self.e, self.pitch, self.side, self.rp, self.F, self.ke, self.kcs):
            w.value.connect(lambda _v: self.schedule())
        self.add(card("Lap joint", f, note("Huth fastener flexibility + spring chain gives the load share between bolt columns. Margins MS = allowable/applied − 1. "
                                           + SECTION_NOTE + BOLT_NOTE)))
        self.tiles = Tiles(6)
        self.add(self.tiles)
        self.tm = Table()
        self.plot = PlotView(320)
        self.add(hbox(card("Margins of safety", self.tm), card("Bolt load share", self.plot), stretches=[1, 1]))

    def refresh(self):
        metal = self.p2.kind.id() == "metal"
        for w in (self.p2t, self.p2E):
            w.parentWidget().setVisible(metal)
        self.p2.sec.parentWidget().setVisible(not metal)
        L1 = self.p1.laminate()
        pl1 = dict(L=L1, Fbr=self.p1br.get(), composite=True)
        pl2 = dict(t=self.p2t.get(), E=self.p2E.get(), Fbr=self.p2br.get(), composite=False) if metal else \
            dict(L=self.p2.laminate(), Fbr=self.p2br.get(), composite=True)
        r = bolted_joint(pl1, pl2, self.lap.id() == "double", int(self.rows.get()), int(self.cols.get()), self.e.get(), self.pitch.get(), self.side.get(),
                         self.rp.get(), self.d.get(), self.fast.id(), self.F.get(), self.ke.get(), self.kcs.get())
        g = r["governing"]
        self.tiles.set([("Joint width", r["W"], "mm"), ("Load per row", r["Frow"], "N"), ("Fastener stiffness", r["kb"], "N/mm"),
                        ("Governing", g[0]), ("Min MS", g[1], "", "ok" if g[1] >= 0.2 else ("warn" if g[1] >= 0 else "bad")),
                        ("Warnings", "; ".join(r["warnings"]) or "none", "", "warn" if r["warnings"] else "ok")]
                       + _thickness_tiles(L1, "Plate 1") + ([] if metal else _thickness_tiles(pl2["L"], "Plate 2"))
                       + [(f"Plate {i} bearing t (loaded skin)", r[f"plate{i}"]["t_bear"], "mm")
                          for i, pl in ((1, pl1), (2, pl2)) if pl.get("L") is not None and has_core(pl["L"])])
        self.tm.set_rows([[n, (fmt(ms), "ok" if ms >= 0.2 else ("warn" if ms >= 0 else "bad"))] for n, ms in r["margins"]], ["Check", "MS"])
        self.plot.show_fig(dict(data=[dict(type="bar", x=[f"bolt {i + 1}" for i in range(len(r["loads"]))], y=r["loads"])],
                                layout=layout(None, None, "bolt load (N)", legend=False)))


class BondedPage(Page):
    title = "Bonded joint"
    wiki = "7-03-bonded"

    def build(self):
        f = Flow(6)
        self.sec = _Section(self, f, "Adherend", [k for k in prj.SECTION_KINDS if k[0] != "sw"])
        self.kind = f.add("Joint", Combo([("single", "Single lap (Goland-Reissner)"), ("double", "Balanced double lap (Volkersen)")], "single"))
        self.Ga = f.add("Adhesive Ga", Num(800), "MPa")
        self.Ea = f.add("Adhesive Ea", Num(2500), "MPa")
        self.ta = f.add("Bondline ta", Num(0.2), "mm")
        self.l = f.add("Overlap l", Num(25), "mm")
        self.b = f.add("Width b", Num(25), "mm")
        self.P = f.add("Load P", Num(5000), "N")
        self.tau = f.add("Shear allowable", Num(30), "MPa")
        self.peel = f.add("Peel allowable", Num(40), "MPa")
        self.kind.picked.connect(lambda _v: self.schedule())
        for w in (self.Ga, self.Ea, self.ta, self.l, self.b, self.P, self.tau, self.peel):
            w.value.connect(lambda _v: self.schedule())
        self.add(card("Adhesive joint", f, note("The adherends' membrane stiffness A, bending stiffness D and thickness come from the "
                                                "laminate (classic E·t and E·t³/12 for a solid one). A sandwich panel can be "
                                                "used as “skins only”: the core ramped down and the two skins bonded together "
                                                "into one adherend. A lap bonded onto one skin of a full sandwich is not "
                                                "covered: its load has to pass through the core in shear, which needs a "
                                                "different model.")))
        self.tiles = Tiles(6)
        self.add(self.tiles)
        self.plot = PlotView(380)
        self.add(card("Adhesive shear stress along the overlap", self.plot))

    def refresh(self):
        L = self.sec.laminate()
        r = bonded_joint(L, self.kind.id(), self.Ga.get(), self.Ea.get(), self.ta.get(), self.l.get(), self.b.get(), self.P.get(), self.tau.get(), self.peel.get())
        self.tiles.set([("Average shear", r["tau_avg"], "MPa"), ("Peak shear", r["tau_max"], "MPa"), ("Peak peel", r["peel_max"], "MPa"),
                        ("SF shear", r["SFshear"], "", tone_sf(r["SFshear"])), ("SF peel", r["SFpeel"], "", tone_sf(r["SFpeel"])),
                        ("Bending factor k", r["k"]), ("Method", r["method"])] + _thickness_tiles(L, "Adherend"))
        self.plot.show_fig(dict(data=[dict(type="scatter", x=np.asarray(r["x"]).tolist(), y=np.asarray(r["tau"]).tolist(), fill="tozeroy", name="τ")],
                                layout=layout(None, "x along overlap (mm)", "τ (MPa)", legend=False)))
