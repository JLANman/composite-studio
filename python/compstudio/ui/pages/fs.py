"""Formula Student: SES zone equivalency, layup optimiser, inserts, rules & assumptions."""
from __future__ import annotations

import copy

from PySide6.QtWidgets import QCheckBox, QPlainTextEdit, QPushButton

from ... import project as prj
from ...core import materials as M
from ...core.fs import RULE_STEEL, RULE_TUBES, evaluate_zone, insert_check, optimise_zone, tube_props
from ..common import (C, PALETTE, Combo, DictTable, Flow, Num, Page, PlotView, Row, Table, Tiles, button, card, exportable, fmt, hbox,
                      layout, note, tone_sf)


def ratio_cell(v):
    if v is None:
        return ("—", "muted")
    return (fmt(v, 3), "ok" if v >= 1 else "bad")


def zone_evals(p):
    """[(zone, layup, evaluation | None, error | None)] for every layup of every zone."""
    out = []
    for z in p["fs"]["zones"]:
        for lay in z["layups"]:
            try:
                s = prj.sandwich_input(p, lay["sandwich"])
                out.append((z, lay, evaluate_zone(z, s, p["fs"]["span"], lay.get("kd"), p["fs"]["perimeterMode"], p["fs"]["punch"],
                                                  area=lay.get("areaM2", 0.0)), None))
            except Exception as e:
                out.append((z, lay, None, str(e)))
    return out


def zone_status(p, ev=None):
    """{zone id: True (all enabled layups pass) | False}."""
    ev = ev if ev is not None else zone_evals(p)
    st = {}
    for z, lay, e, _err in ev:
        if not lay.get("enabled", True):
            continue
        ok = bool(e and e["pass_"])
        st[z["id"]] = ok if z["id"] not in st else (st[z["id"]] and ok)
    return st


RESULT_HEAD = ["Zone", "Layup", "Area m²", "Result", "EI ratio", "Strength ratio", "Energy ratio", "Perimeter ratio",
               "Energy J", "EI panel N·m²", "EI tubes N·m²", "P fail panel N", "P UTS tubes N", "Governing panel failure", "kg/m²", "Mass kg"]


class ZonesPage(Page):
    title = "SES zones & structural equivalency"
    wiki = "30-fs-overview"

    def build(self):
        f = Flow(6)
        fs = self.store.p["fs"]
        self.span = f.add("Test / SES span", Num(fs["span"]), "mm")
        self.punch = f.add("Perimeter punch Ø", Num(fs["punch"]), "mm")
        self.pmode = f.add("Perimeter shear compared as", Combo([("minSkin", "Weakest single skin (conservative)"), ("combined", "Both skins combined")], fs["perimeterMode"]))
        self.span.value.connect(lambda v: self._set("span", v))
        self.punch.value.connect(lambda v: self._set("punch", v))
        self.pmode.picked.connect(lambda v: self._set("perimeterMode", v))
        self.tiles = Tiles(4)
        self.add(card("Settings", f, Row(button("+ Zone", self.add_zone), button("Delete selected zone", self.del_zone, danger=True),
                                         button("Use areas from the simplified monocoque", self.use_mono_areas),
                                         button("Export SES summary CSV", self.export)), self.tiles,
                      note(f"Every layup used in a zone is compared on its own with N baseline steel tubes, both in 3-point bending over the span "
                           f"(zone panel height = beam width): flexural rigidity EI, failure load (tube UTS) and energy to failure. A zone passes only if "
                           f"<b>all</b> its enabled layups pass. Steel: E = {RULE_STEEL['E'] / 1000:g} GPa, UTS {RULE_STEEL['utsNonWelded']} MPa non-welded. "
                           "The baseline tubes and the panel are taken only from your inputs: tube OD × wall and count, and the panel height "
                           "(beam width) of each zone. No rule values are added. Knock-downs kd (per layup) come from your test correlation.")))
        self.zt = DictTable([("enabled", "On", "check"), ("name", "Zone", "text"), ("tubeCount", "Tubes", "num"), ("od", "Tube OD\n[mm]", "num"), ("wall", "Wall\n[mm]", "num"),
                             ("heightMm", "Panel height\n[mm]", "num"), ("perimeterShearReq", "Perimeter\nreq. [N]", "num")], readonly_key="__none__")
        self.zt.edited.connect(lambda _d, _k: self.store.touch(self))
        self.zt.itemSelectionChanged.connect(self._sel_zone)
        self.lt = DictTable([("enabled", "On", "check"), ("sandwich", "Layup (sandwich panel)", "combo", self.sw_items), ("areaM2", "Area\n[m²]", "num"),
                             ("kd.stiffness", "kd\nstiffness", "num"), ("kd.strength", "kd\nstrength", "num"), ("kd.perimeter", "kd\nperimeter", "num"),
                            ("source", "Area from", "ro")],
                            readonly_key="__none__")
        self.lt.edited.connect(lambda _d, _k: self.store.touch(self))
        self.lt_title = note("")
        self.add(hbox(card("Zones (select a row to edit its layups)", self.zt),
                      card("Layups in the selected zone", self.lt_title, Row(button("+ Layup", self.add_layup), button("Delete layup", self.del_layup, danger=True)),
                           self.lt, note("A zone can use several layups (e.g. a thicker SIS panel low down, a lighter one above). Areas set the mass; "
                                         "the simplified monocoque can fill them per zone and layup.")), stretches=[3, 2]))
        self.res = Table()
        self.plot = PlotView(380)
        self.add(card("Equivalency results (one row per layup)", self.res, self.plot))
        self._zi = 0

    def _set(self, k, v):
        self.store.p["fs"][k] = v
        self.store.touch(self)

    def _zone(self):
        zs = self.store.p["fs"]["zones"]
        return zs[min(self._zi, len(zs) - 1)] if zs else None

    def _sel_zone(self):
        i = self.zt.selected_index()
        if i is not None and i != self._zi:
            self._zi = i
            self._fill_layups()

    def _fill_layups(self):
        z = self._zone()
        if z is None:
            return
        self.lt_title.setText(f"<b>{z['name']}</b> — {len(z['layups'])} layup(s)")
        self.lt.set_rows(z["layups"])

    def add_zone(self):
        z = copy.deepcopy(self.store.p["fs"]["zones"][0])
        z.update(id=M.uid("zone"), name="New zone")
        z["layups"] = [prj.new_layup(z["layups"][0]["sandwich"] if z["layups"] else self.store.p["sandwiches"][0]["id"], 0.1)]
        self.store.p["fs"]["zones"].append(z)
        self.zt.set_rows(self.store.p["fs"]["zones"])
        self.store.touch(self)

    def del_zone(self):
        i = self.zt.selected_index()
        zs = self.store.p["fs"]["zones"]
        if i is not None and len(zs) > 1:
            del zs[i]
            self._zi = 0
            self.zt.set_rows(zs)
            self._fill_layups()
            self.store.touch(self)

    def add_layup(self):
        z = self._zone()
        if z is not None:
            z["layups"].append(prj.new_layup(self.store.p["sandwiches"][0]["id"], 0.0))
            self._fill_layups()
            self.store.touch(self)

    def del_layup(self):
        z = self._zone()
        i = self.lt.selected_index()
        if z is not None and i is not None and len(z["layups"]) > 1:
            del z["layups"][i]
            self._fill_layups()
            self.store.touch(self)

    def use_mono_areas(self):
        from ...core.monocoque import analyse, wall_from_props
        p = self.store.p
        walls = {s["id"]: wall_from_props(s["id"], prj.sandwich(p, s["id"])[1]) for s in p["sandwiches"]}
        r = analyse(p["monocoque"], walls)
        n = prj.apply_zone_areas(p, r.by_zone_sw, "simplified monocoque")
        self._fill_layups()
        self.store.touch(self)
        self.error.show_error(None if n else "No monocoque panels are tagged with these zone ids.")

    def refresh(self):
        p = self.store.p
        if self.zt.rows is not p["fs"]["zones"] or self.zt.rowCount() != len(p["fs"]["zones"]):
            self.zt.set_rows(p["fs"]["zones"])
        z = self._zone()
        if z is not None and (self.lt.rows is not z["layups"] or self.lt.rowCount() != len(z["layups"])):
            self._fill_layups()
        elif z is not None:
            self.lt_title.setText(f"<b>{z['name']}</b> — {len(z['layups'])} layup(s)")
        ev = zone_evals(p)
        self.ev = ev
        st = zone_status(p, ev)
        on = [(z, l, e) for z, l, e, _ in ev if z.get("enabled") and l.get("enabled", True) and e]
        mass = sum(e["mass"] for _z, _l, e in on)
        enabled = [z for z in p["fs"]["zones"] if z.get("enabled")]
        n_ok = sum(1 for z in enabled if st.get(z["id"]))
        ok = n_ok == len(enabled)
        self.tiles.set([("Panel mass (enabled zones)", mass, "kg"), ("Zones passing", f"{n_ok} / {len(enabled)}", "", "ok" if ok else "bad"),
                        ("Layups checked", len(on)), ("Span · punch Ø", f"{p['fs']['span']:g} · {p['fs']['punch']:g}", "mm")])
        names = {s["id"]: s["name"] for s in p["sandwiches"]}
        rows = []
        for z, lay, e, err in ev:
            off = "" if (z.get("enabled") and lay.get("enabled", True)) else " (off)"
            lname = names.get(lay["sandwich"], lay["sandwich"]) + off
            if not e:
                rows.append([z["name"], lname, fmt(lay.get("areaM2")), (err, "bad")] + [""] * 12)
                continue
            r = e["ratios"]
            rows.append([z["name"], lname, fmt(lay.get("areaM2")), ("PASS", "ok") if e["pass_"] else ("FAIL", "bad"),
                         ratio_cell(r["EI"]), ratio_cell(r["strength"]), ratio_cell(r["energy"]), ratio_cell(r["perimeter"]),
                         fmt(e["panel"]["energy"] / 1000), fmt(e["panel"]["EI"] / 1e6), fmt(e["base"]["EI"] / 1e6), fmt(e["panel"]["Pfail"]), fmt(e["base"]["Pu"]),
                         e["panel"]["governing"], fmt(e["areal_mass"]), fmt(e["mass"])])
        self.rows = rows
        self.res.set_rows(rows, RESULT_HEAD)
        labels = [f"{z['name']}<br>{names.get(l['sandwich'], l['sandwich'])[:28]}" for z, l, e in on]
        data = [dict(type="bar", name=n, x=labels, y=[e["ratios"][k] if e["ratios"][k] is not None else 0 for _z, _l, e in on], marker=dict(color=PALETTE[i]))
                for i, (k, n) in enumerate((("EI", "EI"), ("strength", "Strength"), ("energy", "Energy"), ("perimeter", "Perimeter shear")))]
        self.plot.show_fig(dict(data=data, layout=layout(None, None, "panel / baseline", barmode="group",
                                                         shapes=[dict(type="line", xref="paper", x0=0, x1=1, y0=1, y1=1, line=dict(color=C["bad"], dash="dash"))])))

    def export(self):
        if hasattr(self, "rows"):
            exportable(self, "fs-ses-summary.csv", RESULT_HEAD, self.rows)


class OptimiserPage(Page):
    title = "Minimum-mass panel optimiser"
    wiki = "34-fs-optimiser"

    def build(self):
        f = Flow(6)
        self.zone = f.add("Zone · layup to replace", Combo(width=320))
        self.block = f.add("Face ply block (repeated n times)", Combo(width=280))
        self.maxb = f.add("Max repeats", Num(4, 60))
        self.cmin = f.add("Core t min", Num(10), "mm")
        self.cmax = f.add("Core t max", Num(35), "mm")
        self.cstep = f.add("Core t step", Num(2.5), "mm")
        self.cores = {}
        self.coreRow = Row()
        self.add(card("Search", f, self.coreRow, Row(button("Search", self.run, primary=True)),
                      note("Both faces use the same block count. A candidate passes when EI, strength and energy ratios are ≥ 1 and perimeter shear meets the "
                           "requirement, using the zone's knock-downs. Ranked by areal mass.")))
        self.tiles = Tiles(4)
        self.add(self.tiles)
        self.table = Table()
        self.plot = PlotView(420)
        self.add(hbox(card("Lightest passing candidates", self.table), card("Design space", self.plot), stretches=[1, 1]))

    def refresh(self):
        p = self.store.p
        names = {s["id"]: s["name"] for s in p["sandwiches"]}
        self.zone.sync([(f'{z["id"]}|{l["id"]}', f'{z["name"]} · {names.get(l["sandwich"], l["sandwich"])[:30]}') for z in p["fs"]["zones"] for l in z["layups"]],
                       self.zone.id())
        self.block.sync(self.lam_items(), self.block.id() or "lam-skin-i")
        for c in p["cores"]:
            if c["id"] not in self.cores:
                cb = QCheckBox(c["name"].split(" (")[0][:34])
                cb.setChecked(True)
                self.cores[c["id"]] = cb
                self.coreRow.add(cb)

    def run(self):
        try:
            self.error.show_error(None)
            p = self.store.p
            z, lay = self._target()
            block = prj.laminate_layers(p, self.block.id())
            cores = [c for c in p["cores"] if self.cores.get(c["id"]) and self.cores[c["id"]].isChecked()]
            passing, allc = optimise_zone(z, block, cores, p["fs"]["span"], int(self.maxb.get()), self.cmin.get(), self.cmax.get(), self.cstep.get(),
                                          kd=lay.get("kd"), perimeter_mode=p["fs"]["perimeterMode"], d_punch=p["fs"]["punch"])
            self.passing = passing
            self.tiles.set([("Evaluated", len(allc)), ("Passing", len(passing), "", "ok" if passing else "bad"),
                            ("Lightest", passing[0]["eval"]["areal_mass"] if passing else None, "kg/m²")])
            self.table.set_rows([[str(i + 1), str(c["plies"]), c["core"]["name"], fmt(c["c"]), fmt(c["eval"]["areal_mass"]), ratio_cell(c["eval"]["ratios"]["EI"]),
                                  ratio_cell(c["eval"]["ratios"]["strength"]), ratio_cell(c["eval"]["ratios"]["energy"]), ratio_cell(c["eval"]["ratios"]["perimeter"]),
                                  c["eval"]["panel"]["governing"]] for i, c in enumerate(passing[:15])],
                                ["#", "Plies/face", "Core", "c mm", "kg/m²", "EI", "Strength", "Energy", "Perim.", "Governs"])
            for i in range(min(15, len(passing))):
                b = QPushButton("Use")
                b.clicked.connect(lambda _=False, k=i: self.adopt(k))
                self.table.setCellWidget(i, 0, b)
            mins = [min(v for v in c["eval"]["ratios"].values() if v is not None) for c in allc]
            self.plot.show_fig(dict(data=[dict(type="scatter", mode="markers", x=[c["eval"]["areal_mass"] for c in allc], y=mins,
                                               text=[f"{c['plies']} plies · {c['core']['name']} · {c['c']} mm" for c in allc],
                                               marker=dict(size=7, color=[C["ok"] if c["eval"]["pass_"] else C["bad"] for c in allc]))],
                                    layout=layout(None, "areal mass (kg/m²)", "min equivalency ratio", legend=False, yaxis=dict(type="log"),
                                                  shapes=[dict(type="line", xref="paper", x0=0, x1=1, y0=1, y1=1, line=dict(dash="dot", color="#aaa"))])))
        except Exception as e:
            self.error.show_error(e)

    def _target(self):
        zid, lid = (self.zone.id() or "|").split("|")
        z = prj.find(self.store.p["fs"]["zones"], zid)
        if z is None:
            raise ValueError("Pick a zone")
        return z, prj.find(z["layups"], lid) or z["layups"][0]

    def adopt(self, k):
        p = self.store.p
        c = self.passing[k]
        bdef = prj.find(p["laminates"], self.block.id())
        lam = dict(id=M.uid("lam"), name=f"{bdef['name']} ×{c['n']}", layers=[dict(x) for x in bdef["layers"]] * c["n"])
        z, lay = self._target()
        sw = dict(id=M.uid("sw"), name=f"{z['name']} — {lam['name']} / {c['core']['name']} / {c['c']:g} mm", top=lam["id"], bot=lam["id"],
                  core=c["core"]["id"], c=c["c"], ribbon="x", wrinkleQ=0.5)
        p["laminates"].append(lam)
        p["sandwiches"].append(sw)
        lay["sandwich"] = sw["id"]
        self.store.touch(self)
        self.tiles.set([("Applied", sw["name"], "", "ok")])


class InsertsPage(Page):
    title = "Inserts & hard-points (early sizing)"
    wiki = "32-fs-perimeter-inserts"

    def build(self):
        f = Flow(4)
        self.sw = f.add("Sandwich", Combo(width=300))
        self.v = {k: f.add(l, Num(v), u) for k, l, v, u in [("dPot", "Potting / insert flange Ø", 20, "mm"), ("dBolt", "Bolt Ø", 8, "mm"),
                                                              ("bearing", "Face bearing allowable", 600, "MPa"), ("punch", "Face punch shear τ", 110, "MPa"),
                                                              ("eta", "Core shear efficiency η", 0.5, ""), ("pull", "Design pull-out load", 15000, "N"),
                                                              ("shear", "Design in-plane load", 15000, "N")]}
        self.sw.picked.connect(lambda _v: self.schedule())
        for w in self.v.values():
            w.value.connect(lambda _v: self.schedule())
        self.add(card("Potted insert", f, note("Pull-out ≈ π·D·(t_face·τ_punch + c·Fs_core·η); in-plane ≈ F_br·d·(t1 + t2). A hand-calc screen only — "
                                               "the rules require attachment / hard-point tests for monocoques. Calibrate η and τ from your own pull-out tests. Default loads: 15 kN "
                                               "pull-out and radial per bolt/insert (FS Rules 2027 T 3.16.6). Other cases: 30 kN per bolted attachment "
                                               "point (T 3.16.1), harness 13 kN / anti-submarine 6.5 kN (T 4.5). Core crushing under critical "
                                               "fasteners is not allowed (T 3.5.5).")))
        self.tiles = Tiles(4)
        self.add(self.tiles)
        self.add(note(""), 1)

    def refresh(self):
        self.sw.sync(self.sw_items())
        s, sp = prj.sandwich(self.store.p, self.sw.id())
        v = {k: w.get() for k, w in self.v.items()}
        r = insert_check(sp, s.core, v["punch"], v["dPot"], v["dBolt"], v["bearing"], v["pull"], v["shear"], v["eta"])
        self.tiles.set([("Pull-out capacity", r["pull"], "N"), ("SF pull-out", r["SFpull"], "", tone_sf(r["SFpull"])),
                        ("In-plane bearing capacity", r["shear"], "N"), ("SF in-plane", r["SFshear"], "", tone_sf(r["SFshear"]))])


class RulesPage(Page):
    title = "Assumptions & rules"
    wiki = "33-fs-design-guide"

    def build(self):
        self.add(card("How to use the Formula Student suite", note(
            "<ol><li><b>Materials</b>: enter plies and cores from supplier / coupon data (ply calculator and micromechanics help).</li>"
            "<li><b>Laminates and sandwich panels</b>: build the face laminates (outer → inner) and the panels.</li>"
            "<li><b>SES zones</b>: assign one or more layups to each zone and set the baseline tube size/count, the panel height that replaces the tubes and the "
            "perimeter-shear requirement from the rulebook.</li>"
            "<li><b>Simplified monocoque</b>: lay out the tub stations, assign panels per wall and zone, check mass, torsional and bending stiffness, "
            "and push the zone areas to the SES table.</li>"
            "<li><b>Test data &amp; correlation</b>: import your 3-point bend and perimeter-shear curves, compare them with theory and apply the knock-downs, so the "
            "SES numbers are test-backed.</li><li><b>Optimiser</b>: search for lighter layups; check floor and side panels with the Plate tool.</li></ol>")))
        self.table = Table()
        self.add(card("Baseline values per zone (edit on the SES zones page)", self.table))
        self.rt = Table()
        self.add(card("FS Rules 2027 — reference values (not applied automatically; enter the tube geometry and panel heights on the SES zones page)", self.rt, note(
            "<ul><li>Steel for the SES (T 3.2.4): E 200 GPa; non-welded Sy 305 / Su 365 MPa; welded Sy 180 / Su 300 MPa.</li>"
            "<li>3-point bend test (T 3.6.1, T 3.6.3, T 3.6.7–T 3.6.10): panel exactly 275 × 500 mm, core visible at the sides, span ≥ 400 mm, metallic load applicator with "
            "50 mm radius overhanging the panel, nothing between applicator and panel; baseline steel-tube test shows ≥ 85 % rig compliance.</li>"
            "<li>Test results of one panel may be used for a thinner core down to 66 % of the tested core, but not for the front bulkhead or the "
            "side impact structure (T 3.6.4). Non-quasi-isotropic laminates: test results belong to the 0° direction (T 3.6.5).</li>"
            "<li>Perimeter shear (T 3.6.11): 25 mm flat punch, sample ≥ 100 × 100 mm on a support with a 32 mm hole, not clamped; the thinner skin "
            "faces the punch. Requirements: front bulkhead = 1.5 mm steel plate (T 3.13.1), front bulkhead support ≥ 4 kN (T 3.14.4), side impact "
            "structure ≥ 7.5 kN (T 3.15.4).</li>"
            "<li>Side impact structure (T 3.15.4): up to 320 mm = EI of three tubes; vertical side = EI and energy of two tubes, energy > 65 J; "
            "half the floor = EI of one tube.</li>"
            "<li>Front bulkhead support (T 3.14.2/3): EI of the six tubes it replaces; the vertical side alone ≥ one tube.</li>"
            "<li>Flat-panel EI only; actual geometry only if the flat panel reaches 60 % and never for the SIS, front bulkhead or TSAC (T 3.5.1).</li>"
            "<li>Bonded joints: 50 % reduction on all adhesive values (T 3.2.8).</li>"
            "<li>Bolted primary structure (T 3.16): 30 kN per attachment point, at least two M8 8.8 with 2 mm steel backing plates; panel joints and "
            "AIP: one M8 per 200 mm perimeter; each bolt/insert with blind inserts or other backing plates tested to 15 kN pull-out and radial. "
            "Front hoop: six attachment points, 180 kN in total (T 3.10.5).</li>"
            "<li>Harness to monocoque (T 4.5.1–T 4.5.4; T 4.5.5 requires physical tests for laminated mounts): shoulder and lap belt attachments 13 kN, anti-submarine 6.5 kN, lap + anti-sub within 100 mm 19.5 kN.</li>"
            "<li>Monocoque teams must also submit a SESA (A 5.7).</li></ul>")))
        self.text = QPlainTextEdit(self.store.p["fs"]["rulesNote"])
        self.text.setMinimumHeight(90)
        self.text.textChanged.connect(self._note)
        self.add(card("Project rules note", self.text, note(
            "This tool helps you design and pre-check an SES; it is not the official SES template. Competitions (FSAE, FS Germany / FS Rules, FS UK, "
            "FSAE Australasia …) publish their own SES spreadsheets, test requirements and steel properties each season. "
            "Always submit through the official template and keep your test reports.")))
        self.add(note(""), 1)

    def _note(self):
        self.store.p["fs"]["rulesNote"] = self.text.toPlainText()
        self.store.touch(self)

    def refresh(self):
        self.table.set_rows([[z["name"], f"{z['od']:g} × {z['wall']:g}", fmt(tube_props(z["od"], z["wall"])["I"]), fmt(z["tubeCount"]),
                              fmt(z["heightMm"]), f"{z['perimeterShearReq']:g} N" if z["perimeterShearReq"] else "—",
                              fmt(tube_props(z["od"], z["wall"])["EI"] / 1e6)] for z in self.store.p["fs"]["zones"]],
                            ["Zone", "Tube OD × wall (mm)", "I per tube (mm⁴)", "Count", "Panel height (mm)", "Perimeter shear", "EI per tube (N·m²)"])
        self.rt.set_rows([[v["label"], f"{v['wall']:g}", f"{v['A']:g}", f"{v['I']:g}"] for v in RULE_TUBES.values()],
                         ["Application (T 3.2.1 Table 2)", "Min. wall (mm)", "Min. area (mm²)", "Min. I (mm⁴)"])
