"""Laminate builder: layup codes, ply table, ABD, engineering constants, 3D stack view."""
from __future__ import annotations

import math

import numpy as np
from PySide6.QtWidgets import QLineEdit, QListWidget, QListWidgetItem

from ...core import materials as M
from ...core.clt import build_laminate, classify, eng_constants, parse_layup, resolve_layers, to_layup_code
from ..common import (C, PALETTE, Combo, DictTable, Num, Page, PlotView, Row, Table, Tiles, button, card, fmt, hbox, layout,
                      note, scene, tabs, vbox)


def stack_figure(layers, title=None, exaggerate=None):
    """3-D exploded view of a laminate: one slab per ply with its fibre direction drawn on top."""
    data = []
    n = len(layers)
    if not n:
        return dict(data=[], layout=layout())
    a = 100.0
    gap = 6.0
    thick = exaggerate or 3.0
    z = (n - 1) * (thick + gap) / 2
    mats = {}
    for i, (lam, ang) in enumerate(layers):
        col = mats.setdefault(lam.id, PALETTE[len(mats) % len(PALETTE)])
        zt, zb = z, z - thick
        xs = [0, a, a, 0, 0, a, a, 0]
        ys = [0, 0, a, a, 0, 0, a, a]
        zs = [zb] * 4 + [zt] * 4
        I = [0, 0, 4, 4, 0, 0, 1, 1, 2, 2, 3, 3]
        J = [1, 2, 5, 6, 1, 5, 2, 6, 3, 7, 0, 4]
        K = [2, 3, 6, 7, 5, 4, 6, 5, 7, 6, 4, 7]
        data.append(dict(type="mesh3d", x=xs, y=ys, z=zs, i=I, j=J, k=K, color=col, opacity=0.55 if lam.is_core else 0.85, flatshading=True,
                         name=f"{i + 1}: {ang:g}° {lam.name}", hoverinfo="name", showlegend=False))
        if not lam.is_core:
            th = math.radians(ang)
            ux, uy = math.cos(th), math.sin(th)
            px, py = -uy, ux
            lx, ly, lz = [], [], []
            for s in np.linspace(-a * 0.75, a * 0.75, 9):
                cx, cy = a / 2 + px * s, a / 2 + py * s
                # clip a long line through (cx, cy) to the square
                ts = []
                for t in np.linspace(-a, a, 401):
                    x, y = cx + ux * t, cy + uy * t
                    if 0 <= x <= a and 0 <= y <= a:
                        ts.append((x, y))
                if len(ts) > 1:
                    lx += [ts[0][0], ts[-1][0], None]; ly += [ts[0][1], ts[-1][1], None]; lz += [zt + 0.05, zt + 0.05, None]
            data.append(dict(type="scatter3d", x=lx, y=ly, z=lz, mode="lines", line=dict(color="white", width=3), hoverinfo="skip", showlegend=False))
        data.append(dict(type="scatter3d", x=[a + 8], y=[0], z=[(zt + zb) / 2], mode="text", text=[f"{i + 1}: {ang:g}°"],
                         textfont=dict(color=C["text"], size=11), hoverinfo="skip", showlegend=False))
        z -= thick + gap
    lay = layout(title, legend=False, height=520)
    lay["scene"] = scene("x", "y", "", aspect="manual", aspectratio=dict(x=1, y=1, z=0.9),
                         camera=dict(eye=dict(x=1.5, y=-1.6, z=0.9)))
    lay["scene"]["zaxis"]["showticklabels"] = False
    lay["margin"] = dict(l=0, r=0, t=30 if title else 0, b=0)
    return dict(data=data, layout=lay)


def clean(Mx, rel=1e-9):
    """Zero out floating-point noise relative to the largest entry."""
    Mx = np.array(Mx, dtype=float)
    Mx[np.abs(Mx) < rel * (np.abs(Mx).max() or 1)] = 0.0
    return Mx


def matrix_rows(Mx, labels=None, sig=4):
    return [[(labels[i] if labels else str(i + 1))] + [fmt(v, sig) for v in row] for i, row in enumerate(clean(Mx))]


class LaminatePage(Page):
    title = "Laminate builder"
    wiki = "4-01-clt"

    def build(self):
        self.list = QListWidget()
        self.list.setMaximumWidth(330)
        self.list.setMinimumHeight(180)
        self.list.currentRowChanged.connect(self._pick)
        self.name = QLineEdit()
        self.name.editingFinished.connect(self._rename)
        left = vbox(self.list, Row(button("New", self.new_lam), button("Duplicate", self.dup_lam), button("Delete", self.del_lam, danger=True)),
                    self.name)
        self.code = QLineEdit("[0/±45/90]s")
        self.code.setMinimumWidth(240)
        self.code.returnPressed.connect(self.apply_code)
        self.codemat = Combo(width=260)
        self.rot = Num(45, 60)
        self.layers = DictTable([("mat", "Material", "combo", self.mat_items), ("angle", "Angle [°]", "num"), ("t", "t override [mm]", "num")],
                                movable_rows=True)
        self.layers.edited.connect(lambda _d, _k: self._changed())
        self.layers.moved.connect(lambda _a, _b: self.store.touch(self))
        ed = vbox(Row(self.code, self.codemat, button("Apply layup code", self.apply_code, primary=True)),
                  Row(button("+ Ply", self.add_ply), button("Delete ply", self.del_ply, danger=True), button("▲", lambda: self.move(-1)),
                      button("▼", lambda: self.move(1)), button("Reverse", self.reverse), button("Make symmetric", self.mirror),
                      button("Rotate all by", self.rotate), self.rot),
                  self.layers, note("Ply 1 is the top ply (z up from the mid-plane). <b>Drag a ply by its number (⠿) to move it</b>, or use ▲ ▼. Leave “t override” blank to use the material thickness. "
                                    "Cores can be placed in a laminate too (e.g. a full sandwich stack)."))
        self.add(hbox(card("Laminates", left), card("Stacking sequence", ed), stretches=[0, 1]))
        self.tiles = Tiles(6)
        self.cls = note("")
        self.add(card("Laminate properties", self.cls, self.tiles))
        self.tA, self.tB, self.tD, self.tabd, self.tAs = (Table() for _ in range(5))
        lab = ["Nx", "Ny", "Nxy", "Mx", "My", "Mxy"]
        self.lab = lab
        mats = tabs((vbox(self.tA, self.tB, self.tD), "A · B · D"), (vbox(self.tabd), "ABD⁻¹ (compliance)"), (vbox(self.tAs, note("Transverse shear stiffness As = 5/6 Σ G·t (44 = yz, 55 = xz), N/mm.")), "As"))
        self.stack3d = PlotView(520)
        self.add(hbox(card("Stiffness matrices (N, mm)", mats), card("3D stack (exploded, ply thickness exaggerated)", self.stack3d), stretches=[1, 1]))

    # ---------------- helpers
    def mat_items(self):
        p = self.store.p
        return [(m["id"], m["name"]) for m in p["plies"]] + [(c["id"], "CORE · " + c["name"]) for c in p["cores"]]

    def cur(self):
        p = self.store.p
        return next((l for l in p["laminates"] if l["id"] == p.get("activeLaminate")), p["laminates"][0])

    def _fill_list(self):
        self.list.blockSignals(True)
        self.list.clear()
        cur = self.cur()
        for i, l in enumerate(self.store.p["laminates"]):
            self.list.addItem(QListWidgetItem(l["name"]))
            if l is cur:
                self.list.setCurrentRow(i)
        self.list.blockSignals(False)
        self.name.setText(cur["name"])
        self.layers.set_rows(cur["layers"])

    def _pick(self, i):
        if 0 <= i < len(self.store.p["laminates"]):
            self.store.p["activeLaminate"] = self.store.p["laminates"][i]["id"]
            self.name.setText(self.cur()["name"])
            self.layers.set_rows(self.cur()["layers"])
            self.store.touch(self)

    def _rename(self):
        c = self.cur()
        if self.name.text() and self.name.text() != c["name"]:
            c["name"] = self.name.text()
            self.list.currentItem().setText(c["name"])
            self.store.touch(self)

    def _changed(self, rebuild=False):
        if rebuild:
            self.layers.set_rows(self.cur()["layers"])
        self.store.touch(self)

    # ---------------- actions
    def new_lam(self):
        l = dict(id=M.uid("lam"), name="New laminate", layers=[dict(mat=self.store.p["plies"][0]["id"], angle=a) for a in (0, 90, 90, 0)])
        self.store.p["laminates"].append(l)
        self.store.p["activeLaminate"] = l["id"]
        self._fill_list()
        self.store.touch(self)

    def dup_lam(self):
        import copy
        c = copy.deepcopy(self.cur())
        c["id"], c["name"] = M.uid("lam"), c["name"] + " (copy)"
        self.store.p["laminates"].append(c)
        self.store.p["activeLaminate"] = c["id"]
        self._fill_list()
        self.store.touch(self)

    def del_lam(self):
        p = self.store.p
        if len(p["laminates"]) <= 1:
            return
        cur = self.cur()
        used = [s["name"] for s in p["sandwiches"] if cur["id"] in (s["top"], s["bot"])]
        if used:
            self.error.show_error(f"“{cur['name']}” is used by sandwich(es): {', '.join(used)}")
            return
        p["laminates"].remove(cur)
        p["activeLaminate"] = p["laminates"][0]["id"]
        self._fill_list()
        self.store.touch(self)

    def apply_code(self):
        try:
            angles = parse_layup(self.code.text())
        except Exception as e:
            self.error.show_error(e)
            return
        mat = self.codemat.id()
        self.cur()["layers"][:] = [dict(mat=mat, angle=a) for a in angles]
        self._changed(True)

    def add_ply(self):
        L = self.cur()["layers"]
        L.append(dict(L[-1]) if L else dict(mat=self.store.p["plies"][0]["id"], angle=0))
        self._changed(True)

    def del_ply(self):
        i = self.layers.selected_index()
        L = self.cur()["layers"]
        if i is not None and len(L) > 1:
            del L[i]
            self._changed(True)

    def move(self, d):
        i = self.layers.selected_index()
        L = self.cur()["layers"]
        if i is None or not (0 <= i + d < len(L)):
            return
        L[i], L[i + d] = L[i + d], L[i]
        self._changed(True)
        self.layers.selectRow(i + d)

    def reverse(self):
        self.cur()["layers"].reverse()
        self._changed(True)

    def mirror(self):
        L = self.cur()["layers"]
        L[:] = L + [dict(x) for x in reversed(L)]
        self._changed(True)

    def rotate(self):
        for l in self.cur()["layers"]:
            l["angle"] = ((l["angle"] + self.rot.get() + 90) % 180) - 90
        self._changed(True)

    # ---------------- results
    def refresh(self):
        p = self.store.p
        if self.list.count() != len(p["laminates"]) or self.layers.rows is not self.cur()["layers"]:
            self._fill_list()
        self.codemat.sync([(m["id"], m["name"]) for m in p["plies"]])
        cur = self.cur()
        layers = resolve_layers(cur, p["plies"], p["cores"])
        L = build_laminate(layers)
        e = {k: (0.0 if abs(v) < 1e-12 else v) for k, v in eng_constants(L).items()}
        c = classify(L)
        chips = [k.replace("_", " ") for k, v in c.items() if v] + ([] if c["symmetric"] else ["UNSYMMETRIC (B ≠ 0: warps on cure / couples bending)"])
        code = to_layup_code([l["angle"] for l in cur["layers"]])
        self.cls.setText(f"<b>{code}</b> &nbsp; · &nbsp; {len(layers)} plies &nbsp; · &nbsp; " + " · ".join(chips))
        self.tiles.set([("Thickness h", L.h, "mm"), ("Areal mass", L.areal_mass, "kg/m²"), ("Ex", e["Ex"], "MPa"), ("Ey", e["Ey"], "MPa"),
                        ("Gxy", e["Gxy"], "MPa"), ("νxy", e["nuxy"]), ("Ex flexural", e["Exf"], "MPa"), ("Ey flexural", e["Eyf"], "MPa"),
                        ("Gxy flexural", e["Gxyf"], "MPa"), ("αx", e["cteX"], "1/K"), ("αy", e["cteY"], "1/K"), ("ηxy,x", e["etaxyx"])])
        self.tA.set_rows(matrix_rows(L.A, ["1", "2", "6"]), ["A (N/mm)", "1", "2", "6"])
        self.tB.set_rows(matrix_rows(L.B, ["1", "2", "6"]), ["B (N)", "1", "2", "6"])
        self.tD.set_rows(matrix_rows(L.D, ["1", "2", "6"]), ["D (N·mm)", "1", "2", "6"])
        self.tabd.set_rows(matrix_rows(L.abd, ["ε0x", "ε0y", "γ0xy", "κx", "κy", "κxy"], 3), [""] + self.lab)
        self.tAs.set_rows(matrix_rows(L.As, ["44 (yz)", "55 (xz)"]), ["As (N/mm)", "yz", "xz"])
        self.stack3d.show_fig(stack_figure(layers))
