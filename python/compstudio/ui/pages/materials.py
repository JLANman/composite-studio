"""Material library, ply calculator and micromechanics pages."""
from __future__ import annotations

from PySide6.QtWidgets import QLineEdit

from ...core import materials as M
from ...core.micromechanics import MICRO_MODELS, coupon_check, laminate_density, micro_to_ply, micromechanics, ply_faw, ply_thickness, ply_vf, vf_sweep
from ..common import (PALETTE, Combo, DictTable, Flow, Num, Page, PlotView, Row, Tiles, button, card, layout, note, tabs, vbox)


class LibraryPage(Page):
    title = "Material library"
    wiki = "1-03-material-properties"
    KINDS = [("plies", "Plies", M.PLY_FIELDS, "ply"), ("cores", "Cores", M.CORE_FIELDS, "core"),
             ("fibers", "Fibres", M.FIBER_FIELDS, "fib"), ("matrices", "Resins", M.MATRIX_FIELDS, "mat")]

    def build(self):
        self.add(note("Built-in materials (grey) are typical handbook values and are read-only — duplicate one to edit it. "
                      "Replace them with supplier datasheets or coupon results before signing anything off. Double-click a cell to edit."))
        self.tables = {}
        pages = []
        for key, label, fields, _p in self.KINDS:
            cols = [(k, f"{lbl}\n[{u}]" if u else lbl, "text" if k in ("name", "kind", "type", "source") else "num") for k, lbl, u in fields]
            t = DictTable(cols)
            t.edited.connect(lambda d, k: self.store.touch(self))
            self.tables[key] = t
            pages.append((vbox(Row(button("Duplicate selected", lambda _=False, k=key: self.dup(k)),
                                   button("New blank", lambda _=False, k=key: self.new(k)),
                                   button("Delete selected", lambda _=False, k=key: self.delete(k), danger=True)), t), label))
        self.tabs = tabs(*pages)
        self.add(self.tabs, 1)

    def refresh(self):
        for key, t in self.tables.items():
            if t.rows is not self.store.p[key] or len(t.rows) != t.rowCount():
                t.set_rows(self.store.p[key])

    def _sel(self, key):
        i = self.tables[key].selected_index()
        return i

    def dup(self, key):
        i = self._sel(key)
        lst = self.store.p[key]
        if i is None:
            return
        prefix = dict((k, p) for k, _l, _f, p in self.KINDS)[key]
        m = M.clone(lst[i], id=M.uid(prefix), name=lst[i]["name"] + " (copy)")
        lst.append(m)
        self.tables[key].set_rows(lst)
        self.store.touch(self)

    def new(self, key):
        lst = self.store.p[key]
        prefix = dict((k, p) for k, _l, _f, p in self.KINDS)[key]
        base = M.clone(lst[0], id=M.uid(prefix), name="New material", source="")
        lst.append(base)
        self.tables[key].set_rows(lst)
        self.store.touch(self)

    def delete(self, key):
        i = self._sel(key)
        lst = self.store.p[key]
        if i is None or lst[i].get("builtIn"):
            return
        del lst[i]
        self.tables[key].set_rows(lst)
        self.store.touch(self)


class PlyCalcPage(Page):
    title = "Ply calculator"
    wiki = "3-04-ply-calc"

    def build(self):
        f = Flow(4)
        self.faw = f.add("Fibre areal weight FAW", Num(200), "g/m²")
        self.rhof = f.add("Fibre density ρf", Num(1.78), "g/cm³")
        self.rhom = f.add("Resin density ρm", Num(1.2), "g/cm³")
        self.vf = f.add("Fibre volume fraction Vf", Num(0.55))
        self.t = f.add("…or cured ply thickness", Num(0.22), "mm")
        for w in (self.faw, self.rhof, self.rhom, self.vf, self.t):
            w.value.connect(lambda _v: self.schedule())
        self.out = Tiles(6)
        self.add(card("Fibre areal weight · fibre volume fraction · thickness", f, self.out,
                      note("t = FAW / (1000 ρf Vf): any two of FAW, Vf and t give the third. Resin content by weight follows from ρf, ρm and Vf (void-free).")))
        g = Flow(4)
        self.c = {k: g.add(lbl, Num(v), u) for k, lbl, v, u in [
            ("mass", "Coupon mass", 3.4, "g"), ("L", "Length", 100, "mm"), ("W", "Width", 25, "mm"), ("tt", "Thickness", 1.1, "mm"),
            ("n", "Number of plies", 5, ""), ("FAW", "FAW", 200, "g/m²")]}
        for w in self.c.values():
            w.value.connect(lambda _v: self.schedule())
        self.cout = Tiles(6)
        self.add(card("Coupon check — weigh and measure a cured coupon", g, self.cout,
                      note("Uses the fibre/resin densities above. Void content < 2 % is typical for autoclave prepreg; oven/VBO 2–5 %.")))
        self.add(note(""), 1)

    def refresh(self):
        FAW, rf, rm, Vf, t = self.faw.get(), self.rhof.get(), self.rhom.get(), self.vf.get(), self.t.get()
        th = ply_thickness(FAW, rf, Vf)
        vf_t = ply_vf(FAW, rf, t)
        rho = laminate_density(Vf, rf, rm)
        Wf = Vf * rf / rho
        self.out.set([("Ply thickness at Vf", th, "mm"), ("Vf at thickness", vf_t), ("FAW for thickness at Vf", ply_faw(t, rf, Vf), "g/m²"),
                      ("Laminate density", rho, "g/cm³"),
                      ("Resin weight fraction", (1 - Wf) * 100, "%"), ("Ply areal mass", th * rho * 1000, "g/m²")])
        c = {k: w.get() for k, w in self.c.items()}
        r = coupon_check(c["mass"], c["L"], c["W"], c["tt"], int(c["n"]), c["FAW"], rf, rm)
        self.cout.set([("Density", r["rhoC"], "g/cm³"), ("Fibre weight fraction", r["Wf"] * 100, "%"), ("Vf", r["Vf"] * 100, "%"),
                       ("Resin volume", r["Vm"] * 100, "%"), ("Voids", r["Vv"] * 100, "%", "ok" if r["Vv"] < 0.02 else ("warn" if r["Vv"] < 0.05 else "bad")),
                       ("Cured ply thickness", r["plyT"], "mm")])


class MicroPage(Page):
    title = "Micromechanics"
    wiki = "3-01-micromechanics"

    def build(self):
        f = Flow(5)
        self.fib = f.add("Fibre", Combo(width=200))
        self.mat = f.add("Resin", Combo(width=200))
        self.model = f.add("Model", Combo([(k, n) for k, n, _ in MICRO_MODELS], "mixed"))
        self.vf = f.add("Vf", Num(0.58))
        self.t = f.add("Ply thickness (for saving)", Num(0.15), "mm")
        self.name = QLineEdit("Micromechanics ply")
        self.name.setFixedWidth(240)
        for w in (self.fib, self.mat, self.model):
            w.picked.connect(lambda _v: self.schedule())
        for w in (self.vf, self.t):
            w.value.connect(lambda _v: self.schedule())
        self.tiles = Tiles(6)
        self.modelnote = note("")
        self.add(card("Fibre + matrix → UD lamina", f, self.modelnote, self.tiles,
                      Row(self.name, button("Save as ply material", self.save, primary=True))))
        self.plot = PlotView(420)
        self.add(card("Properties vs fibre volume fraction (all models)", self.plot))

    def refresh(self):
        p = self.store.p
        self.fib.sync([(x["id"], x["name"]) for x in p["fibers"]])
        self.mat.sync([(x["id"], x["name"]) for x in p["matrices"]])
        f = next(x for x in p["fibers"] if x["id"] == self.fib.id())
        m = next(x for x in p["matrices"] if x["id"] == self.mat.id())
        md = self.model.id()
        self.modelnote.setText(dict((k, n2) for k, _n, n2 in MICRO_MODELS)[md])
        r = micromechanics(f, m, self.vf.get(), md)
        self.res = (r, f, m)
        self.tiles.set([("E1", r["E1"], "MPa"), ("E2", r["E2"], "MPa"), ("G12", r["G12"], "MPa"), ("ν12", r["nu12"]), ("G23", r["G23"], "MPa"),
                        ("ρ", r["rho"], "g/cm³"), ("α1", r["a1"], "1/K"), ("α2", r["a2"], "1/K"), ("Xt (est.)", r["Xt"], "MPa"),
                        ("Xc (est.)", r["Xc"], "MPa"), ("β2", r["b2"], "1/%M")])
        data = []
        for i, (k, n, _) in enumerate(MICRO_MODELS):
            sw = vf_sweep(f, m, k)
            vf = [s["Vf"] for s in sw]
            data.append(dict(type="scatter", x=vf, y=[s["E2"] for s in sw], name=f"E2 · {n.split(' (')[0]}", line=dict(color=PALETTE[i]), yaxis="y"))
            data.append(dict(type="scatter", x=vf, y=[s["G12"] for s in sw], name=f"G12 · {n.split(' (')[0]}", line=dict(color=PALETTE[i], dash="dot"), yaxis="y"))
        sw = vf_sweep(f, m, "rom")
        data.append(dict(type="scatter", x=[s["Vf"] for s in sw], y=[s["E1"] for s in sw], name="E1 (ROM)", line=dict(color="#ddd", width=3), yaxis="y2"))
        self.plot.show_fig(dict(data=data, layout=layout(x="Vf", y="E2, G12 (MPa)", yaxis2=dict(title=dict(text="E1 (MPa)"), overlaying="y", side="right", gridcolor="rgba(0,0,0,0)"),
                                                         shapes=[dict(type="line", x0=self.vf.get(), x1=self.vf.get(), yref="paper", y0=0, y1=1, line=dict(dash="dot", color="#888"))])))

    def save(self):
        r, f, m = self.res
        ply = micro_to_ply(self.name.text() or "Micromechanics ply", r, m, self.t.get(), self.vf.get())
        ply["id"] = M.uid("ply")
        self.store.p["plies"].append(ply)
        self.store.touch(self)
        self.error.show_error(None)
        self.modelnote.setText(f"Saved “{ply['name']}” to the library (strengths other than Xt/Xc are matrix-based guesses — edit them).")
