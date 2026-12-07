"""Simplified FS monocoque: station/segment geometry, 3D view, mass, torsional & bending stiffness, zone areas."""
from __future__ import annotations

import copy

import numpy as np

from ... import project as prj
from ...core.monocoque import _lerp_station, analyse, torsion_correlation, wall_from_props
from ..common import (C, PALETTE, Combo, DictTable, Flow, Num, Page, PlotView, Row, Table, Tiles, button, card, fmt, hbox, layout, note,
                      scene, tabs, tone_sf, vbox)
from ..tub_sketch import TubSketch, clamp_loads, delete_station
from .fs import zone_status


class MonocoquePage(Page):
    title = "Simplified monocoque"
    wiki = "35-fs-monocoque"

    def build(self):
        m = self.store.p["monocoque"]
        f = Flow(6)
        self.front = f.add("Front torque point x (torque put in)", Num(m["frontTorqueX"]), "mm")
        self.rear = f.add("Rear torque point x (torque reacted)", Num(m["rearTorqueX"]), "mm")
        self.T = f.add("Design torque", Num(m["designTorque"]), "N·m")
        self.bx = f.add("Bending load position x", Num(m["bendLoadX"]), "mm")
        self.adders = f.add("Non-structural mass adders", Num(m["adders"]), "%")
        self.krear = f.add("Rear frame stiffness (0 = rigid)", Num(m["rearFrameStiffness"]), "N·m/deg")
        self.kf = f.add("Torsion correlation factor", Num(m["torsionFactor"]))
        self.kmeas = f.add("Measured tub stiffness (torsion test)", Num(m.get("measuredTorsion", 0)), "N·m/deg")
        for w, k in ((self.front, "frontTorqueX"), (self.rear, "rearTorqueX"), (self.T, "designTorque"), (self.bx, "bendLoadX"), (self.adders, "adders"), (self.krear, "rearFrameStiffness"),
                     (self.kf, "torsionFactor"), (self.kmeas, "measuredTorsion")):
            w.value.connect(lambda v, k=k: self._set(k, v))
        self.add(card("Load path & correlation", f, Row(button("Set correlation factor from measured stiffness", self.correlate)),
                      note("Idealised thin-walled model: rigid bulkheads at every station, no cross-section distortion, perfect joints. "
                           "Closed cells use Bredt-Batho; open (cockpit) runs use Vlasov torsion with warping restrained by the bulkheads / closed "
                           "neighbours plus the side walls' shear flexibility. Real tubs are softer — measure one and enter the correlation factor.")))
        # geometry tables
        zi = lambda: [("", "—")] + [(z["id"], z["name"]) for z in self.store.p["fs"]["zones"]]
        swo = lambda: [("", "OPEN (no top)")] + self.sw_items()
        self.st = DictTable([("name", "Station", "text"), ("x", "x [mm]", "num"), ("wBot", "Floor width\n[mm]", "num"), ("wTop", "Top width\n[mm]", "num"),
                             ("h", "Height\n[mm]", "num"), ("z0", "Floor height\n[mm]", "num")], readonly_key="__none__")
        self.sg = DictTable([("name", "Segment (to next station)", "text"), ("floor", "Floor panel", "combo", self.sw_items), ("side", "Side panels", "combo", self.sw_items),
                             ("top", "Top panel", "combo", swo), ("rim", "Cockpit rim\n[mm]", "num"), ("floorZone", "Floor zone", "combo", zi),
                             ("sideZone", "Side zone", "combo", zi), ("topZone", "Top zone", "combo", zi)], readonly_key="__none__")
        self.bh = DictTable([("name", "Bulkhead", "text"), ("station", "Station #", "num"), ("sandwich", "Panel", "combo", self.sw_items),
                             ("opening", "Opening\nfraction", "num"), ("zone", "Zone", "combo", zi)], readonly_key="__none__")
        for t in (self.st, self.sg, self.bh):
            t.edited.connect(lambda _d, _k: self.store.touch(self))
        geo = tabs((vbox(Row(button("+ Station at rear", self.add_station), button("Insert after selected", self.insert_station),
                                 button("Delete selected station", self.del_station, danger=True)), self.st,
                         note("Stations run front → rear (x increasing). Each station is a trapezoid: floor width, top width, height and floor height above ground.")), "Stations"),
                   (vbox(self.sg, note("Segment i spans station i → i+1. Choose “OPEN” as top panel for cockpit segments; the rim is an inward lip along the top "
                                       "of each side wall (uses the side panel). Zone tags link panel areas and SES pass/fail to the zones table.")), "Segments"),
                   (vbox(Row(button("+ Bulkhead", self.add_bh), button("Delete selected bulkhead", self.del_bh, danger=True)), self.bh,
                         note("Bulkheads restrain warping and add mass (area × (1 − opening)).")), "Bulkheads"))
        self.add(card("Geometry", geo))
        # 2D views
        self.xy = TubSketch("xy", self._m, 380)
        self.xz = TubSketch("xz", self._m, 330)
        for a, b in ((self.xy, self.xz), (self.xz, self.xy)):
            a.moving.connect(b.update)
            a.edited.connect(self._rebuild)
            a.picked.connect(self._select)
        self.st.itemSelectionChanged.connect(lambda: self.st.selected_index() is not None and self._select(self.st.selected_index(), table=False))
        self.add(card("2D views", self.xy, self.xz,
                      note("Top view (x–y) and side view (x–z). In both: drag ● to move a station, ◆ to move the front and rear torque points and ▼ for "
                           "the bending load; double-click to add a station; right-click a station for bulkheads and deleting, or a segment to open or close "
                           "its top; Delete removes the selected station. Top view: □ top width, ■ floor width (both sides change together). Side view: "
                           "■ floor height (the top stays where it is), □ top height. Hold Shift for 1 mm steps (default 5 mm). The torque points can sit "
                           "anywhere on the tub: a segment that is only partly between them counts with that part of its length.")))
        self.tiles = Tiles(5)
        self.add(self.tiles)
        self.color = Combo([("sw", "Colour: panel type"), ("zone", "Colour: SES zone status"), ("mass", "Colour: areal mass"), ("twist", "Colour: share of twist")], "sw")
        self.color.picked.connect(lambda _v: self.schedule())
        self.view = PlotView(560)
        self.add(card("3D model", Row(self.color), self.view))
        self.prof = PlotView(420)
        self.segt = Table()
        self.add(hbox(card("Torsion & bending along the tub", self.prof), card("Segments", self.segt), stretches=[1, 1]))
        self.mass_sw, self.mass_zone = Table(), Table()
        self.add(hbox(card("Mass by panel type", self.mass_sw), card("Area & mass by SES zone", self.mass_zone,
                                                                         Row(button("Push zone areas (per layup) to SES table", self.push_areas))), stretches=[1, 1]))

    # ---------------- edits
    def _set(self, k, v):
        self.store.p["monocoque"][k] = v
        self.store.touch(self)

    def _m(self):
        return self.store.p["monocoque"]

    def add_station(self):
        m = self._m()
        last = copy.deepcopy(m["stations"][-1])
        last["x"] += 300
        last["name"] = f"Station {len(m['stations']) + 1}"
        m["stations"].append(last)
        m["segments"].append(copy.deepcopy(m["segments"][-1]) | {"name": f"Segment {len(m['segments']) + 1}"})
        self._rebuild()

    def insert_station(self):
        m = self._m()
        i = self.st.selected_index()
        if i is None or i >= len(m["stations"]) - 1:
            return self.add_station()
        a, b = m["stations"][i], m["stations"][i + 1]
        mid = {k: (a[k] + b[k]) / 2 if isinstance(a[k], (int, float)) else a[k] for k in a}
        mid["name"] = f"Station {i + 2}"
        m["stations"].insert(i + 1, mid)
        m["segments"].insert(i + 1, copy.deepcopy(m["segments"][i]) | {"name": m["segments"][i]["name"] + " b"})
        for bh in m["bulkheads"]:
            if bh["station"] > i:
                bh["station"] += 1
        self._rebuild()

    def del_station(self):
        m = self._m()
        i = self.st.selected_index()
        if i is None or len(m["stations"]) <= 2:
            return
        delete_station(m, i)
        self._rebuild()

    def add_bh(self):
        self._m()["bulkheads"].append(dict(name="Bulkhead", station=0, sandwich=self.store.p["sandwiches"][0]["id"], opening=0.0, zone=""))
        self._rebuild()

    def del_bh(self):
        i = self.bh.selected_index()
        if i is not None:
            del self._m()["bulkheads"][i]
            self._rebuild()

    def _rebuild(self):
        m = self._m()
        clamp_loads(m)
        self.st.set_rows(m["stations"]); self.sg.set_rows(m["segments"]); self.bh.set_rows(m["bulkheads"])
        self.store.touch(self)

    def _select(self, i, table=True):
        n = len(self._m()["stations"])
        i = min(max(int(i), 0), n - 1)
        self.xy.set_selected(i); self.xz.set_selected(i)
        if table and self.st.selected_index() != i and i < self.st.rowCount():
            self.st.blockSignals(True); self.st.selectRow(i); self.st.blockSignals(False)


    def correlate(self):
        if getattr(self, "res", None) and self.kmeas.get() > 0:
            f = torsion_correlation(self.res.k_tors, self.kmeas.get())
            self.kf.set(round(f, 4))
            self._set("torsionFactor", round(f, 4))

    def push_areas(self):
        if not getattr(self, "res", None):
            return
        prj.apply_zone_areas(self.store.p, self.res.by_zone_sw, "simplified monocoque")
        self.store.touch(self)

    # ---------------- results
    def refresh(self):
        p = self.store.p
        m = p["monocoque"]
        if self.st.rows is not m["stations"] or self.st.rowCount() != len(m["stations"]):
            self.st.set_rows(m["stations"]); self.sg.set_rows(m["segments"]); self.bh.set_rows(m["bulkheads"])
        for w, k in ((self.front, "frontTorqueX"), (self.rear, "rearTorqueX"), (self.bx, "bendLoadX")):
            if w.get() != m[k] and not w.hasFocus():
                w.set(m[k])
        self._select(self.xy.sel, table=False)
        self.xy.reset_view(); self.xz.reset_view()
        used = {s["id"] for s in p["sandwiches"]}
        walls = {s["id"]: wall_from_props(s["id"], prj.sandwich(p, s["id"])[1]) for s in p["sandwiches"] if s["id"] in used}
        r = analyse(m, walls)
        self.res = r
        span = m["rearTorqueX"] - m["frontTorqueX"]
        self.tiles.set([("Tub mass (incl. adders)", r.mass, "kg"), ("Panel mass", r.mass_struct, "kg"), ("Panel area", r.area, "m²"),
                        ("Torsional stiffness (idealised)", r.k_tors, "N·m/deg"),
                        ("Torsional stiffness (corrected, with rear frame)", r.k_tors_corr, "N·m/deg"),
                        ("Stiffness / mass", r.k_tors_corr / r.mass, "N·m/deg/kg"), ("Bending stiffness (SS, point load)", r.k_bend, "N/mm"),
                        ("Torque span", span, "mm"), ("CoG x / z", f"{r.cog[0]:.0f} / {r.cog[2]:.0f}", "mm"),
                        ("Min wall SF at design torque", min(s["SF_shear"] for s in r.segments if s["in_path"]), "", tone_sf(min(s["SF_shear"] for s in r.segments if s["in_path"])))]
                       + [("Warning", w, "", "warn") for w in r.warnings])
        self._view(r)
        pr = r.profile
        self.prof.show_fig(dict(data=[dict(type="scatter", x=pr["x"].tolist(), y=(pr["GJ_eff"] / 1e6).tolist(), name="effective GJ (N·m²/rad)"),
                                      dict(type="scatter", x=pr["x"].tolist(), y=(pr["EIy"] / 1e9).tolist(), name="EI vertical (kN·m²)", line=dict(dash="dot")),
                                      dict(type="scatter", x=pr["x"].tolist(), y=pr["twist_deg"].tolist(), name="twist at design torque (deg)", yaxis="y2", line=dict(color=PALETTE[2]))],
                                layout=layout(None, "x from front bulkhead (mm)", "stiffness", yaxis=dict(type="log"),
                                              yaxis2=dict(title=dict(text="twist (deg)"), overlaying="y", side="right", gridcolor="rgba(0,0,0,0)"))))
        self.segt.set_rows([[s["name"], "closed" if s["closed"] else "open", fmt(s["l"]), fmt(s["k_seg"]), f"{s['share'] * 100:.1f} %" if s["in_path"] else "—",
                             fmt(s["EIy"] / 1e9), fmt(s["q"]), (fmt(s["SF_shear"]), tone_sf(s["SF_shear"]))] for s in r.segments],
                           ["Segment", "Section", "Length mm", "k segment N·m/deg", "Share of twist", "EI kN·m²", "q N/mm @T", "Wall SF"])
        names = {s["id"]: s["name"] for s in p["sandwiches"]}
        self.mass_sw.set_rows([[names.get(k, k), fmt(v["area"]), fmt(v["mass"])] for k, v in r.by_sandwich.items()], ["Panel", "Area m²", "Mass kg"])
        zn = {z["id"]: z for z in p["fs"]["zones"]}
        self.mass_zone.set_rows([[zn[k]["name"] if k in zn else k, fmt(v["area"]), fmt(sum(l["areaM2"] for l in zn[k]["layups"])) if k in zn else "—", fmt(v["mass"])] for k, v in r.by_zone.items()],
                                ["Zone", "Model area m²", "SES table area m²", "Mass kg"])

    def _station_at(self, x):
        st = self._m()["stations"]
        for a, b in zip(st, st[1:]):
            if a["x"] <= x <= b["x"]:
                return _lerp_station(a, b, (x - a["x"]) / (b["x"] - a["x"]))
        return st[0] if x < st[0]["x"] else st[-1]

    def _view(self, r):
        mode = self.color.id()
        p = self.store.p
        names = {s["id"]: s["name"] for s in p["sandwiches"]}
        status = {}
        if mode == "zone":
            status = zone_status(p)
        data = []

        def mesh(quads, name, color=None, intensity=None, cmin=None, cmax=None, scale=None, opacity=0.9, show=True):
            X, Y, Z, I, J, K, inten = [], [], [], [], [], [], []
            for qi, q in enumerate(quads):
                b = len(X)
                X += q[:, 0].tolist(); Y += q[:, 1].tolist(); Z += q[:, 2].tolist()
                I += [b, b]; J += [b + 1, b + 2]; K += [b + 2, b + 3]
                if intensity is not None:
                    inten += [intensity[qi]] * 4
            tr = dict(type="mesh3d", x=X, y=Y, z=Z, i=I, j=J, k=K, name=name, opacity=opacity, flatshading=True, showlegend=show, hoverinfo="name",
                      lighting=dict(ambient=0.6, diffuse=0.7))
            if intensity is not None:
                tr.update(intensity=inten, colorscale=scale or "Viridis", cmin=cmin, cmax=cmax, colorbar=dict(thickness=12, len=0.6))
            else:
                tr["color"] = color
            return tr

        if mode == "sw":
            groups = {}
            for pn in r.panels:
                groups.setdefault(pn["sw"], []).append(pn["quad"])
            for i, (k, qs) in enumerate(groups.items()):
                data.append(mesh(qs, names.get(k, k), PALETTE[i % len(PALETTE)]))
        elif mode == "zone":
            groups = {"pass": [], "fail": [], "untagged": []}
            for pn in r.panels:
                s = status.get(pn["zone"]) if pn["zone"] else None
                groups["untagged" if s is None else ("pass" if s else "fail")].append(pn["quad"])
            for k, col in (("pass", C["ok"]), ("fail", C["bad"]), ("untagged", "#6b7385")):
                if groups[k]:
                    data.append(mesh(groups[k], f"zone {k}", col))
        elif mode == "mass":
            am = [pn["areal_mass"] for pn in r.panels]
            data.append(mesh([pn["quad"] for pn in r.panels], "areal mass (kg/m²)", intensity=am, cmin=min(am), cmax=max(am), show=False))
        else:
            share = {s["i"]: s["share"] * 100 for s in r.segments}
            vals = [share.get(pn["seg"], 0) for pn in r.panels]
            data.append(mesh([pn["quad"] for pn in r.panels], "share of twist (%)", intensity=vals, cmin=0, cmax=max(vals) or 1, scale="Inferno", show=False))
        ex, ey, ez = [], [], []
        for pn in r.panels:
            q = np.vstack([pn["quad"], pn["quad"][:1]])
            ex += q[:, 0].tolist() + [None]; ey += q[:, 1].tolist() + [None]; ez += q[:, 2].tolist() + [None]
        data.append(dict(type="scatter3d", x=ex, y=ey, z=ez, mode="lines", line=dict(color="#0d0f14", width=2), hoverinfo="skip", showlegend=False))
        m = p["monocoque"]
        for x, key, col in ((m["frontTorqueX"], "front torque", C["warn"]), (m["rearTorqueX"], "rear torque", C["warn"]), (m["bendLoadX"], "P", C["bad"])):
            s = self._station_at(x)
            ztop = s["z0"] + s["h"]
            data.append(dict(type="scatter3d", x=[x, x], y=[0, 0], z=[s["z0"], ztop + 40], mode="lines", line=dict(color=col, width=5, dash="dash"), hoverinfo="skip", showlegend=False))
            data.append(dict(type="scatter3d", x=[x], y=[0], z=[ztop + 70], mode="text", text=[("⟳ " if key != "P" else "▼ ") + key], textfont=dict(color=col), showlegend=False))
        lay = layout(None, legend=True, height=560)
        lay["scene"] = scene("x (mm, rearward)", "y (mm)", "z (mm)", aspect="data", camera=dict(eye=dict(x=-1.3, y=-1.5, z=0.9)))
        lay["margin"] = dict(l=0, r=0, t=10, b=0)
        self.view.show_fig(dict(data=data, layout=lay))
