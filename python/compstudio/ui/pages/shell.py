"""Shell: stiffness, deflection and ply failure of laminated surfaces of any shape (flat-facet finite elements)."""
from __future__ import annotations

import html
import math
import os
import time

import numpy as np
from PySide6.QtWidgets import QCheckBox, QFileDialog, QGridLayout, QLabel, QWidget

from ... import project as prj
from ...core import shell as S
from ...core.failure import CRITERIA, MODE_LABEL
from ..common import (C, Combo, ComboSlider, Flow, Num, Page, PlotView, Row, Tiles, button, card, hbox, layout, note, scene,
                      tone_sf)

# key, label, unit, scale, signed, where ("node" / "elem"), per ply
SHELL_QTY = [("SF", "Safety factor (first ply; core: core shear)", "", 1.0, False, "elem", True),
             ("SFc", "Core shear SF (sandwich)", "", 1.0, False, "elem", False),
             ("umag", "Deflection |u|", "mm", 1.0, False, "node", False),
             ("un", "Deflection along the normal", "mm", 1.0, True, "node", False),
             ("ux", "Deflection ux", "mm", 1.0, True, "node", False),
             ("uy", "Deflection uy", "mm", 1.0, True, "node", False),
             ("uz", "Deflection uz", "mm", 1.0, True, "node", False),
             ("ex", "Strain εx (0° direction)", "µε", 1e6, True, "elem", True),
             ("ey", "Strain εy (90° direction)", "µε", 1e6, True, "elem", True),
             ("gxy", "Shear strain γxy", "µε", 1e6, True, "elem", True),
             ("s1", "Ply stress σ1 (fibre)", "MPa", 1.0, True, "elem", True),
             ("s2", "Ply stress σ2 (transverse)", "MPa", 1.0, True, "elem", True),
             ("t12", "Ply stress τ12 (in-plane shear)", "MPa", 1.0, True, "elem", True),
             ("tau", "Transverse shear stress τ (incl. core)", "MPa", 1.0, False, "elem", True),
             ("Q", "Transverse shear force |Q|", "N/mm", 1.0, False, "elem", False)]
_Q = {q[0]: q for q in SHELL_QTY}
_PLYKEY = {"SF": "SF_ply", "ex": "ex_ply", "ey": "ey_ply", "gxy": "gxy_ply", "s1": "s1", "s2": "s2", "t12": "t12", "tau": "tau"}
_SUP = [("free", "Free")] + S.SUPPORTS
_DIRS = [("surf", "Along the surface length (x of the shape)"), ("X", "Global X"), ("Y", "Global Y"), ("Z", "Global Z")]
_VEC = {"X": (1.0, 0.0, 0.0), "Y": (0.0, 1.0, 0.0), "Z": (0.0, 0.0, 1.0)}
# which inputs each parametric shape uses
_SHAPE_FIELDS = {"flat": ("len", "wid"), "cyl": ("len", "R", "arc"), "cone": ("len", "R", "R2", "arc"), "dome": ("len", "wid", "R", "Ry")}


def _show(w, on):
    (w.parentWidget() or w).setVisible(on)


class ShellPage(Page):
    title = "Shell — stiffness & deflection of curved surfaces (WIP)"
    wiki = "6-08-shell"

    def build(self):
        self._sup_state = {"End x = 0": "pinned", "End x = L": "pinned", "Edge x = 0": "pinned", "Edge x = L": "pinned"}
        self._mesh_cache = None
        self._mesh_path = None
        # ---------------------------------------------------------------- geometry
        self.source = Combo([("param", "Parametric surface"), ("mesh", "Imported mesh (STL, OBJ, .inp, .msh)")], "param")
        self.shape = Combo(S.SURFACES, "cyl")
        self.etype = Combo([("quad", "Quads"), ("tri", "Triangles")], "quad")
        f = Flow(8)
        f.add("Shape", self.shape)
        self.len = f.add("Length (x)", Num(500), "mm")
        self.wid = f.add("Width (y)", Num(400), "mm")
        self.R = f.add("Radius R", Num(400), "mm")
        self.R2 = f.add("End radius (x = L)", Num(250), "mm")
        self.arc = f.add("Arc angle (360 = closed)", Num(60), "°")
        self.Ry = f.add("Radius across (y; 0 = straight)", Num(0), "mm")
        self.size = f.add("Element size", Num(15), "mm")
        f.add("Elements", self.etype)
        self.pflow = f
        self.imp = button("Import mesh…", self._import)
        self.scale = Num(1.0, tip="Multiply the coordinates, e.g. 1000 for a file in metres")
        self.subdiv = Combo([("0", "No"), ("1", "Each element → 4"), ("2", "→ 16"), ("3", "→ 64")], "0")
        self.flip = QCheckBox("Flip normals (ply 1 on the other side)")
        self.minfo = note("No mesh imported yet.")
        self.minfo.setWordWrap(True)
        mf = Flow(8)
        mf.add("", self.imp)
        mf.add("Scale", self.scale)
        mf.add("Subdivide", self.subdiv)
        mf.add("", self.flip)
        self.mflow = mf
        for w in (self.source, self.shape, self.etype, self.subdiv):
            w.picked.connect(lambda _v: self._geom_changed())
        for w in (self.len, self.wid, self.R, self.R2, self.arc, self.Ry, self.size, self.scale):
            w.value.connect(lambda _v: self._geom_changed())
        self.flip.toggled.connect(lambda _v: self._geom_changed())
        self.add(card("Geometry (mm)", Row(self.source), self.pflow, self.mflow, self.minfo,
                      note("Parametric shapes: x along the length; the cylinder and cone axis is x with θ = 0 at the top (+z); "
                           "the doubly curved panel has its apex at the centre (opposite signs of R and Ry make a saddle). "
                           "Imported meshes: triangles and quads of a surface (mid-surface of the laminate), in mm. "
                           "CAD tessellations (STL) often have long thin triangles — remesh them evenly (e.g. Gmsh or FreeCAD) "
                           "for good results.")))
        # ---------------------------------------------------------------- laminate
        self.kind = Combo([("sw", "Sandwich panel"), ("lam", "Solid laminate")], "sw")
        self.lam = Combo(width=280)
        self.crit = Combo(CRITERIA, "tsaiWu")
        self.dir = Combo(_DIRS, "surf")
        lf = Flow(6)
        lf.add("Section", self.kind)
        lf.add("Sandwich panel / laminate", self.lam)
        lf.add("Criterion", self.crit)
        lf.add("0° ply direction", self.dir)
        for w in (self.kind, self.lam, self.crit, self.dir):
            w.picked.connect(lambda _v: self.schedule())
        self.add(card("Section & ply directions", lf,
                      note("Sandwich panels come from the <i>Sandwich panels</i> page: top face, core and bottom face stacked; "
                           "the top face (ply 1) lies on the side the element normals point to (outward on the parametric "
                           "shapes). The core's transverse shear is included in the stiffness, and its shear stress is checked "
                           "against FsL / FsW along and across the ribbon (ribbon L along the 0° direction, or 90° if the "
                           "sandwich sets ribbon = y). The 0° direction is projected onto each element; tick “Normals & 0° "
                           "directions” below to check both. Laminates with a core layer work the same way.")))
        # ---------------------------------------------------------------- supports
        self.sup_box = QWidget()
        self.sup_grid = QGridLayout(self.sup_box)
        self.sup_grid.setContentsMargins(0, 0, 0, 0)
        self.sup_grid.setHorizontalSpacing(14)
        self._sup_rows = {}
        self.boxes = []
        bf = Flow(8)
        for i, (kind, ax, lo, hi) in enumerate([("off", "X", 0, 0), ("off", "Y", 0, 0)]):
            cond = bf.add(f"Region {i + 1}", Combo([("off", "Off")] + S.SUPPORTS, kind))
            axis = bf.add("where", Combo([("X", "X between"), ("Y", "Y between"), ("Z", "Z between")], ax))
            a = bf.add("from", Num(lo), "mm")
            b = bf.add("to", Num(hi), "mm")
            cond.picked.connect(lambda _v: self.schedule()); axis.picked.connect(lambda _v: self.schedule())
            a.value.connect(lambda _v: self.schedule()); b.value.connect(lambda _v: self.schedule())
            self.boxes.append((cond, axis, a, b))
        self.add(card("Supports", self.sup_box, bf,
                      note("Edges of the shape, or regions of nodes by coordinate (both apply). Pinned holds the "
                           "translations only (a hinge); “Fix uz only” is a roller support in z. The structure must be held "
                           "against all rigid-body motion.")))
        # ---------------------------------------------------------------- loads
        lo = Flow(8)
        self.p = lo.add("Pressure p (+ along the normal)", Num(0.0), "MPa")
        self.Fx = lo.add("Force Fx", Num(0.0), "N")
        self.Fy = lo.add("Fy", Num(0.0), "N")
        self.Fz = lo.add("Fz", Num(-1000.0), "N")
        self.at = lo.add("Force at", Combo([("centre", "Centre of the surface"), ("point", "Node nearest to (x, y, z)")], "centre"))
        self.ax = lo.add("x", Num(0.0), "mm")
        self.ay = lo.add("y", Num(0.0), "mm")
        self.az = lo.add("z", Num(0.0), "mm")
        self.pad = lo.add("Load pad radius (0 = one node)", Num(20.0), "mm")
        self.dT = lo.add("ΔT", Num(0.0), "K")
        for w in (self.p, self.Fx, self.Fy, self.Fz, self.ax, self.ay, self.az, self.pad, self.dT):
            w.value.connect(lambda _v: self.schedule())
        self.at.picked.connect(lambda _v: self.schedule())
        self.add(card("Loads", lo, note("The force is shared by the nodes within the pad radius (by their area). "
                                         "Stiffness = |F| / deflection of the pad along F (without the ΔT part).")))
        self.warn = note("")
        self.warn.setWordWrap(True)
        self.add(self.warn)
        self.tiles = Tiles(6)
        self.add(self.tiles)
        # ---------------------------------------------------------------- results
        self.view = Combo([("3d", "3D"), ("2d", "Unfolded 2D (parametric shapes)")], "3d")
        self.qty = Combo([(q[0], q[1]) for q in SHELL_QTY], "SF", width=250)
        self.ply = Combo([], None, width=230)
        self.deform = QCheckBox("Deformed shape")
        self.deform.setChecked(True)
        self.mesh_lines = QCheckBox("Mesh lines")
        self.mesh_lines.setChecked(True)
        self.axes = QCheckBox("Normals && 0° directions")
        for w in (self.view, self.qty, self.ply):
            w.picked.connect(lambda _v: self._field_view())
        for w in (self.deform, self.mesh_lines, self.axes):
            w.toggled.connect(lambda _v: self._field_view())
        self.plot = PlotView(560)
        self.fnote = note("")
        self.fnote.setWordWrap(True)
        self.ply_slider = ComboSlider(self.ply, "Ply", short=lambda _i, lbl: "All" if lbl.startswith("All") else
                                      lbl.split(" ")[1].rstrip(":") + "\n" + lbl.split(" ")[2])
        self.add(card("Results", Row(self.view, self.qty, self.ply, self.deform, self.mesh_lines, self.axes),
                      hbox(self.plot, self.ply_slider, stretches=[1, 0]), self.fnote))
        self._show_fields()

    # ------------------------------------------------------------------ geometry
    def _show_fields(self):
        param = self.source.id() == "param"
        self.pflow.setVisible(param)
        self.mflow.setVisible(not param)
        self.minfo.setVisible(not param)
        use = _SHAPE_FIELDS[self.shape.id()]
        for k in ("len", "wid", "R", "R2", "arc", "Ry"):
            _show(getattr(self, k), k in use)
        if not param and self.dir.id() == "surf":
            self.dir.set("X")
        self.dir.model().item(0).setEnabled(param)

    def _geom_changed(self):
        self._show_fields()
        self._mesh_cache = None
        self.schedule()

    def _import(self):
        path, _ = QFileDialog.getOpenFileName(self, "Surface mesh", "", S.MESH_FILTER)
        if not path:
            return
        self._mesh_path = path
        self.source.set("mesh")
        self._geom_changed()

    def _mesh(self) -> S.Mesh:
        if self._mesh_cache is not None:
            return self._mesh_cache
        if self.source.id() == "param":
            m = S.surface_mesh(self.shape.id(), self.len.get(), self.wid.get(), self.R.get(), self.R2.get(), self.arc.get(),
                               self.Ry.get(), self.size.get(), tri=self.etype.id() == "tri")
        else:
            if not self._mesh_path:
                raise ValueError("Import a mesh first (button “Import mesh…”), or pick “Parametric surface”.")
            m = S.read_mesh(self._mesh_path, self.scale.get(), int(self.subdiv.id()))
            if self.flip.isChecked():
                m = S.flip_normals(m)
            lo, hi = m.nodes.min(0), m.nodes.max(0)
            self.minfo.setText(f"{os.path.basename(self._mesh_path)}: {len(m.nodes)} nodes, {len(m.elems)} elements "
                               f"({int(m.tri.sum())} triangles, {int((~m.tri).sum())} quads)"
                               + (f", {m.flipped} re-oriented to agree with their neighbours" if m.flipped else "")
                               + f". Extent X {lo[0]:.4g} … {hi[0]:.4g}, Y {lo[1]:.4g} … {hi[1]:.4g}, Z {lo[2]:.4g} … {hi[2]:.4g} mm.")
        if self.flip.isChecked() and self.source.id() == "param":
            m = S.flip_normals(m)
        self._mesh_cache = m
        return m

    # ------------------------------------------------------------------ supports
    def _sync_supports(self, m: S.Mesh):
        names = list(m.groups)
        if list(self._sup_rows) == names:
            return
        while self.sup_grid.count():
            w = self.sup_grid.takeAt(0).widget()
            if w:
                w.deleteLater()
        self._sup_rows = {}
        for i, nm in enumerate(names):
            lab = QLabel(nm)
            cb = Combo(_SUP, self._sup_state.get(nm, "free"))
            cb.picked.connect(lambda v, nm=nm: (self._sup_state.__setitem__(nm, v), self.schedule()))
            self.sup_grid.addWidget(lab, 0, i)
            self.sup_grid.addWidget(cb, 1, i)
            self._sup_rows[nm] = cb
        self.sup_grid.setColumnStretch(len(names), 1)

    def _supports(self, m: S.Mesh):
        out = [(m.groups[nm], cb.id()) for nm, cb in self._sup_rows.items() if cb.id() != "free"]
        for cond, axis, a, b in self.boxes:
            if cond.id() == "off":
                continue
            c = m.nodes[:, "XYZ".index(axis.id())]
            lo, hi = sorted((a.get(), b.get()))
            span = float(np.ptp(m.nodes, axis=0).max()) or 1.0
            sel = np.where((c >= lo - 1e-6 * span) & (c <= hi + 1e-6 * span))[0]
            if not len(sel):
                raise ValueError(f"Support region: no nodes with {axis.id()} between {lo:g} and {hi:g} mm")
            out.append((sel, cond.id()))
        return out

    # ------------------------------------------------------------------ solve
    def refresh(self):
        p = self.store.p
        sw = self.kind.id() == "sw"
        items = self.sw_items() if sw else self.lam_items()
        if not items:
            raise ValueError("No sandwich panels defined yet: add one on the Sandwich panels page, or pick “Solid laminate”."
                             if sw else "No laminates defined yet.")
        ids = [k for k, _l in items]
        self.lam.sync(items, self.lam.id() if self.lam.id() in ids else (None if sw else p.get("activeLaminate")))
        L = prj.sandwich(p, self.lam.id())[1].full if sw else prj.laminate(p, self.lam.id())
        t0 = time.perf_counter()
        m = self._mesh()
        self._sync_supports(m)
        F = (self.Fx.get(), self.Fy.get(), self.Fz.get())
        if self.at.id() == "centre":
            at = m.centre
        else:
            at = int(np.argmin(np.linalg.norm(m.nodes - np.array([self.ax.get(), self.ay.get(), self.az.get()]), axis=1)))
        loads = S.ShellLoads(p=self.p.get(), F=F, at=at, pad=self.pad.get(), dT=self.dT.get())
        ref = None if self.dir.id() == "surf" else _VEC[self.dir.id()]
        self.m, self.L, self.loads = m, L, loads
        self.r = None
        r = S.solve_shell(m, L, self._supports(m), loads, ref=ref, crit=self.crit.id())
        self.r = r
        dt = time.perf_counter() - t0
        st = r["stiff"]
        sf = float(np.nanmin(r["SF"])) if np.isfinite(r["SF"]).any() else math.inf
        j = int(np.nanargmin(np.where(np.isfinite(r["SF"]), r["SF"], np.inf))) if math.isfinite(sf) else None
        cores = [pl.index for pl in L.plies if pl.lam.is_core]
        tiles = [("Deflection at the load", abs(st["defl"]) if st else "—", "mm" if st else ""),
                 ("Stiffness |F| / δ", st["k"] if st and math.isfinite(st["k"]) else "—", "N/mm" if st else ""),
                 ("Max |u|", r["umax"], "mm"),
                 ("Min ply SF", sf if math.isfinite(sf) else "no load", "", tone_sf(sf) if math.isfinite(sf) else None),
                 ("Governing ply", int(r["gov"][j]) + 1 if j is not None else "—"),
                 ("Mode", MODE_LABEL.get(r["mode"][j], r["mode"][j]) if j is not None else "—")]
        if cores:
            sfc = float(np.min(r["SF_core"]))
            tiles.append(("Core shear SF", sfc if math.isfinite(sfc) else "—", "", tone_sf(sfc) if math.isfinite(sfc) else None))
            tiles.append(("Max core shear τ", float(np.max(r["tau"][cores])), "MPa"))
        tiles += [("Mass", r["mass"], "kg"), ("Area", r["area"] / 1e6, "m²"),
                  ("Elements · nodes", f"{r['n_elems']} · {r['n_nodes']}"), ("Solve time", dt, "s")]
        self.tiles.set(tiles)
        self.warn.setText("" if not r["warnings"] else
                          f"<span style='color:{C['bad']}'>⚠ " + html.escape(" · ".join(r["warnings"])) + "</span>")
        self._sync_ply()
        self._field_view()

    # ------------------------------------------------------------------ plotting
    def _sync_ply(self):
        if not getattr(self, "L", None):
            return
        key = self.qty.id()
        r = getattr(self, "r", None)

        def with_core(pl):  # core rows: shear stress always; SF only where the core has shear strengths
            return key == "tau" or (key == "SF" and r is not None and not np.isnan(r["SF_ply"][pl.index]).all())
        items = [(str(pl.index), f"Ply {pl.index + 1}: {'core' if pl.lam.is_core else f'{pl.angle:g}°'} {pl.lam.name[:18]}")
                 for pl in self.L.plies if not pl.lam.is_core or with_core(pl)]
        items = [("all", "All plies (governing / largest)")] + items
        cur = self.ply.id()
        self.ply.sync(items, cur if cur in [k for k, _l in items] else "all")
        self.ply.setEnabled(_Q[key][6])

    def _values(self, key):
        """Values of the quantity in display units: per node (n) or per element (m)."""
        r = self.r
        _k, _l, _u, sc, _sg, where, per_ply = _Q[key]
        if where == "node":
            v = {"umag": r["umag"], "un": r["un"], "ux": r["u"][:, 0], "uy": r["u"][:, 1], "uz": r["u"][:, 2]}[key]
            return np.asarray(v) * sc
        if key == "Q":
            return r["Qmag"] * sc
        if key == "SFc":
            return np.minimum(r["SF_core"], 10.0)
        ply = None if self.ply.id() in (None, "all") else int(self.ply.id())
        arr = np.asarray(r[_PLYKEY[key]])
        if ply is not None:
            v = arr[ply]
        elif key == "SF":
            v = r["SF"]
        elif key in ("ex", "ey", "gxy"):
            v = r["eps"][:, ("ex", "ey", "gxy").index(key)]  # mid-surface
        else:
            rows = [pl.index for pl in self.L.plies if key == "tau" or not pl.lam.is_core]
            g = arr[rows]
            v = np.take_along_axis(g, np.nanargmax(np.abs(g), axis=0)[None, :], axis=0)[0]
        v = np.asarray(v, float) * sc
        return np.minimum(v, 10.0) if key == "SF" else v

    def _colours(self, key, V):
        _k, _l, unit, sc, signed, _w, per_ply = _Q[key]
        if key in ("SF", "SFc"):
            all_sf = np.asarray(self.r["SF" if key == "SF" else "SF_core"], float)
            hi = float(min(10.0, max(3.0, np.nanmax(np.where(np.isfinite(all_sf), all_sf, 10.0)))))
            a1, a15 = 1 / hi, 1.5 / hi
            return dict(colorscale=[[0, "#d73027"], [a1, "#f46d43"], [a1, "#fdae61"], [a15, "#fee08b"], [a15, "#d9ef8b"], [1, "#1a7a40"]],
                        cmin=0, cmax=hi)
        if signed:
            m = float(np.nanmax(np.abs(V))) if np.isfinite(V).any() else 1.0
            if per_ply:  # one scale for all plies so the colours compare while sliding through them
                rows = [pl.index for pl in self.L.plies if not pl.lam.is_core]
                m = max(m, float(np.nanmax(np.abs(np.asarray(self.r[_PLYKEY[key]])[rows]))) * sc)
            m = m or 1.0
            return dict(colorscale="RdBu", cmin=-m, cmax=m)
        top = float(np.nanmax(V)) if np.isfinite(V).any() else 1.0
        if per_ply and key == "tau":
            top = max(top, float(np.nanmax(self.r["tau"])))
        return dict(colorscale="Viridis", cmin=0, cmax=top or 1.0)

    def _title(self, key):
        _k, label, unit, *_r = _Q[key]
        which = ""
        if _Q[key][6]:
            which = (" — ply " + str(int(self.ply.id()) + 1)) if self.ply.id() not in (None, "all") else \
                (" — all plies, " + {"SF": "lowest", "ex": "mid-surface", "ey": "mid-surface", "gxy": "mid-surface"}.get(key, "largest |value|"))
        return label + (f" [{unit}]" if unit else "") + which

    def _field_view(self):
        if not getattr(self, "r", None):
            return
        self._sync_ply()  # the ply list depends on the quantity (cores for τ and core SF)
        key = self.qty.id()
        m, r = self.m, self.r
        V = self._values(key)
        cs = self._colours(key, V)
        unit = _Q[key][2]
        cbar = dict(title=dict(text=unit or "SF"), thickness=12)
        param = m.cell is not None
        self.view.model().item(1).setEnabled(param)
        if self.view.id() == "2d" and not param:
            self.view.set("3d")
        self.deform.setEnabled(self.view.id() == "3d")
        notes = []
        if self.view.id() == "2d":
            fig = self._fig_2d(key, V, cs, cbar)
        else:
            fig, k = self._fig_3d(key, V, cs, cbar)
            if self.deform.isChecked() and r["umax"] > 0:
                notes.append(f"Deformed shape drawn {'true to scale' if k == 1 else f'{k:.3g}× enlarged'} (max |u| = {r['umax']:.3g} mm).")
            notes.append("Grey dots: supported nodes; yellow arrow: the force (at the load pad)."
                         + (" Blue: element normals (ply 1 side); magenta: 0° ply direction." if self.axes.isChecked() else ""))
        if _Q[key][5] == "elem":
            notes.append("Element values at the element centres; stresses and strains at mid-ply, in the ply / laminate axes of each element.")
        self.plot.show_fig(fig)
        self.fnote.setText(" ".join(notes))

    def _tris(self):
        e = self.m.elems
        q = e[:, 3] >= 0
        t = np.concatenate([e[:, :3], e[q][:, [0, 2, 3]]])
        owner = np.concatenate([np.arange(len(e)), np.where(q)[0]])
        return t, owner

    def _fig_3d(self, key, V, cs, cbar):
        m, r = self.m, self.r
        X = m.nodes.copy()
        span = float(np.ptp(X, axis=0).max()) or 1.0
        k = 1.0
        if self.deform.isChecked() and r["umax"] > 0:
            k = max(1.0, 0.08 * span / r["umax"])
            X = X + k * r["u"][:, :3]
        t, owner = self._tris()
        label, unit = _Q[key][1], _Q[key][2]
        mesh = dict(type="mesh3d", x=X[:, 0].tolist(), y=X[:, 1].tolist(), z=X[:, 2].tolist(),
                    i=t[:, 0].tolist(), j=t[:, 1].tolist(), k=t[:, 2].tolist(), colorbar=cbar, flatshading=True,
                    lighting=dict(ambient=0.75, diffuse=0.35, specular=0.05), **cs)
        if _Q[key][5] == "node":
            mesh.update(intensity=np.nan_to_num(V).tolist(), intensitymode="vertex",
                        hovertemplate=f"{label}: %{{intensity:.4g}} {unit}<extra></extra>")
        else:
            mesh.update(intensity=np.nan_to_num(V[owner], nan=0.0).tolist(), intensitymode="cell",
                        hovertemplate=f"{label}: %{{intensity:.4g}} {unit}<extra></extra>")
        data = [mesh]
        if self.mesh_lines.isChecked() and len(m.elems) <= 12000:
            seg = set()
            for e in m.elems:
                n = [a for a in e if a >= 0]
                for a, b in zip(n, n[1:] + n[:1]):
                    seg.add((min(a, b), max(a, b)))
            P = np.full((3 * len(seg), 3), np.nan)
            sg = np.array(sorted(seg))
            P[0::3], P[1::3] = X[sg[:, 0]], X[sg[:, 1]]
            data.append(dict(type="scatter3d", mode="lines", x=P[:, 0].tolist(), y=P[:, 1].tolist(), z=P[:, 2].tolist(),
                             line=dict(color="rgba(20,20,20,0.35)", width=1), hoverinfo="skip"))
        fx = r["fixed_nodes"]
        if len(fx):
            data.append(dict(type="scatter3d", mode="markers", x=X[fx, 0].tolist(), y=X[fx, 1].tolist(), z=X[fx, 2].tolist(),
                             marker=dict(size=2.5, color=C["muted"]), hoverinfo="skip"))
        st = r["stiff"]
        if st is not None:
            Fv = np.asarray(self.loads.F, float)
            P = X[st["nodes"]]
            c = P.mean(0)
            d = Fv / np.linalg.norm(Fv)
            tail = c - d * 0.15 * span
            data.append(dict(type="scatter3d", mode="lines", x=[tail[0], c[0]], y=[tail[1], c[1]], z=[tail[2], c[2]],
                             line=dict(color="#ffd166", width=6), hoverinfo="skip"))
            data.append(dict(type="cone", x=[c[0]], y=[c[1]], z=[c[2]], u=[d[0]], v=[d[1]], w=[d[2]], anchor="tip",
                             sizemode="absolute", sizeref=0.04 * span, showscale=False, colorscale=[[0, "#ffd166"], [1, "#ffd166"]],
                             hovertemplate=f"F = {np.linalg.norm(Fv):.4g} N<extra></extra>"))
            if len(P) > 1:
                data.append(dict(type="scatter3d", mode="markers", x=P[:, 0].tolist(), y=P[:, 1].tolist(), z=P[:, 2].tolist(),
                                 marker=dict(size=2.5, color="#ffd166"), hoverinfo="skip"))
        if self.axes.isChecked():
            Xc = np.array([m.nodes[[a for a in e if a >= 0]].mean(0) for e in m.elems])
            step = max(1, len(Xc) // 250)
            s = slice(None, None, step)
            ln = 0.04 * span
            for vec, col, name in ((r["normal"], "#4cc9f0", "normal (ply 1 side)"), (r["axis0"], "#f72585", "0° direction")):
                P0 = Xc[s]
                P1 = P0 + ln * vec[s]
                P = np.full((3 * len(P0), 3), np.nan)
                P[0::3], P[1::3] = P0, P1
                data.append(dict(type="scatter3d", mode="lines", x=P[:, 0].tolist(), y=P[:, 1].tolist(), z=P[:, 2].tolist(),
                                 line=dict(color=col, width=4), name=name, hoverinfo="name"))
                data.append(dict(type="scatter3d", mode="markers", x=P1[:, 0].tolist(), y=P1[:, 1].tolist(), z=P1[:, 2].tolist(),
                                 marker=dict(size=2.5, color=col), name=name, hoverinfo="name"))
        lay = layout(None, legend=False, height=560)
        lay["scene"] = scene("X (mm)", "Y (mm)", "Z (mm)", aspect="data")
        lay["margin"] = dict(l=0, r=0, t=26, b=0)
        lay["title"] = dict(text=self._title(key), x=0.02, font=dict(size=12))
        return dict(data=data, layout=lay), k

    def _fig_2d(self, key, V, cs, cbar):
        m = self.m
        ni, nj = m.grid
        if _Q[key][5] == "node":  # node values → element mean
            Ve = np.array([np.mean(V[[a for a in e if a >= 0]]) for e in m.elems])
        else:
            Ve = V
        G = np.full((ni, nj), np.nan)
        I, J = m.cell[:, 0], m.cell[:, 1]
        if key == "SF":
            G2 = np.full((ni, nj), np.inf)
            np.minimum.at(G2, (I, J), np.nan_to_num(Ve, nan=np.inf))
            G = np.where(np.isfinite(G2), G2, np.nan)
        else:
            s = np.zeros((ni, nj)); n = np.zeros((ni, nj))
            np.add.at(s, (I, J), np.nan_to_num(Ve)); np.add.at(n, (I, J), 1)
            G = s / np.maximum(n, 1)
        label, unit = _Q[key][1], _Q[key][2]
        lay = layout(self._title(key), m.uv["u"], m.uv["v"], height=560, legend=False)
        hm = dict(colorscale=cs["colorscale"], zmin=cs["cmin"], zmax=cs["cmax"])
        fig = dict(data=[dict(type="heatmap", x=m.uv["uval"].tolist(), y=m.uv["vval"].tolist(), z=G.T.tolist(), colorbar=cbar,
                              hovertemplate=f"%{{x:.4g}} · %{{y:.4g}}<br>{label}: %{{z:.4g}} {unit}<extra></extra>", **hm)],
                   layout=lay)
        return fig
