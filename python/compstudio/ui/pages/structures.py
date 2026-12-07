"""Structures: Ritz plate, beam/column, sandwich panel definitions, laminated tube."""
from __future__ import annotations

import copy
import math

import numpy as np
from PySide6.QtWidgets import QCheckBox, QLineEdit, QListWidget

from ... import project as prj
from ...core import materials as M
from ...core.failure import CRITERIA, MODE_LABEL
from ...core.plate import PlateInput, plate_buckling, plate_deflection, plate_vibration, section_from_laminate, validate_edges
from ...core.sandwich import BEAM_CASES, local_limits, sandwich_beam, sandwich_column, sandwich_props, sandwich_section
from ...core.structures import BEAM_FREQ, COLUMN_K, laminate_beam, tube_analysis
from ..common import (C, PALETTE, Combo, Flow, Num, Page, PlotView, Row, Table, Tiles, button, card, fmt, hbox, layout, note, scene,
                      tone_sf, vbox)

EDGE = [("S", "Simply supported"), ("C", "Clamped"), ("F", "Free")]


def surface_fig(field, title, zlabel="w (normalised)", height=520, scale=None):
    z = np.asarray(field.w)
    lay = layout(title, legend=False, height=height)
    lay["scene"] = scene("x (mm)", "y (mm)", zlabel, aspect="manual",
                         aspectratio=dict(x=1, y=float(field.y[-1] / field.x[-1]), z=0.35))
    lay["margin"] = dict(l=0, r=0, t=34, b=0)
    return dict(data=[dict(type="surface", x=field.x.tolist(), y=field.y.tolist(), z=z.tolist(), colorscale="RdBu", reversescale=True,
                           cmid=0, colorbar=dict(thickness=14, len=0.7), contours=dict(z=dict(show=True, usecolormap=True, project=dict(z=True))))],
                layout=lay)


class _SectionPicker:
    """Laminate-or-sandwich section selector shared by plate and beam pages."""

    def make_section_inputs(self, f: Flow):
        self.kind = f.add("Section", Combo([("lam", "Solid laminate"), ("sw", "Sandwich panel")], "sw"))
        self.secid = f.add("Laminate / sandwich", Combo(width=280))
        self.kind.picked.connect(lambda _v: (self._sync_sec(), self.schedule()))
        self.secid.picked.connect(lambda _v: self.schedule())

    def _sync_sec(self):
        items = self.lam_items() if self.kind.id() == "lam" else self.sw_items()
        self.secid.sync(items)


class PlatePage(Page, _SectionPicker):
    title = "Plate — buckling · deflection · vibration"
    wiki = "18-plate"

    def build(self):
        f = Flow(6)
        self.make_section_inputs(f)
        self.a = f.add("Length a (x)", Num(500), "mm")
        self.b = f.add("Width b (y)", Num(400), "mm")
        self.edges = [f.add(lbl, Combo(EDGE, "S")) for lbl in ("Edge x = 0", "Edge x = a", "Edge y = 0", "Edge y = b")]
        self.dmode = f.add("D matrix", Combo([("original", "Full D (with D16, D26)"), ("noTwist", "D16 = D26 = 0"), ("reduced", "Reduced D − B A⁻¹ B")], "original"))
        self.terms = f.add("Ritz terms per direction", Num(8, 60))
        self.conv = QCheckBox("Convergence check (+2 terms)")
        self.mode = Combo([("buck", "Buckling"), ("defl", "Deflection"), ("vib", "Vibration")], "buck")
        g = Flow(6)
        self.N = [g.add(l, Num(v), "N/mm") for l, v in (("Nx (compression −)", -100), ("Ny", 0), ("Nxy", 0))]
        self.q = g.add("Pressure q", Num(0.01), "MPa")
        self.P = g.add("Patch load P", Num(0), "N")
        self.patch = g.add("Patch size", Num(20), "mm")
        self.madd = g.add("Added mass", Num(0), "kg/m²")
        self.solve_btn = button("Solve", self.solve, primary=True)
        self.add(card("Plate", f, Row(self.mode, self.conv, self.solve_btn), g,
                      note("Rayleigh-Ritz, first-order shear deformation (FSDT). In-plane loads N are used for buckling, and for vibration as a pre-stress. "
                           "Sandwich sections use the full-stack D with sandwich shear stiffness Gc·d²/c.")))
        self.tiles = Tiles(6)
        self.add(self.tiles)
        self.vmode = Combo([("0", "Mode 1")], "0")
        self.vmode.picked.connect(lambda _v: self._show_vib())
        self.plot = PlotView(540)
        self.plot2 = PlotView(380)
        self.modes = Table()
        self.add(card("Result", Row(self.vmode), self.plot, self.modes, self.plot2))
        self.vmode.hide()
        self.modes.hide()
        self.plot2.hide()

    def refresh(self):
        self._sync_sec()
        if not getattr(self, "_solved_once", False):
            self._solved_once = True
            self._solve()

    def _section(self):
        p = self.store.p
        if self.kind.id() == "lam":
            return section_from_laminate(prj.laminate(p, self.secid.id()))
        _s, sp = prj.sandwich(p, self.secid.id())
        return sandwich_section(sp)

    def solve(self):
        try:
            self.error.show_error(None)
            self._solve()
        except Exception as e:
            self.error.show_error(e)

    def _solve(self):
        edges = [e.id() for e in self.edges]
        msg = validate_edges(edges)
        if msg:
            raise ValueError(msg)
        inp = PlateInput(self.a.get(), self.b.get(), edges, self._section(), self.dmode.id(), max(3, min(int(self.terms.get()), 16)))
        conv = self.conv.isChecked()
        self.vmode.hide(); self.modes.hide(); self.plot2.hide()
        if self.mode.id() == "buck":
            N = [w.get() for w in self.N]
            r = plate_buckling(inp, N, check_convergence=conv)
            self.tiles.set([("Buckling SF (load factor)", r.SF, "", tone_sf(r.SF)), ("Ncr x", r.Ncr[0], "N/mm"), ("Ncr y", r.Ncr[1], "N/mm"),
                            ("Ncr xy", r.Ncr[2], "N/mm"), ("SF bending only", r.SF_bend_only), ("Shear-deformation effect", r.shear_effect_pct, "%"),
                            ("Converged", "—" if r.converged is None else ("yes" if r.converged else "NO"), "", None if r.converged is None else ("ok" if r.converged else "warn"))])
            if not r.buckles:
                self.tiles.set([("Buckling", "no buckling for this load (tension)")])
            self.plot.show_fig(surface_fig(r.mode, "Buckling mode shape"))
        elif self.mode.id() == "defl":
            r = plate_deflection(inp, q=self.q.get(), P=self.P.get(), patch=self.patch.get(), check_convergence=conv)
            self.tiles.set([("Max deflection", r.w_max, "mm"), ("at x, y", f"{r.at[0]:.0f}, {r.at[1]:.0f}", "mm"), ("span / w", r.span_ratio),
                            ("Critical Mx", r.critical["Mx"], "N·mm/mm"), ("Critical My", r.critical["My"], "N·mm/mm"), ("Critical Mxy", r.critical["Mxy"], "N·mm/mm"),
                            ("Large deflection?", "w > h/2 — linear theory unconservative" if r.warn_large else "no", "", "warn" if r.warn_large else "ok"),
                            ("Converged", "—" if r.converged is None else ("yes" if r.converged else "NO"))])
            self.plot.show_fig(surface_fig(r.field, "Deflection w (mm)", "w (mm)"))
            f = r.field
            self.plot2.show_fig(dict(data=[dict(type="contour", x=f.x.tolist(), y=f.y.tolist(), z=np.asarray(f.Mx).tolist(), colorscale="Viridis", name="Mx",
                                                colorbar=dict(title=dict(text="Mx"), thickness=12))],
                                     layout=layout("Bending moment Mx (N·mm/mm)", "x (mm)", "y (mm)", yaxis=dict(scaleanchor="x"))))
            self.plot2.show()
        else:
            N = [w.get() for w in self.N]
            r = plate_vibration(inp, added_mass=self.madd.get(), N=N if any(N) else None, n_modes=6)
            self.vib = r
            self.tiles.set([("f1", r.modes[0]["f"], "Hz"), ("f2", r.modes[1]["f"], "Hz"), ("Areal mass", r.areal_mass, "kg/m²")]
                           + ([("f1 without pre-stress", r.f1_unloaded, "Hz")] if r.f1_unloaded else []))
            self.modes.set_rows([[str(k + 1), fmt(m["f"]), fmt(m["omega"]), fmt(m["period"] * 1000)] for k, m in enumerate(r.modes)],
                                ["Mode", "f (Hz)", "ω (rad/s)", "T (ms)"])
            self.vmode.sync([(str(k), f"Mode {k + 1}: {m['f']:.1f} Hz") for k, m in enumerate(r.modes)], "0")
            self.vmode.show(); self.modes.show()
            self._show_vib()

    def _show_vib(self):
        if getattr(self, "vib", None):
            k = int(self.vmode.id() or 0)
            m = self.vib.modes[k]
            self.plot.show_fig(surface_fig(m["shape"], f"Mode {k + 1} — {m['f']:.1f} Hz"))


class BeamPage(Page, _SectionPicker):
    title = "Beam / column"
    wiki = "15-beam"

    def build(self):
        f = Flow(6)
        self.make_section_inputs(f)
        self.case = f.add("Load case", Combo([(c[0], c[1]) for c in BEAM_CASES], "ss-center"))
        self.bw = f.add("Width b", Num(275), "mm")
        self.L = f.add("Span L", Num(400), "mm")
        self.P = f.add("Total load P", Num(1000), "N")
        self.pad = f.add("Loading pad length", Num(25), "mm")
        self.wide = f.add("Strip stiffness", Combo([("narrow", "Narrow beam (1/d11)"), ("wide", "Wide beam (D11)")], "narrow"))
        self.freq = f.add("Supports (frequency)", Combo([(k, v[0]) for k, v in BEAM_FREQ.items()], "ss"))
        self.K = f.add("Column end conditions", Combo([(k, f"{v[0]} (K = {v[1]})") for k, v in COLUMN_K.items()], "pp"))
        for w in (self.case, self.wide, self.freq, self.K):
            w.picked.connect(lambda _v: self.schedule())
        for w in (self.bw, self.L, self.P, self.pad):
            w.value.connect(lambda _v: self.schedule())
        self.add(card("Beam", f, note("δ = kb·P·L³/D + ks·P·L/S (bending + shear). Sandwich face stress σ = M/(d·t·b), core shear τ = V/(d·b).")))
        self.tiles = Tiles(6)
        self.add(self.tiles)
        self.table = Table()
        self.plot = PlotView(320)
        self.add(hbox(card("Strength checks", self.table), card("Deflection split", self.plot), stretches=[3, 2]))

    def refresh(self):
        self._sync_sec()
        p = self.store.p
        b, L, P, cid = self.bw.get(), self.L.get(), self.P.get(), self.case.id()
        K = COLUMN_K[self.K.id()][1]
        if self.kind.id() == "lam":
            Lm = prj.laminate(p, self.secid.id())
            r = laminate_beam(Lm, b, L, P, cid, self.wide.id() == "wide", self.freq.id(), K)
            self.tiles.set([("Deflection", r["delta"], "mm"), ("EI", r["EI"], "N·mm²"), ("GA", r["GA"], "N"), ("Max moment", r["M"], "N·mm"),
                            ("Bending SF (max stress)", r["SF"], "", tone_sf(r["SF"])), ("Column Pcr", r["Pcr"], "N"), ("f1", r["f1"], "Hz")])
            self.table.set_rows([[f"Ply {x.index + 1} ({x.angle:g}°)", (fmt(x.SF), tone_sf(x.SF)), MODE_LABEL.get(x.mode, x.mode)] for x in r["fpf"].plies],
                                ["Ply", "SF", "Mode"])
            db, ds = r["delta_bend"], r["delta_shear"]
        else:
            s, sp = prj.sandwich(p, self.secid.id())
            r = sandwich_beam(s, sp, b, L, P, cid, self.pad.get())
            col = sandwich_column(r["D"], r["S"], L, K)
            gov = min(r["checks"], key=lambda c: c["SF"])
            self.tiles.set([("Deflection", r["delta"], "mm"), ("Stiffness P/δ", r["stiffness"], "N/mm"), ("Failure load", r["fail_load"], "N"),
                            ("Governing", gov["name"]), ("Lowest SF", gov["SF"], "", tone_sf(gov["SF"])), ("Face σ top", r["sigma_top"], "MPa"),
                            ("Core τ", r["tau_core"], "MPa"), ("Column Pcr (shear-corrected)", col["Pcr"], "N"), ("Areal mass", sp.areal_mass, "kg/m²")])
            self.table.set_rows([[c["name"], fmt(c["capacity"]) + " " + c["unit"], fmt(c["demand"]) + " " + c["unit"], (fmt(c["SF"]), tone_sf(c["SF"])),
                                  fmt(c["SF"] * P)] for c in r["checks"]], ["Check", "Capacity", "Demand", "SF", "Failure load (N)"])
            db, ds = r["delta_bend"], r["delta_shear"]
        self.plot.show_fig(dict(data=[dict(type="bar", x=["bending", "shear"], y=[db, ds], marker=dict(color=[PALETTE[0], PALETTE[1]]))],
                                layout=layout(None, None, "deflection (mm)", legend=False)))


def sandwich_figure(s, p, title=None):
    """3-D cut-away of a sandwich: faces exaggerated ×3 so they are visible; core with its real depth."""
    W, Lx = 120.0, 160.0
    ex = 3.0
    t1, t2, c = p.t1 * ex, p.t2 * ex, p.c
    layers = [("bottom face", 0, t2, PALETTE[0]), ("core", t2, t2 + c, "#c9a14a" if s.core["type"] == "honeycomb" else "#8fb3a3"),
              ("top face", t2 + c, t2 + c + t1, PALETTE[0])]
    data = []
    for name, z0, z1, col in layers:
        xs = [0, Lx, Lx, 0, 0, Lx, Lx, 0]
        ys = [0, 0, W, W, 0, 0, W, W]
        zs = [z0] * 4 + [z1] * 4
        data.append(dict(type="mesh3d", x=xs, y=ys, z=zs, i=[0, 0, 4, 4, 0, 0, 1, 1, 2, 2, 3, 3], j=[1, 2, 5, 6, 1, 5, 2, 6, 3, 7, 0, 4],
                         k=[2, 3, 6, 7, 5, 4, 6, 5, 7, 6, 4, 7], color=col, opacity=0.95 if "face" in name else 0.6, flatshading=True, name=name, hoverinfo="name"))
    if s.core["type"] == "honeycomb":
        cell = float(s.core.get("cell") or 4.8) * 3
        hx, hy, hz = [], [], []
        r = cell / math.sqrt(3)
        for i in range(int(Lx / (1.5 * r)) + 1):
            for j in range(int(W / cell) + 1):
                cx = i * 1.5 * r
                cy = j * cell + (cell / 2 if i % 2 else 0)
                pts = [(cx + r * math.cos(math.radians(60 * k)), cy + r * math.sin(math.radians(60 * k))) for k in range(7)]
                if all(0 <= x <= Lx and 0 <= y <= W for x, y in pts):
                    hx += [x for x, _ in pts] + [None]; hy += [y for _, y in pts] + [None]; hz += [t2 + c + 0.1] * 7 + [None]
        data.append(dict(type="scatter3d", x=hx, y=hy, z=hz, mode="lines", line=dict(color="#7a5d1f", width=2), hoverinfo="skip", showlegend=False))
    lay = layout(title, legend=False, height=360)
    lay["scene"] = scene("ribbon / x", "y", "z (faces ×3)", aspect="data", camera=dict(eye=dict(x=1.4, y=-1.6, z=1.0)))
    lay["margin"] = dict(l=0, r=0, t=0, b=0)
    return dict(data=data, layout=lay)


class SandwichPage(Page):
    title = "Sandwich panels"
    wiki = "17-sandwich-panel"

    def build(self):
        self.list = QListWidget()
        self.list.setMaximumWidth(360)
        self.list.setMinimumHeight(160)
        self.list.currentRowChanged.connect(lambda _i: self._load())
        left = vbox(self.list, Row(button("New", self.new), button("Duplicate", self.dup), button("Delete", self.delete, danger=True)))
        f = Flow(4)
        self.name = QLineEdit()
        self.name.setMinimumWidth(320)
        self.name.editingFinished.connect(self._save)
        f.add("Name", self.name)
        self.top = f.add("Top (outer) face laminate", Combo(width=260))
        self.bot = f.add("Bottom (inner) face laminate", Combo(width=260))
        self.core = f.add("Core", Combo(width=260))
        self.c = f.add("Core thickness c", Num(20), "mm")
        self.ribbon = f.add("Honeycomb ribbon (L) along", Combo([("x", "x (span)"), ("y", "y")], "x"))
        self.Q = f.add("Wrinkling coefficient Q", Num(0.5))
        for w in (self.top, self.bot, self.core, self.ribbon):
            w.picked.connect(lambda _v: self._save())
        for w in (self.c, self.Q):
            w.value.connect(lambda _v: self._save())
        self.add(hbox(card("Sandwich definitions", left), card("Panel", f, note("Face laminates are defined from the outer surface inward, so the "
                                                                               "bottom face is mirrored automatically when the stack is built.")), stretches=[0, 1]))
        self.tiles = Tiles(6)
        self.limits = Table()
        self.view = PlotView(360)
        self.sweep = PlotView(360)
        self.add(card("Properties (per unit width)", self.tiles))
        self.add(hbox(card("Local instabilities", self.limits), card("Section", self.view), stretches=[1, 1]))
        self.add(card("Core-thickness sweep", self.sweep))

    def cur(self):
        i = self.list.currentRow()
        sws = self.store.p["sandwiches"]
        return sws[i] if 0 <= i < len(sws) else (sws[0] if sws else None)

    def _fill(self):
        cur = self.cur()
        self.list.blockSignals(True)
        self.list.clear()
        for s in self.store.p["sandwiches"]:
            self.list.addItem(s["name"])
        sws = self.store.p["sandwiches"]
        self.list.setCurrentRow(sws.index(cur) if cur in sws else 0)
        self.list.blockSignals(False)

    def _load(self):
        s = self.cur()
        if not s:
            return
        self._loading = True
        self.name.setText(s["name"])
        self.top.sync(self.lam_items(), s["top"]); self.bot.sync(self.lam_items(), s["bot"])
        self.core.sync(self.core_items(), s["core"])
        self.c.set(s["c"]); self.ribbon.set(s.get("ribbon", "x")); self.Q.set(s.get("wrinkleQ", 0.5))
        self._loading = False
        self.schedule()

    def _save(self):
        if getattr(self, "_loading", False):
            return
        s = self.cur()
        if not s:
            return
        s.update(name=self.name.text() or s["name"], top=self.top.id(), bot=self.bot.id(), core=self.core.id(), c=self.c.get(),
                 ribbon=self.ribbon.id(), wrinkleQ=self.Q.get())
        if self.list.currentItem():
            self.list.currentItem().setText(s["name"])
        self.store.touch(self)

    def new(self):
        s = dict(id=M.uid("sw"), name="New sandwich", top=self.store.p["laminates"][0]["id"], bot=self.store.p["laminates"][0]["id"],
                 core=self.store.p["cores"][0]["id"], c=20, ribbon="x", wrinkleQ=0.5)
        self.store.p["sandwiches"].append(s)
        self._fill(); self.list.setCurrentRow(len(self.store.p["sandwiches"]) - 1)
        self.store.touch(self)

    def dup(self):
        s = copy.deepcopy(self.cur())
        s["id"], s["name"] = M.uid("sw"), s["name"] + " (copy)"
        self.store.p["sandwiches"].append(s)
        self._fill(); self.list.setCurrentRow(len(self.store.p["sandwiches"]) - 1)
        self.store.touch(self)

    def delete(self):
        p = self.store.p
        s = self.cur()
        used = [z["name"] for z in p["fs"]["zones"] if any(l["sandwich"] == s["id"] for l in z["layups"])]
        mono = p.get("monocoque", {})
        used += [g["name"] for g in mono.get("segments", []) if s["id"] in (g.get("floor"), g.get("side"), g.get("top"))]
        used += [f"test panel {x['name']}" for x in p.get("panels", []) if x.get("sandwich") == s["id"]]
        if used:
            self.error.show_error(f"“{s['name']}” is used by: {', '.join(used)}")
            return
        if len(p["sandwiches"]) > 1:
            p["sandwiches"].remove(s)
            self._fill(); self._load()
            self.store.touch(self)

    def open_arg(self, sw_id):
        ids = [s["id"] for s in self.store.p["sandwiches"]]
        if sw_id in ids:
            self._fill()
            self.list.setCurrentRow(ids.index(sw_id))

    def refresh(self):
        if self.list.count() != len(self.store.p["sandwiches"]):
            self._fill(); self._load()
            return
        if not self.name.text():
            self._load()
            return
        s = self.cur()
        si, sp = prj.sandwich(self.store.p, s["id"])
        self.tiles.set([("Total thickness", sp.h, "mm"), ("Face t top / bottom", f"{sp.t1:.3g} / {sp.t2:.3g}", "mm"), ("d (face centroids)", sp.d, "mm"),
                        ("Dx", sp.Dx, "N·mm"), ("Dy", sp.Dy, "N·mm"), ("Sx = Gxz d²/c", sp.Sx, "N/mm"), ("Sy", sp.Sy, "N/mm"),
                        ("Face Ex top / bottom", f"{sp.E1x:.4g} / {sp.E2x:.4g}", "MPa"), ("Areal mass", sp.areal_mass, "kg/m²"),
                        ("Core shear Fs x / y", f"{sp.FsX:.3g} / {sp.FsY:.3g}", "MPa")])
        rows = []
        for d in ("x", "y"):
            ll = local_limits(si, sp, d)
            rows.append([f"{d}: wrinkling top / bottom", f"{fmt(ll['wrinkling1'])} / {fmt(ll['wrinkling2'])} MPa"])
            if ll["dimpling1"]:
                rows.append([f"{d}: intracell dimpling top / bottom", f"{fmt(ll['dimpling1'])} / {fmt(ll['dimpling2'])} MPa"])
            rows.append([f"{d}: shear crimping", f"{fmt(ll['crimpingN'])} N/mm  ({fmt(ll['crimpingStress'])} MPa face stress)"])
        self.limits.set_rows(rows, ["Mode", "Critical value"])
        self.view.show_fig(sandwich_figure(si, sp))
        cs = np.linspace(max(2, 0.25 * si.c), 3 * si.c, 40)
        Dx, mass, Sx = [], [], []
        for c in cs:
            q = sandwich_props(type(si)(si.top, si.bot, si.core, float(c), si.ribbon, si.wrinkleQ))
            Dx.append(q.Dx); mass.append(q.areal_mass); Sx.append(q.Sx)
        self.sweep.show_fig(dict(data=[dict(type="scatter", x=cs.tolist(), y=Dx, name="Dx (N·mm)"),
                                       dict(type="scatter", x=cs.tolist(), y=mass, name="areal mass (kg/m²)", yaxis="y2")],
                                 layout=layout(None, "core thickness c (mm)", "Dx (N·mm)",
                                               yaxis2=dict(title=dict(text="kg/m²"), overlaying="y", side="right", gridcolor="rgba(0,0,0,0)"),
                                               shapes=[dict(type="line", x0=si.c, x1=si.c, yref="paper", y0=0, y1=1, line=dict(dash="dot", color="#888"))])))


class TubePage(Page):
    title = "Tube / pressure vessel"
    wiki = "20-tube"

    def build(self):
        f = Flow(6)
        self.lam = f.add("Wall laminate", Combo(width=260))
        self.crit = f.add("Criterion", Combo(CRITERIA, "tsaiWu"))
        self.R = f.add("Mean radius R", Num(25), "mm")
        self.len = f.add("Length", Num(600), "mm")
        self.p = f.add("Internal pressure p", Num(0), "MPa")
        self.F = f.add("Axial force F", Num(-2000), "N")
        self.T = f.add("Torque T", Num(150000), "N·mm")
        self.M = f.add("Bending moment M", Num(200000), "N·mm")
        self.dT = f.add("ΔT", Num(0), "K")
        self.closed = QCheckBox("Closed ends (pressure end load)")
        for w in (self.lam, self.crit):
            w.picked.connect(lambda _v: self.schedule())
        for w in (self.R, self.len, self.p, self.F, self.T, self.M, self.dT):
            w.value.connect(lambda _v: self.schedule())
        self.closed.toggled.connect(lambda _v: self.schedule())
        self.add(card("Thin-walled laminated tube (x = tube axis, ply 1 = outer)", f, self.closed,
                      note("Membrane resultants are scanned around the circumference; bending stress peaks at φ = 0° (tension side). "
                           "Buckling: NASA SP-8007 with empirical knock-downs.")))
        self.tiles = Tiles(6)
        self.add(self.tiles)
        self.p3d = PlotView(460)
        self.ppol = PlotView(460)
        self.add(hbox(card("Safety factor on the tube (3D)", self.p3d), card("Safety factor around the circumference", self.ppol), stretches=[1, 1]))

    def refresh(self):
        self.lam.sync(self.lam_items(), self.lam.id() or self.store.p.get("activeLaminate"))
        L = prj.laminate(self.store.p, self.lam.id())
        r = tube_analysis(L, self.R.get(), self.len.get(), self.p.get(), self.F.get(), self.T.get(), self.M.get(), self.dT.get(),
                          self.closed.isChecked(), self.crit.id())
        w, b = r["worst"], r["buckling"]
        self.tiles.set([("Min ply SF", w["SF"], "", tone_sf(w["SF"])), ("at φ", w["phi"], "°"), ("Governing ply", w["ply"] + 1),
                        ("Mode", MODE_LABEL.get(w["mode"], w["mode"])), ("Buckling interaction", b["interaction"], "", "ok" if b["interaction"] < 0.67 else ("warn" if b["interaction"] < 1 else "bad")),
                        ("Axial Pcr", b["PcrAxial"], "N"), ("Bending Mcr", b["McrBend"], "N·mm"), ("Torsion Tcr", b["Tcr"], "N·mm"),
                        ("γ axial", b["gammaA"]), ("Mass", r["mass_per_m"], "kg/m")])
        phi = np.array([s["phi"] for s in r["stations"]] + [360])
        sf = np.array([s["SF"] for s in r["stations"]] + [r["stations"][0]["SF"]])
        sfc = np.minimum(sf, 10)
        th = np.radians(phi)
        x = np.linspace(0, self.len.get(), 2)
        R = self.R.get()
        Y = np.outer(np.ones_like(x), R * np.cos(th))
        Z = np.outer(np.ones_like(x), R * np.sin(th))
        X = np.outer(x, np.ones_like(th))
        S = np.outer(np.ones_like(x), sfc)
        lay = layout(None, legend=False, height=460)
        lay["scene"] = scene("x (mm)", "y", "z", aspect="data")
        lay["margin"] = dict(l=0, r=0, t=10, b=0)
        self.p3d.show_fig(dict(data=[dict(type="surface", x=X.tolist(), y=Y.tolist(), z=Z.tolist(), surfacecolor=S.tolist(), colorscale="RdYlGn",
                                          cmin=0, cmax=3, colorbar=dict(title=dict(text="SF"), thickness=12))], layout=lay))
        self.ppol.show_fig(dict(data=[dict(type="scatterpolar", theta=phi.tolist(), r=sfc.tolist(), mode="lines+markers", name="SF")],
                                layout={**layout(None, legend=False), "polar": dict(bgcolor=C["panel"], radialaxis=dict(gridcolor=C["border"]), angularaxis=dict(gridcolor=C["border"]))}))
