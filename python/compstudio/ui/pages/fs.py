"""Formula Student: SES zone equivalency, layup optimiser, inserts, rules & assumptions."""
from __future__ import annotations

import copy

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QApplication, QCheckBox, QLabel, QLineEdit, QPlainTextEdit, QProgressDialog,
                               QPushButton)

from ... import project as prj
from ... import testpanels as tp
from ...core import materials as M
from ...core.clt import resolve_layers
from ...core.fs import RULE_STEEL, RULE_TUBES, evaluate_zone, insert_check, layup_search_size, optimise_layup, tested_zone, tube_props
from ..common import (C, PALETTE, scene, CheckList, parse_nums, Combo, DictTable, Flow, Num, Page, PlotView, Row, Table, Tiles, button, card, exportable, fmt, hbox,
                      layout, note, tone_sf)


def ratio_cell(v):
    if v is None:
        return ("—", "muted")
    return (fmt(v, 3), "ok" if v >= 1 else "bad")


def get_sw(p):
    return lambda sid: prj.sandwich(p, sid)


def tested_candidates(p, lay):
    """[(panel, ticked)] — the test panels of the layup's sandwich that have a 3PB or PS curve. With testPanels None
    (automatic) every panel is ticked whose tests are not all excluded from the correlation."""
    out = []
    sel = lay.get("testPanels")
    for pn in p.get("panels", []):
        typs = [t for t in tp.PANEL_TESTS if tp.has_curve(pn, t)]
        if pn.get("sandwich") != lay["sandwich"] or not typs:
            continue
        on = not all(tp.is_excluded(p, pn, t) for t in typs) if sel is None else pn["id"] in sel
        out.append((pn, on))
    return out


def _measured(p, pn, typ):
    if not tp.has_curve(pn, typ):
        return None, None
    try:
        return tp.panel_test_result(p, pn, typ, get_sw(p)), None
    except Exception as e:
        return None, f"{tp.PANEL_TESTS[typ]}: {e}"


def ses_rows(p):
    """One entry per zone × layup × panel height: the theory result (with the layup's kd) and one result per ticked
    tested panel (measured values scaled to the height, no kd, compared with the tubes at the panel's own test span).
    Entries: dict(zone, layup, height, basis, panel, ev, err)."""
    fs_ = p["fs"]
    out = []
    for z in fs_["zones"]:
        for lay in z["layups"]:
            heights = lay.get("heights") or []
            if not heights:
                out.append(dict(zone=z, layup=lay, height=None, basis="theory", panel=None, ev=None, err="Enter at least one panel height"))
            tested = [pn for pn, on in tested_candidates(p, lay) if on]
            meas = {pn["id"]: {t: _measured(p, pn, t) for t in tp.PANEL_TESTS} for pn in tested}
            for h in heights:
                try:
                    s = prj.sandwich_input(p, lay["sandwich"])
                    ev = evaluate_zone(z, s, fs_["span"], lay.get("kd"), fs_["perimeterMode"], fs_["punch"], area=lay.get("areaM2", 0.0), height=h)
                    out.append(dict(zone=z, layup=lay, height=h, basis="theory", panel=None, ev=ev, err=None))
                except Exception as e:
                    out.append(dict(zone=z, layup=lay, height=h, basis="theory", panel=None, ev=None, err=str(e)))
                for pn in tested:
                    (r3, e3), (rps, eps) = meas[pn["id"]]["3pb"], meas[pn["id"]]["ps"]
                    try:
                        b3 = tp.panel_fixture(p, pn, "3pb")
                        ev = tested_zone(z, h, r3, float(b3.get("b", 275)), float(b3.get("L", 400)), rps["P"] if rps else None)
                        out.append(dict(zone=z, layup=lay, height=h, basis="test", panel=pn, ev=ev, err="; ".join(x for x in (e3, eps) if x) or None))
                    except Exception as e:
                        out.append(dict(zone=z, layup=lay, height=h, basis="test", panel=pn, ev=None, err=str(e)))
    return out


def zone_status(p, rows=None):
    """{zone id: dict(theory=True|False, test=True|False|None)} over the enabled layups (test None: no tested panel or
    not every required quantity tested)."""
    rows = rows if rows is not None else ses_rows(p)
    st = {}
    for r in rows:
        if not r["layup"].get("enabled", True):
            continue
        s = st.setdefault(r["zone"]["id"], dict(theory=True, test=None, _tests=[]))
        ok = r["ev"]["pass_"] if r["ev"] else False
        if r["basis"] == "theory":
            s["theory"] = s["theory"] and bool(ok)
        else:
            s["_tests"].append(ok)
    for s in st.values():
        t = s.pop("_tests")
        s["test"] = False if any(x is False for x in t) else (None if not t or any(x is None for x in t) else True)
    return st


def verdict(ok):
    return ("PASS", "ok") if ok is True else (("FAIL", "bad") if ok is False else ("not decided", "muted"))


RESULT_HEAD = ["Zone", "Sandwich panel", "Height mm", "Span mm", "Basis", "Result", "EI ratio", "Strength ratio", "Energy ratio", "Perimeter ratio",
               "EI panel N·m²", "EI tubes N·m²", "P fail panel N", "P UTS tubes N", "Energy panel J", "Energy req. J", "Perimeter panel N",
               "Note", "kg/m²", "Mass kg"]


class ZonesPage(Page):
    title = "SES zones & structural equivalency"
    wiki = "8-01-fs-overview"

    def build(self):
        f = Flow(6)
        fs = self.store.p["fs"]
        self.span = f.add("SES span", Num(fs["span"]), "mm")
        self.punch = f.add("Perimeter punch Ø", Num(fs["punch"]), "mm")
        self.pmode = f.add("Perimeter shear compared as", Combo([("minSkin", "Weakest single skin (conservative)"), ("combined", "Both skins combined")], fs["perimeterMode"]))
        self.span.value.connect(lambda v: self._set("span", v))
        self.punch.value.connect(lambda v: self._set("punch", v))
        self.pmode.picked.connect(lambda v: self._set("perimeterMode", v))
        self.tiles = Tiles(4)
        self.setup_note = note("")
        self.add(card("Settings", f, Row(button("+ Zone", self.add_zone), button("Delete selected zone", self.del_zone, danger=True),
                                         button("Export SES summary CSV", self.export)), self.tiles,
                      note(f"Each sandwich panel of a zone is compared with the zone's N baseline steel tubes in 3-point bending over the SES span "
                           f"(panel height = beam width): flexural rigidity EI and failure load (tube UTS), plus perimeter shear and, where the zone checks it, the "
                           f"energy absorbed up to failure (against the tubes' ½·Pu²/k, or a fixed value such as 65 J for the side impact structure). "
                           f"Steel: E = {RULE_STEEL['E'] / 1000:g} GPa, UTS {RULE_STEEL['utsNonWelded']} MPa non-welded. "
                           "<b>Theory</b> uses the laminate / core data with the layup's knock-downs kd. <b>Test</b> uses the measured curves of each "
                           "ticked test panel without kd."), self.setup_note))
        self.zt = DictTable([("enabled", "On", "check"), ("name", "Zone", "text"), ("tubeCount", "Tubes", "num"), ("od", "Tube OD\n[mm]", "num"),
                             ("wall", "Wall\n[mm]", "num"), ("perimeterShearReq", "Perimeter\nreq. [N]", "num"),
                             ("energyCheck", "Energy\ncheck", "check"), ("energyReq", "Energy req. [J]\n(0 = tubes)", "num")], readonly_key="__none__")
        self.zt.edited.connect(lambda _d, _k: self.store.touch(self))
        self.zt.itemSelectionChanged.connect(self._sel_zone)
        self.lt = DictTable([("enabled", "On", "check"), ("sandwich", "1 · Sandwich panel", "combo", self.panel_items),
                             ("heights", "2 · Panel heights [mm]\n(e.g. 275; 320)", "nums"), ("areaM2", "Area\n[m²]", "num"),
                             ("kd.stiffness", "kd\nstiffness", "num"), ("kd.strength", "kd\nstrength", "num"), ("kd.perimeter", "kd\nperimeter", "num"),
                             ("__tests", "Tested panels", "ro")], readonly_key="__none__")
        self.lt.edited.connect(self._layup_edited)
        self.lt.itemSelectionChanged.connect(self._fill_tests)
        self.lt_title = note("")
        self.tests_title = note("")
        self.tests_box = CheckList(150)
        self.tests_box.changed.connect(self._test_ticked)
        self.add(hbox(card("Zones (select a row to edit its panels)", self.zt),
                      card("Sandwich panels in the selected zone", self.lt_title,
                           Row(button("+ Panel", self.add_layup), button("Delete panel", self.del_layup, danger=True)), self.lt,
                           note("1. Pick a sandwich panel (the number of tested panels is shown next to its name). 2. Enter one or more panel "
                                "heights; every height gets its own result rows. 3. Tick the tested panels to check below (all panels of that "
                                "sandwich by default, except those excluded from the correlation). Areas only set the mass."),
                           self.tests_title, self.tests_box,
                           Row(button("Use all (automatic)", lambda: self._set_tests(None)), button("Theory only", lambda: self._set_tests([])))),
                      stretches=[2, 3]))
        self.res = Table()
        self.plot = PlotView(380)
        self.add(card("Pass / fail per zone, panel and height (theory and every tested panel)", self.res, self.plot))
        f2 = Flow(4)
        self.chart_zone = f2.add("Zone", Combo(width=280))
        self.chart_zone.picked.connect(lambda _v: self._zone_chart())
        self.zplot = PlotView(900)
        self.add(card("Panels by zone", f2, self.zplot, note(
            "All panels of one zone at every height, one plot per failure criterion: theory (solid, with kd) and each ticked tested panel "
            "(hatched, measured, scaled to the height). The dashed line in each plot is the requirement (baseline tubes, the zone's "
            "energy value or perimeter-shear requirement); green bars meet it, red bars do not, grey bars are not checked or not tested. "
            "Selecting a zone in the table above also selects it here.")))
        self._zi = 0
        self._filling = False

    def panel_items(self):
        p = self.store.p
        n = {}
        for pn in p.get("panels", []):
            if any(tp.has_curve(pn, t) for t in tp.PANEL_TESTS):
                n[pn.get("sandwich")] = n.get(pn.get("sandwich"), 0) + 1
        return [(s["id"], s["name"] + (f"  · {n[s['id']]} tested" if n.get(s["id"]) else "  · no test data")) for s in p["sandwiches"]]

    def _set(self, k, v):
        self.store.p["fs"][k] = v
        self.store.touch(self)

    def _zone(self):
        zs = self.store.p["fs"]["zones"]
        return zs[min(self._zi, len(zs) - 1)] if zs else None

    def _layup(self):
        z = self._zone()
        i = self.lt.selected_index()
        return z["layups"][i] if z is not None and i is not None and i < len(z["layups"]) else None

    def _sel_zone(self):
        i = self.zt.selected_index()
        if i is not None and i != self._zi:
            self._zi = i
            self._fill_layups()
            zs = self.store.p["fs"]["zones"]
            if i < len(zs) and self.chart_zone.id() != zs[i]["id"]:
                self.chart_zone.set(zs[i]["id"])
                self._zone_chart()

    def _tests_label(self, lay):
        c = tested_candidates(self.store.p, lay)
        if not c:
            return "no test data"
        n = sum(on for _pn, on in c)
        return ("theory only" if n == 0 else f"{n} / {len(c)}") + (" (auto)" if lay.get("testPanels") is None and n else "")

    def _fill_layups(self):
        z = self._zone()
        if z is None:
            return
        self.lt_title.setText(f"<b>{z['name']}</b> — {len(z['layups'])} panel(s)")
        for lay in z["layups"]:
            lay["__tests"] = self._tests_label(lay)
        try:
            self.lt.set_rows(z["layups"])
        finally:
            for lay in z["layups"]:
                lay.pop("__tests", None)
        self._fill_tests()

    def _fill_tests(self):
        lay = self._layup()
        self._filling = True
        items = []
        if lay is None:
            self.tests_title.setText("<b>Tested panels</b> — select a panel row above")
        else:
            c = tested_candidates(self.store.p, lay)
            name = prj.find(self.store.p["sandwiches"], lay["sandwich"])
            self.tests_title.setText(f"<b>Tested panels of {name['name'] if name else lay['sandwich']}</b>" +
                                     ("" if c else " — none with a 3PB or PS curve yet; only the theory is checked"))
            for pn, on in c:
                typs = [tp.PANEL_TESTS[t] for t in tp.PANEL_TESTS if tp.has_curve(pn, t)]
                ex = [tp.PANEL_TESTS[t] for t in tp.PANEL_TESTS if tp.has_curve(pn, t) and tp.is_excluded(self.store.p, pn, t)]
                items.append((pn["id"], f"{pn['name']}  ({', '.join(typs)}" + (f"; excluded from correlation: {', '.join(ex)}" if ex else "") + ")", on))
        self.tests_box.set_items(items)
        self._filling = False

    def _test_ticked(self, ids):
        lay = self._layup()
        if self._filling or lay is None:
            return
        lay["testPanels"] = list(ids)
        self.store.touch(self)

    def _set_tests(self, v):
        lay = self._layup()
        if lay is None:
            self.error.show_error("Select a panel row first.")
            return
        self.error.show_error(None)
        lay["testPanels"] = v
        self._fill_tests()
        self.store.touch(self)

    def _layup_edited(self, d, key):
        if key == "sandwich":
            d["testPanels"] = None  # new sandwich: start again from all of its tested panels
        self.store.touch(self)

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
            h = (z["layups"][0].get("heights") if z["layups"] else None) or [320.0]
            z["layups"].append(prj.new_layup(self.store.p["sandwiches"][0]["id"], 0.0, heights=list(h)))
            self._fill_layups()
            self.store.touch(self)

    def del_layup(self):
        z = self._zone()
        i = self.lt.selected_index()
        if z is not None and i is not None and len(z["layups"]) > 1:
            del z["layups"][i]
            self._fill_layups()
            self.store.touch(self)

    def refresh(self):
        p = self.store.p
        if self.zt.rows is not p["fs"]["zones"] or self.zt.rowCount() != len(p["fs"]["zones"]):
            self.zt.set_rows(p["fs"]["zones"])
        z = self._zone()
        items = self.panel_items()
        if z is not None and (self.lt.rows is not z["layups"] or self.lt.rowCount() != len(z["layups"]) or items != getattr(self, "_items", None)):
            self._items = items  # new sandwich names or tested-panel counts: rebuild the combos
            sel = self.lt.selected_index()
            self._fill_layups()
            if sel is not None and sel < len(z["layups"]):
                self.lt.setCurrentCell(sel, 2)
        elif z is not None:  # the tested-panel counts change with the test data: update the cells in place
            self.lt_title.setText(f"<b>{z['name']}</b> — {len(z['layups'])} panel(s)")
            col = [c[0] for c in self.lt.cols].index("__tests")
            for i, lay in enumerate(z["layups"]):
                it = self.lt.item(i, col)
                if it is not None and it.text() != self._tests_label(lay):
                    self.lt.blockSignals(True)
                    it.setText(self._tests_label(lay))
                    self.lt.blockSignals(False)
            if not self._filling:
                self._fill_tests()
        b3 = tp.corr_settings(p)["setup"]["3pb"]["params"]
        self.setup_note.setText(f"<b>Theory</b> rows are compared at the SES span ({p['fs']['span']:g} mm). <b>Tested</b> panels are compared "
                                "at their own 3-point bend span L_test (set per panel on the Test data page; default "
                                f"{b3.get('L', 400):g} mm, specimen width {b3.get('b', 275):g} mm): the baseline tubes are evaluated over "
                                "the same span, and the specimen is scaled from its width b to each panel height h: "
                                "EI = k·L_test³/48 · h/b, P = P_test · h/b, energy = E_test · h/b. "
                                "Perimeter shear uses the measured first peak of the PS test.")
        rows_ = ses_rows(p)
        self.ev = rows_
        st = zone_status(p, rows_)
        enabled = [z for z in p["fs"]["zones"] if z.get("enabled")]
        masses = {}  # one mass per panel (area × areal mass), whatever its number of heights
        for r in rows_:
            if r["basis"] == "theory" and r["ev"] and r["zone"].get("enabled") and r["layup"].get("enabled", True):
                masses[id(r["layup"])] = r["ev"]["mass"]
        mass = sum(masses.values())
        n_th = sum(1 for z in enabled if st.get(z["id"], {}).get("theory"))
        tested_z = [z for z in enabled if st.get(z["id"], {}).get("test") is not None]
        n_te = sum(1 for z in tested_z if st[z["id"]]["test"])
        self.tiles.set([("Zones passing — theory", f"{n_th} / {len(enabled)}", "", "ok" if n_th == len(enabled) else "bad"),
                        ("Zones passing — tested panels", f"{n_te} / {len(tested_z)}" if tested_z else "no test data", "",
                         ("ok" if n_te == len(tested_z) else "bad") if tested_z else None),
                        ("Panel mass (enabled zones)", mass, "kg"), ("SES span · punch Ø", f"{p['fs']['span']:g} · {p['fs']['punch']:g}", "mm")])
        names = {s["id"]: s["name"] for s in p["sandwiches"]}
        out, plot_rows = [], []
        for r in rows_:
            z, lay, e = r["zone"], r["layup"], r["ev"]
            off = "" if (z.get("enabled") and lay.get("enabled", True)) else " (off)"
            lname = names.get(lay["sandwich"], lay["sandwich"]) + off
            basis = "Theory (kd)" if r["basis"] == "theory" else f"Test: {r['panel']['name']}"
            h = fmt(r["height"]) if r["height"] is not None else "—"
            if not e:
                out.append([z["name"], lname, h, "—", basis, (r["err"], "bad")] + [""] * (len(RESULT_HEAD) - 6))
                continue
            q = e["ratios"]
            ratios = [ratio_cell(q["EI"]), ratio_cell(q["strength"]), ratio_cell(q["energy"]), ratio_cell(q["perimeter"])]
            b = e["base"]
            ereq = fmt(e["energy_req"] / 1000) if e.get("energy_req") else "not checked"
            if r["basis"] == "theory":
                pv = e["panel"]
                vals = [fmt(pv["EI"] / 1e6), fmt(b["EI"] / 1e6), fmt(pv["Pfail"]), fmt(b["Pu"]), fmt(pv["energy"] / 1000), ereq,
                        fmt(e["Pps"]), pv["governing"], fmt(e["areal_mass"]), fmt(e["mass"])]
            else:
                v = e["values"]
                f_ = lambda x, k=1.0: "—" if x is None else fmt(x / k)
                miss = ("not tested: " + ", ".join(e["missing"])) if e["missing"] else ""
                vals = [f_(v["EI"], 1e6), fmt(b["EI"] / 1e6), f_(v["P"]), fmt(b["Pu"]), f_(v["E"], 1000), ereq, f_(v["Pps"]),
                        "; ".join(x for x in (miss, r["err"] or "") if x), "", ""]
            out.append([z["name"], lname, h, fmt(e["span"]), basis, verdict(e["pass_"])] + ratios + vals)
            if z.get("enabled") and lay.get("enabled", True):
                plot_rows.append((f"{z['name']}<br>{names.get(lay['sandwich'], lay['sandwich'])[:24]} · {r['height']:g} mm<br>{basis[:28]}"
                                  + ("" if r["basis"] == "theory" else f" · L {e['span']:g}"), q))
        self.rows = out
        self.res.set_rows(out, RESULT_HEAD)
        labels = [l for l, _q in plot_rows]
        data = [dict(type="bar", name=n, x=labels, y=[q[k] if q[k] is not None else 0 for _l, q in plot_rows], marker=dict(color=PALETTE[i]))
                for i, (k, n) in enumerate((("EI", "EI"), ("strength", "Strength"), ("energy", "Energy"), ("perimeter", "Perimeter shear")))]
        self.plot.show_fig(dict(data=data, layout=layout(None, None, "panel / baseline", barmode="group",
                                                         shapes=[dict(type="line", xref="paper", x0=0, x1=1, y0=1, y1=1, line=dict(color=C["bad"], dash="dash"))])))
        zs = p["fs"]["zones"]
        cur = self.chart_zone.id() or (zs[min(self._zi, len(zs) - 1)]["id"] if zs else None)
        self.chart_zone.sync([(z["id"], z["name"]) for z in zs], cur)
        self._zone_chart()

    def _zone_chart(self):
        """One plot per criterion (EI, failure load, energy, perimeter shear) for every panel × height × basis of one zone,
        each with its requirement as a dashed horizontal line. Theory solid, tested panels hatched; green meets it, red not."""
        rows_ = [r for r in getattr(self, "ev", []) if r["zone"]["id"] == self.chart_zone.id() and r["ev"]]
        z = prj.find(self.store.p["fs"]["zones"], self.chart_zone.id())
        names = {s["id"]: s["name"] for s in self.store.p["sandwiches"]}
        labels, tested, verdicts = [], [], []
        for r in rows_:
            lay = r["layup"]
            off = "" if lay.get("enabled", True) else " (off)"
            pname = r["panel"]["name"] if r["panel"] else ""
            pname = pname if len(pname) <= 18 else "…" + pname[-17:]  # keep the end: names often differ only in their number
            basis = "Theory (kd)<br> " if r["basis"] == "theory" else f"Test:<br>{pname}"
            basis += f"<br>L {r['ev']['span']:g} mm"
            sw = names.get(lay["sandwich"], lay["sandwich"]).split(" — ")[0][:20]
            lab = f"{sw}{off}<br>{r['height']:g} mm<br>{basis}"
            while lab in labels:  # equal category names would be drawn as one bar
                lab += " "
            labels.append(lab)
            tested.append(r["basis"] == "test"); verdicts.append(verdict(r["ev"]["pass_"])[0])

        def val(r, k):
            e = r["ev"]
            if r["basis"] == "theory":
                return dict(EI=e["panel"]["EI"], strength=e["panel"]["Pfail"], energy=e["panel"]["energy"], perimeter=e["Pps"])[k]
            return dict(EI=e["values"]["EI"], strength=e["values"]["P"], energy=e["values"]["E"], perimeter=e["values"]["Pps"])[k]

        # requirement of each bar: the tubes depend on the span, which differs between theory (SES span) and tested panels
        pshear = (z or {}).get("perimeterShearReq") or None
        reqs = dict(EI=[r["ev"]["base"]["EI"] for r in rows_], strength=[r["ev"]["base"]["Pu"] for r in rows_],
                    energy=[r["ev"].get("energy_req") for r in rows_], perimeter=[pshear for _r in rows_])
        spans = [r["ev"]["span"] for r in rows_]  # mm
        crit = [("EI", "Flexural rigidity EI [N·m²]", 1e6, "tubes"),
                ("strength", "Failure load [kN]", 1e3, "tubes at UTS"),
                ("energy", "Energy absorption [J]", 1e3, ("required" if z and float(z.get("energyReq") or 0) > 0 else "tubes ½·Pu²/k")),
                ("perimeter", "Perimeter shear [kN]", 1e3, "requirement")]
        n = len(crit)
        gap = 0.05
        hgt = (1 - gap * (n - 1)) / n
        ax = dict(gridcolor=C["border"], zerolinecolor="#3a4252", linecolor=C["border"])
        lay_ = layout(None, None, None, legend=False, margin=dict(t=30, b=70, l=70, r=150),
                      xaxis=dict(tickangle=0, automargin=True, anchor=f"y{n}"))
        data, shapes, ann = [], [], []
        for i, (k, title, unit, req_name) in enumerate(crit):
            rq = reqs[k]
            req = rq[0] if rq and all(x is not None for x in rq) else None
            yname = "y" if i == 0 else f"y{i + 1}"
            top = 1 - i * (hgt + gap)
            lay_["yaxis" if i == 0 else f"yaxis{i + 1}"] = dict(domain=[top - hgt, top], anchor="x", rangemode="tozero", **ax)
            ys = [None if val(r, k) is None else val(r, k) / unit for r in rows_]
            cols = [C["muted"] if (y is None or q is None) else (C["ok"] if y * unit >= q else C["bad"]) for y, q in zip(ys, rq)]
            data.append(dict(type="bar", x=labels, y=ys, yaxis=yname, name=title, marker=dict(
                color=cols, pattern=dict(shape=["/" if t else "" for t in tested], fillmode="overlay", fgcolor="rgba(0,0,0,0.5)", solidity=0.3)),
                hovertemplate=f"{title}: %{{y:.4g}}<extra>%{{x}}</extra>"))
            ann.append(dict(xref="paper", yref="paper", x=0, y=top, xanchor="left", yanchor="bottom", showarrow=False,
                            text=f"<b>{title}</b>" + ("" if req is not None else "  — not checked in this zone"),
                            font=dict(color=C["text"] if req is not None else C["muted"])))
            if req is None:
                continue
            line = dict(color=C["bad"], dash="dash", width=2)
            if all(abs(x - req) <= 1e-9 * max(abs(req), 1.0) for x in rq):  # one requirement for the whole zone
                shapes.append(dict(type="line", xref="paper", x0=0, x1=1, yref=yname, y0=req / unit, y1=req / unit, line=line))
                ann.append(dict(xref="paper", x=1, xanchor="left", yref=yname, y=req / unit, showarrow=False,
                                text=f" {fmt(req / unit)}<br> {req_name}", font=dict(color=C["bad"], size=10), align="left"))
                continue
            for j, (q, L) in enumerate(zip(rq, spans)):  # spans differ: a requirement segment, with its value, over each bar
                shapes.append(dict(type="line", xref="x", x0=j - 0.45, x1=j + 0.45, yref=yname, y0=q / unit, y1=q / unit, line=line))
                ann.append(dict(xref="x", x=j + 0.44, xanchor="right", yref=yname, y=q / unit, yanchor="bottom", showarrow=False,
                                text=f"{fmt(q / unit)} @ L {L:g}", font=dict(color=C["bad"], size=10), bgcolor="rgba(19,22,28,0.85)"))
            ann.append(dict(xref="paper", x=1, xanchor="left", yref=yname, y=max(rq) / unit, showarrow=False,
                            text=f" {req_name}<br> (per span)", font=dict(color=C["bad"], size=10), align="left"))
        for l, v in zip(labels, verdicts):
            ann.append(dict(x=l, y=1.0, yref="paper", yanchor="bottom", text=v, showarrow=False, yshift=14,
                            font=dict(color=C["ok"] if v == "PASS" else (C["bad"] if v == "FAIL" else C["muted"]))))
        lay_["shapes"], lay_["annotations"] = shapes, ann
        lay_["yaxis"]["gridcolor"] = C["border"]
        self.zplot.show_fig(dict(data=data, layout=lay_))

    def export(self):
        if hasattr(self, "rows"):
            exportable(self, "fs-ses-summary.csv", RESULT_HEAD, self.rows)


# ply-angle choices: key → (label, angles of the plies it adds)
ANGLE_OPTS = [("0", "0°", [0.0]), ("90", "90°", [90.0]), ("45", "+45°", [45.0]), ("-45", "−45°", [-45.0]),
              ("pm45", "±45° pair", [45.0, -45.0]), ("pm21", "±21° pair", [21.0, -21.0]), ("pm30", "±30° pair", [30.0, -30.0]), ("pm60", "±60° pair", [60.0, -60.0])]


def opt_settings(p):
    """Optimiser set-up kept in the project (p["fs"]["opt"])."""
    o = p["fs"].setdefault("opt", {})
    first = next((x["id"] for x in p["plies"] if "twill" in x["id"]), p["plies"][0]["id"] if p["plies"] else None)
    o.setdefault("materials", [first] if first else [])
    o.setdefault("angles", ["0", "pm45"])
    o.setdefault("custom", "")
    o.setdefault("nMin", 1); o.setdefault("nMax", 4)
    o.setdefault("outer", []); o.setdefault("inner", [])
    o.setdefault("core", None)
    o.setdefault("cMin", 10.0); o.setdefault("cMax", 35.0); o.setdefault("cStep", 2.5)
    return o


def ply_short(p, mid):
    """“T700 / epoxy UD prepreg (150 gsm)” → “T700 UD (150 gsm)”."""
    import re
    m = prj.find(p["plies"], mid)
    if not m:
        return mid
    n = re.sub(r"\s*/\s*epoxy\b", "", m["name"]).replace(" prepreg", "")
    return re.sub(r"\s+", " ", n).strip()[:30]


def ang_txt(a):
    return f"{a:+g}°" if a else "0°"


def opt_options(p, o):
    """[(label, [dict(mat, angle)])] middle-ply choices: every ticked material × every ticked angle (and custom angles)."""
    angs = [(lbl, a) for k, lbl, a in ANGLE_OPTS if k in o["angles"]]
    angs += [(ang_txt(v), [v]) for v in (parse_nums(o.get("custom") or "") or [])]
    mats = [m for m in o["materials"] if prj.find(p["plies"], m)]
    return [(f"{lbl} {ply_short(p, m)}", [dict(mat=m, angle=a) for a in al]) for m in mats for lbl, al in angs]


def wip_banner(text):
    """Amber “Work in progress” banner for pages that are still being developed."""
    w = QLabel(f"<b>Work in progress.</b> {text}")
    w.setWordWrap(True)
    w.setStyleSheet(f"color: {C['warn']}; background: #3a3220; border: 1px solid #5a4a28; border-radius: 6px; padding: 8px;")
    return w


class OptimiserPage(Page):
    title = "Minimum-mass panel optimiser — work in progress"
    wiki = "8-05-fs-optimiser"

    def build(self):
        o = opt_settings(self.store.p)
        self.add(wip_banner("The optimiser is still being developed: its inputs, search and results may change, and its candidates are "
                            "not yet verified. Check every result on the SES zones page and with tests before using it."))
        f = Flow(6)
        self.zone = f.add("Zone · panel · height to replace", Combo(width=380))
        self.core = f.add("Core", Combo(width=320))
        self.cmin = f.add("Core t min", Num(o["cMin"]), "mm")
        self.cmax = f.add("Core t max", Num(o["cMax"]), "mm")
        self.cstep = f.add("Core t step", Num(o["cStep"]), "mm")
        self.core.picked.connect(lambda v: self._put("core", v))
        for k, w in (("cMin", self.cmin), ("cMax", self.cmax), ("cStep", self.cstep)):
            w.value.connect(lambda v, k=k: self._put(k, v))
        self.add(card("Target and core", f, note("The core list holds every core of the library; “All cores” searches each of them.")))

        self.mats = CheckList(190)
        self.mats.changed.connect(self._mats_changed)
        self.angs = {}
        arow = Row()
        for k, lbl, _a in ANGLE_OPTS:
            cb = QCheckBox(lbl)
            cb.toggled.connect(lambda on, k=k: self._angle(k, on))
            self.angs[k] = cb
            arow.add(cb)
        g = Flow(4)
        self.custom = g.add("Other angles (single plies)", QLineEdit(o["custom"]))
        self.custom.setPlaceholderText("e.g. 15; -15; 75")
        self.custom.setFixedWidth(180)
        self.custom.editingFinished.connect(lambda: self._put("custom", self.custom.text()))
        self.nmin = g.add("Middle plies min", Num(o["nMin"], 60))
        self.nmax = g.add("Middle plies max", Num(o["nMax"], 60))
        self.nmin.value.connect(lambda v: self._put("nMin", int(max(0, v))))
        self.nmax.value.connect(lambda v: self._put("nMax", int(max(0, v))))
        self.add(card("Middle plies (searched)", note("Materials to use (tick one or more):"), self.mats, note("Ply angles:"), arow, g,
                      note("Every ticked material × angle is a choice; the search tries every combination of min…max choices between the "
                           "fixed plies (a ± pair counts as one choice of two plies).")))

        cols = [("mat", "Material", "combo", self.ply_items), ("angle", "Angle [°]", "num")]
        self.outer = DictTable(cols, readonly_key="__none__")
        self.inner = DictTable(cols, readonly_key="__none__")
        for t in (self.outer, self.inner):
            t.edited.connect(lambda _d, _k: self._saved())
        self.add(hbox(card("Face plies (fixed, outermost; listed from the outside in)", self.outer,
                           Row(button("+ Ply", lambda: self._add_fixed("outer")), button("Remove selected", lambda: self._del_fixed("outer"), danger=True))),
                      card("Core-side plies (fixed, next to the core; listed from the outside in)", self.inner,
                           Row(button("+ Ply", lambda: self._add_fixed("inner")), button("Remove selected", lambda: self._del_fixed("inner"), danger=True))),
                      stretches=[1, 1]))

        self.size_note = note("")
        self.add(card("Search", Row(button("Search", self.run, primary=True)), self.size_note,
                      note("Both faces are the same and mirrored about the core: face plies · middle plies · core-side plies · core · core-side "
                           "plies · middle plies · face plies. A candidate passes when EI, strength, energy (if the zone checks it) and perimeter "
                           "shear meet the zone's requirements, with the panel's knock-downs. Ranked by areal mass.")))
        self.tiles = Tiles(4)
        self.add(self.tiles)
        self.table = Table()
        self.plot = PlotView(420)
        self.add(hbox(card("Lightest passing candidates", self.table), card("Design space", self.plot), stretches=[3, 2]))
        self._loading = False

    # ---- settings
    def _o(self):
        return opt_settings(self.store.p)

    def _put(self, k, v):
        if self._loading:
            return
        self._o()[k] = v
        self._saved()

    def _saved(self):
        self.store.touch(self)
        self._size()

    def _angle(self, k, on):
        if self._loading:
            return
        a = [x for x in self._o()["angles"] if x != k]
        self._o()["angles"] = a + [k] if on else a
        self._saved()

    def _mats_changed(self, ids):
        if self._loading:
            return
        self._o()["materials"] = list(ids)
        self._saved()

    def _add_fixed(self, k):
        mats = self._o()["materials"] or [x["id"] for x in self.store.p["plies"][:1]]
        self._o()[k].append(dict(mat=mats[0], angle=0.0))
        (self.outer if k == "outer" else self.inner).set_rows(self._o()[k])
        self._saved()

    def _del_fixed(self, k):
        t = self.outer if k == "outer" else self.inner
        i = t.selected_index()
        if i is not None:
            del self._o()[k][i]
            t.set_rows(self._o()[k])
            self._saved()

    def ply_items(self):
        return [(x["id"], x["name"]) for x in self.store.p["plies"]]

    def _cores(self):
        cid = self._o()["core"]
        return list(self.store.p["cores"]) if cid == "*" else [c for c in self.store.p["cores"] if c["id"] == cid]

    def _size(self):
        o = self._o()
        try:
            n = layup_search_size(len(opt_options(self.store.p, o)), o["nMin"], o["nMax"], len(self._cores()), o["cMin"], o["cMax"], o["cStep"])
            self.size_note.setText(f"<b>{n:,}</b> candidates to evaluate (about {max(1, round(n * 0.003)):,} s; at most 30,000).")
        except Exception as e:
            self.size_note.setText(str(e))

    def refresh(self):
        p = self.store.p
        o = self._o()
        names = {s["id"]: s["name"] for s in p["sandwiches"]}
        self.zone.sync([(f'{z["id"]}|{l["id"]}|{h:g}', f'{z["name"]} · {names.get(l["sandwich"], l["sandwich"])[:30]} · {h:g} mm')
                        for z in p["fs"]["zones"] for l in z["layups"] for h in (l.get("heights") or [])], self.zone.id())
        if o["core"] is None:  # first use: the core of the panel to replace
            try:
                _z, lay, _h = self._target()
                o["core"] = prj.find(p["sandwiches"], lay["sandwich"])["core"]
            except Exception:
                o["core"] = p["cores"][0]["id"] if p["cores"] else "*"
        self._loading = True
        try:
            self.core.sync([("*", "All cores")] + [(c["id"], c["name"]) for c in p["cores"]], o["core"])
            if self.mats.ids() != [x["id"] for x in p["plies"]]:
                self.mats.set_items([(x["id"], x["name"], x["id"] in o["materials"]) for x in p["plies"]])
            self.mats.set_checked(o["materials"])
            for k, cb in self.angs.items():
                cb.setChecked(k in o["angles"])
            for t, k in ((self.outer, "outer"), (self.inner, "inner")):
                if t.rows is not o[k] or t.rowCount() != len(o[k]):
                    t.set_rows(o[k])
            for w, k in ((self.nmin, "nMin"), (self.nmax, "nMax"), (self.cmin, "cMin"), (self.cmax, "cMax"), (self.cstep, "cStep")):
                if w.get() != o[k] and not w.hasFocus():
                    w.set(o[k])
            if self.custom.text() != o["custom"] and not self.custom.hasFocus():
                self.custom.setText(o["custom"])
        finally:
            self._loading = False
        self._size()

    def _layers(self, defs):
        p = self.store.p
        return resolve_layers(dict(name="optimiser", layers=defs), p["plies"], p["cores"])

    def run(self):
        prog = None
        try:
            self.error.show_error(None)
            p = self.store.p
            o = self._o()
            z, lay, h = self._target()
            opts = opt_options(p, o)
            ropts = [(lbl, self._layers(d)) for lbl, d in opts]
            cores = self._cores()
            if not cores:
                raise ValueError("Pick a core")
            n = layup_search_size(len(opts), o["nMin"], o["nMax"], len(cores), o["cMin"], o["cMax"], o["cStep"])
            if n > 2000:
                prog = QProgressDialog("Searching layups…", "Cancel", 0, n, self)
                prog.setWindowModality(Qt.WindowModal)
                prog.setMinimumDuration(300)

            def tick(done, total):
                if prog is None:
                    return True
                prog.setValue(done)
                QApplication.processEvents()
                return not prog.wasCanceled()

            passing, allc = optimise_layup(z, self._layers(o["outer"]), self._layers(o["inner"]), ropts, o["nMin"], o["nMax"], cores,
                                           p["fs"]["span"], o["cMin"], o["cMax"], o["cStep"], kd=lay.get("kd"),
                                           perimeter_mode=p["fs"]["perimeterMode"], d_punch=p["fs"]["punch"], height=h, progress=tick)
            self.passing, self.opts = passing, opts
            self.tiles.set([("Evaluated", len(allc)), ("Passing", len(passing), "", "ok" if passing else "bad"),
                            ("Lightest", passing[0]["eval"]["areal_mass"] if passing else None, "kg/m²"),
                            ("Target", f"{z['name']} · {h:g} mm")])
            self.table.set_rows([[str(i + 1), self.describe(c), str(c["plies"]), c["core"]["name"], fmt(c["c"]), fmt(c["eval"]["areal_mass"]),
                                  ratio_cell(c["eval"]["ratios"]["EI"]), ratio_cell(c["eval"]["ratios"]["strength"]),
                                  ratio_cell(c["eval"]["ratios"]["energy"]), ratio_cell(c["eval"]["ratios"]["perimeter"]),
                                  c["eval"]["panel"]["governing"]] for i, c in enumerate(passing[:20])],
                                ["#", "Face (outside → core)", "Plies/face", "Core", "c mm", "kg/m²", "EI", "Strength", "Energy", "Perim.", "Governs"])
            self.table.setColumnWidth(0, 64)
            for i in range(min(20, len(passing))):
                b = QPushButton("Use")
                b.clicked.connect(lambda _=False, k=i: self.adopt(k))
                self.table.setCellWidget(i, 0, b)
            mins = [min(v for v in c["eval"]["ratios"].values() if v is not None) for c in allc]
            self.plot.show_fig(dict(data=[dict(type="scatter", mode="markers", x=[c["eval"]["areal_mass"] for c in allc], y=mins,
                                               text=[f"{self.describe(c)} · {c['core']['name']} · {c['c']} mm" for c in allc],
                                               marker=dict(size=7, color=[C["ok"] if c["eval"]["pass_"] else C["bad"] for c in allc]))],
                                    layout=layout(None, "areal mass (kg/m²)", "min equivalency ratio", legend=False, yaxis=dict(type="log"),
                                                  shapes=[dict(type="line", xref="paper", x0=0, x1=1, y0=1, y1=1, line=dict(dash="dot", color="#aaa"))])))
        except InterruptedError:
            self.error.show_error("Search cancelled.")
        except Exception as e:
            self.error.show_error(e)
        finally:
            if prog is not None:
                prog.close()

    def describe(self, c):
        """Face from the outside to the core, e.g. “+45° twill | 2× 0° UD, ±45° pair UD | 0° twill”."""
        p, o = self.store.p, self._o()
        fx = lambda defs: ", ".join(f"{ang_txt(float(d['angle']))} {ply_short(p, d['mat'])}" for d in defs)
        cnt = {}
        for i in c["combo"]:
            cnt[i] = cnt.get(i, 0) + 1
        mid = ", ".join((f"{k}× " if k > 1 else "") + self.opts[i][0] for i, k in sorted(cnt.items()))
        return " | ".join(x for x in (fx(o["outer"]), mid, fx(o["inner"])) if x)

    def _target(self):
        zid, lid, h = ((self.zone.id() or "") + "||").split("|")[:3]
        z = prj.find(self.store.p["fs"]["zones"], zid)
        if z is None:
            raise ValueError("Pick a zone")
        lay = prj.find(z["layups"], lid) or z["layups"][0]
        return z, lay, float(h) if h else (lay.get("heights") or [320.0])[0]

    def adopt(self, k):
        p, o = self.store.p, self._o()
        c = self.passing[k]
        layers = [dict(x) for x in o["outer"]] + [dict(d) for i in c["combo"] for d in self.opts[i][1]] + [dict(x) for x in o["inner"]]
        z, lay, h = self._target()
        lam = dict(id=M.uid("lam"), name=f"Optimised face — {z['name']} ({len(layers)} plies)", layers=layers)
        sw = dict(id=M.uid("sw"), name=f"{z['name']} — optimised / {c['core']['name'].split(' (')[0]} / {c['c']:g} mm", top=lam["id"], bot=lam["id"],
                  core=c["core"]["id"], c=c["c"], ribbon="x", wrinkleQ=0.5, tag="")
        p["laminates"].append(lam)
        p["sandwiches"].append(sw)
        lay["sandwich"] = sw["id"]
        lay["testPanels"] = None
        self.store.touch(self)
        self.tiles.set([("Applied", sw["name"], "", "ok")])


def _box(x0, x1, y0, y1, z0, z1, color, name, opacity=1.0):
    xs = [x0, x1, x1, x0, x0, x1, x1, x0]
    ys = [y0, y0, y1, y1, y0, y0, y1, y1]
    zs = [z0] * 4 + [z1] * 4
    return dict(type="mesh3d", x=xs, y=ys, z=zs, i=[0, 0, 4, 4, 0, 0, 1, 1, 2, 2, 3, 3], j=[1, 2, 5, 6, 1, 5, 2, 6, 3, 7, 0, 4],
                k=[2, 3, 6, 7, 5, 4, 6, 5, 7, 6, 4, 7], color=color, opacity=opacity, flatshading=True, name=name, hoverinfo="name",
                showlegend=False)


def _half_cyl(r, z0, z1, color, name, opacity=1.0, n=28):
    """Half cylinder on the y ≤ 0 side (section cut at y = 0), closed by its caps and the cut face."""
    import math
    ang = [math.pi + math.pi * k / n for k in range(n + 1)]
    xs = [r * math.cos(a) for a in ang] * 2 + [0.0, 0.0]
    ys = [r * math.sin(a) for a in ang] * 2 + [0.0, 0.0]
    zs = [z0] * (n + 1) + [z1] * (n + 1) + [z0, z1]
    cb, ct = 2 * n + 2, 2 * n + 3
    I, J, K = [], [], []
    for k in range(n):
        b0, b1, t0, t1 = k, k + 1, n + 1 + k, n + 2 + k
        I += [b0, b1, cb, ct]; J += [b1, t1, b1, t0]; K += [t1, t0, b0, t1]
        I += [b0]; J += [t1]; K += [t0]
    # cut face (y = 0): the rectangle between the ring ends at x = -r and x = +r
    I += [0, 0]; J += [n, 2 * n + 1]; K += [2 * n + 1, n + 1]
    return dict(type="mesh3d", x=xs, y=ys, z=zs, i=I, j=J, k=K, color=color, opacity=opacity, flatshading=True, name=name,
                hoverinfo="name", showlegend=False)


def _arrow(p0, p1, color, text):
    (x0, y0, z0), (x1, y1, z1) = p0, p1
    L = ((x1 - x0) ** 2 + (y1 - y0) ** 2 + (z1 - z0) ** 2) ** 0.5
    u, v, w = (x1 - x0) / L, (y1 - y0) / L, (z1 - z0) / L
    return [dict(type="scatter3d", x=[x0, x1], y=[y0, y1], z=[z0, z1], mode="lines", line=dict(color=color, width=8), hoverinfo="skip",
                 showlegend=False),
            dict(type="cone", x=[x1], y=[y1], z=[z1], u=[u], v=[v], w=[w], anchor="tip", sizemode="absolute", sizeref=L * 0.22,
                 colorscale=[[0, color], [1, color]], showscale=False, hoverinfo="skip"),
            dict(type="scatter3d", x=[x1 + u * L * 0.08], y=[y1], z=[z1 + w * L * 0.08 + (0 if w else L * 0.12)], mode="text", text=[text],
                 textfont=dict(color=color, size=13), hoverinfo="skip", showlegend=False)]


def insert_figure(sp, d_pot, d_bolt, r, v, d_ins=None):
    """3D half section of a potted insert in a sandwich panel with the pull-out and in-plane loads (coloured by their SF)."""
    import math
    t1, c, t2 = float(sp.t1), float(sp.c), float(sp.t2)
    rp = max(d_pot, d_bolt * 1.2) / 2
    rb = d_bolt / 2
    ri = min(max(float(d_ins) / 2 if d_ins else rb * 1.5, rb + 0.3), rp)  # metal insert bush, kept between bolt and potting
    W = max(4 * d_pot, 60.0, 3 * (t1 + c + t2))
    zt = t2 + c + t1
    face, core = "#5a6170", "#d9b44a"
    data = [_box(-W / 2, W / 2, -W / 2, 0, 0, t2, face, f"Bottom / inner face  t = {fmt(t2)} mm"),
            _box(-W / 2, W / 2, -W / 2, 0, t2, t2 + c, core, f"Core  c = {fmt(c)} mm", opacity=0.35),
            _box(-W / 2, W / 2, -W / 2, 0, t2 + c, zt, face, f"Top / outer face  t = {fmt(t1)} mm", opacity=0.9),
            _half_cyl(rp, t2, t2 + c, "#ff8f4f", f"Potting  Ø {fmt(d_pot)} mm", opacity=0.75),
            _half_cyl(ri, t2 + 0.2, zt + 0.6, "#b8c0cc", f"Metal insert  Ø {fmt(2 * ri)} mm"),
            _half_cyl(rb, zt + 0.6, zt + max(1.2 * d_pot, 18.0), "#8d97a8", f"Bolt  Ø {fmt(d_bolt)} mm")]
    # pull-out failure perimeter on the outer face (π·D_pot)
    a = [2 * math.pi * k / 72 for k in range(73)]
    data.append(dict(type="scatter3d", x=[rp * math.cos(t) for t in a], y=[min(0.0, rp * math.sin(t)) for t in a], z=[zt + 0.05] * 73,
                     mode="lines", line=dict(color=C["warn"], width=5, dash="dash"), name="Pull-out perimeter π·D", hoverinfo="name",
                     showlegend=False))
    col = lambda sf: C["ok"] if sf >= 1.5 else (C["warn"] if sf >= 1.0 else C["bad"])
    top = zt + max(1.2 * d_pot, 18.0)
    L = max(0.35 * W, 20.0)
    data += _arrow((0, 0, top), (0, 0, top + L), col(r["SFpull"]), f"Pull-out {v['pull'] / 1000:g} kN · SF {r['SFpull']:.2f}")
    data += _arrow((0, 0, zt + 0.5 * (top - zt)), (L, 0, zt + 0.5 * (top - zt)), col(r["SFshear"]),
                   f"In-plane {v['shear'] / 1000:g} kN · SF {r['SFshear']:.2f}")
    lay = layout(None, legend=False, height=560)
    lay["scene"] = scene("x (mm)", "y (mm)", "z (mm)", aspect="data", camera=dict(eye=dict(x=0.9, y=1.6, z=0.9)))
    lay["margin"] = dict(l=0, r=0, t=0, b=0)
    return dict(data=data, layout=lay)


class InsertsPage(Page):
    title = "Inserts & hard-points (early sizing) — work in progress"
    wiki = "8-03-fs-perimeter-inserts"

    def build(self):
        self.add(wip_banner("The insert sizing is still being developed: its inputs, formulas and the 3D view may change, and the screening "
                            "model is not yet verified against tests. FS Rules require physical tests of inserts and hard-points."))
        f = Flow(4)
        self.sw = f.add("Sandwich", Combo(width=300))
        self.v = {k: f.add(l, Num(v), u) for k, l, v, u in [("dPot", "Potting / insert flange Ø", 20, "mm"), ("dBolt", "Bolt Ø", 8, "mm"),
                                                              ("dIns", "Metal insert Ø", 12, "mm"),
                                                              ("bearing", "Face bearing allowable", 600, "MPa"), ("punch", "Face punch shear τ", 110, "MPa"),
                                                              ("eta", "Core shear efficiency η", 0.5, ""), ("pull", "Design pull-out load", 15000, "N"),
                                                              ("shear", "Design in-plane load", 15000, "N")]}
        self.sw.picked.connect(lambda _v: self.schedule())
        for w in self.v.values():
            w.value.connect(lambda _v: self.schedule())
        self.add(card("Potted insert", f, note("Pull-out ≈ π·D·(t_face·τ_punch + c·Fs_core·η); in-plane ≈ F_br·d_insert·(t1 + t2), with the face skins bearing on the metal insert. A hand-calc screen only — "
                                               "the rules require attachment / hard-point tests for monocoques. Calibrate η and τ from your own pull-out tests. Default loads: 15 kN "
                                               "pull-out and radial per bolt/insert (FS Rules 2027 T 3.16.6). Other cases: 30 kN per bolted attachment "
                                               "point (T 3.16.1), harness 13 kN / anti-submarine 6.5 kN (T 4.5). Core crushing under critical "
                                               "fasteners is not allowed (T 3.5.5).")))
        self.tiles = Tiles(4)
        self.add(self.tiles)
        self.plot3d = PlotView(560)
        self.add(card("3D view (half section through the insert)", self.plot3d, note(
            "Faces, core, potting (orange), metal insert and bolt cut in half at y = 0. Pull-out uses the potting Ø, in-plane bearing the metal insert Ø. The dashed ring on the outer face is the pull-out "
            "perimeter π·D. Load arrows: green SF ≥ 1.5, amber 1.0–1.5, red < 1. Drag to rotate, scroll to zoom.")))
        self.add(note(""), 1)

    def refresh(self):
        self.sw.sync(self.sw_items())
        s, sp = prj.sandwich(self.store.p, self.sw.id())
        v = {k: w.get() for k, w in self.v.items()}
        d_bear = max(v["dIns"], v["dBolt"])  # the face skins bear on the metal insert
        r = insert_check(sp, s.core, v["punch"], v["dPot"], d_bear, v["bearing"], v["pull"], v["shear"], v["eta"])
        self.tiles.set([("Pull-out capacity", r["pull"], "N"), ("SF pull-out", r["SFpull"], "", tone_sf(r["SFpull"])),
                        ("In-plane bearing capacity", r["shear"], "N"), ("SF in-plane", r["SFshear"], "", tone_sf(r["SFshear"]))])
        if not v["dBolt"] < v["dIns"] <= v["dPot"]:
            self.error.show_error(f"The metal insert Ø ({fmt(v['dIns'])} mm) should be larger than the bolt Ø ({fmt(v['dBolt'])} mm) "
                                  f"and not larger than the potting Ø ({fmt(v['dPot'])} mm); the 3D view clamps it.")
        self.plot3d.show_fig(insert_figure(sp, v["dPot"], v["dBolt"], r, v, v["dIns"]))


class RulesPage(Page):
    title = "Assumptions & rules"
    wiki = "8-04-fs-design-guide"

    def build(self):
        self.add(card("How to use the Formula Student suite", note(
            "<ol><li><b>Materials</b>: enter plies and cores from supplier / coupon data (ply calculator and micromechanics help).</li>"
            "<li><b>Laminates and sandwich panels</b>: build the face laminates (outer → inner) and the panels.</li>"
            "<li><b>Test data &amp; correlation</b>: import your 3-point bend and perimeter-shear curves, compare them with theory and read the knock-downs.</li>"
            "<li><b>SES zones</b>: set the baseline tube size/count and the perimeter-shear requirement of each zone, then pick one or more sandwich "
            "panels (with or without test data), enter their panel heights and tick the tested panels. You get a pass / fail for the theory and for "
            "every tested panel at every height.</li><li><b>Optimiser</b>: search for lighter layups; check floor and side panels with the Plate tool.</li></ol>")))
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
                              "; ".join(sorted({f"{h:g}" for l in z["layups"] for h in (l.get("heights") or [])}, key=float)),
                              f"{z['perimeterShearReq']:g} N" if z["perimeterShearReq"] else "—",
                              fmt(tube_props(z["od"], z["wall"])["EI"] / 1e6)] for z in self.store.p["fs"]["zones"]],
                            ["Zone", "Tube OD × wall (mm)", "I per tube (mm⁴)", "Count", "Panel heights (mm)", "Perimeter shear", "EI per tube (N·m²)"])
        self.rt.set_rows([[v["label"], f"{v['wall']:g}", f"{v['A']:g}", f"{v['I']:g}"] for v in RULE_TUBES.values()],
                         ["Application (T 3.2.1 Table 2)", "Min. wall (mm)", "Min. area (mm²)", "Min. I (mm⁴)"])
