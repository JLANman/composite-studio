"""Correlation with theory, shown at the bottom of the Test data page: measured vs theoretical stiffness, failure load and
energy absorption of all tested panels (3-point bend and perimeter shear), correlated through the total skin thickness, with
knock-downs per sandwich layup."""
from __future__ import annotations

import traceback

import numpy as np
from PySide6.QtCore import QTimer, Qt
from PySide6.QtWidgets import QVBoxLayout, QWidget

from .. import project as prj
from .. import testpanels as tp
from ..core import testdata as td
from .common import C, PALETTE, Combo, Flow, Num, PlotView, Row, Table, button, card, exportable, fmt, layout, note, tabs, vbox


# fixture inputs per test type (also shown on the test cards of the Test data page)
FIXTURE = {"3pb": [("L", "Support span L", "mm"), ("b", "Specimen width b", "mm"), ("pad", "Loading pad length", "mm")],
           "ps": [("dPunch", "Punch Ø", "mm"), ("dSupport", "Support hole Ø", "mm")]}


class CorrelationPanel(QWidget):
    """Correlation with theory, embedded at the bottom of the Test data page: measured vs theoretical stiffness, failure
    load and energy absorption of every tested panel (3-point bend and perimeter shear), the test/theory ratios fitted
    against the total skin thickness, and knock-downs per sandwich layup read from those fits (written to SES zones on request).
    It uses the host page's store and error label; it refreshes with the host and on its own controls."""

    def __init__(self, host):
        super().__init__()
        self.host = host
        self.store = host.store
        self._lay = QVBoxLayout(self)
        self._lay.setContentsMargins(0, 0, 0, 0)
        self._lay.setSpacing(10)
        self._t = QTimer(self, singleShot=True, interval=120)
        self._t.timeout.connect(self._do_refresh)
        self._loading = False
        self.build()

    @property
    def error(self):
        return self.host.error

    def add(self, w, stretch=0):
        self._lay.addWidget(w, stretch)
        return w

    def schedule(self):
        self._t.start()

    def _do_refresh(self):
        try:
            self.refresh()
        except Exception as e:
            traceback.print_exc()
            self.error.show_error(e)

    def _gs(self, sid):
        return prj.sandwich(self.store.p, sid)

    # ---------------- build
    def build(self):
        self.su = {}
        boxes = []
        fixture = FIXTURE
        for typ, lbl in tp.PANEL_TESTS.items():
            f = Flow(4)
            w = {k: f.add(l, Num(0), u) for k, l, u in fixture[typ]}
            w["kMethod"] = f.add("Stiffness from", Combo([("gradient", "Max. two-point gradient"), ("fit", "Linear fit in a load window")], "gradient"))
            w["nPoints"] = f.add("Points picked", Num(300, 70))
            w["minDx"] = f.add("Min. spacing", Num(1.0, 70), "mm")
            w["gradR2"] = f.add("Linear: min. R²", Num(0.995, 70))
            w["wlo"] = f.add("Fit window from", Num(10, 70), "% of peak")
            w["whi"] = f.add("Fit window to", Num(40, 70), "% of peak")
            w["drop"] = f.add("First-failure load drop", Num(15, 70), "%")
            for k, x in w.items():
                (x.picked if k == "kMethod" else x.value).connect(lambda _v, t=typ: self._save_setup(t))
            self.su[typ] = w
            boxes += [note(f"<b>{lbl}</b>"), f]
        self.fit = Combo(list(td.FIT_KINDS.items()), "linear", width=240)
        self.fit.picked.connect(self._save_fit)
        self.add(card("Test set-up — default for all panels (a panel can have its own fixture sizes on its test card)", *boxes,
                      Row(note("Fit of test / theory through the total skin thickness"), self.fit),
                      note("3PB theory: δ = PL³/48D + PL/4U, failure = lowest of face strength, core shear, wrinkling, dimpling, crimping and "
                           "indentation under the pad. Perimeter shear theory: P = π·D_punch·t·τ_punch of the loaded (outer) skin; its stiffness is "
                           "indicative only. Each panel always uses its own layup.")))
        self._load_setup()
        # all tested panels
        self.table = Table()
        self.table.itemChanged.connect(self._toggled)
        self.table.cellDoubleClicked.connect(lambda r, _c: self._open_panel(r))
        self.add(card("All tested panels — measured vs theory",
                      Row(button("Export table CSV…", self.export), button("Show selected panel above", lambda: self._open_panel(self.table.currentRow()))),
                      self.table,
                      note("Every panel with a curve, both tests. Stiffness k; failure load = max. load (3PB) or 1st peak, loaded skin (perimeter shear); "
                           "energy absorption = area under the toe-corrected curve up to that load. t outer / t inner = top / bottom skin of the "
                           "panel's layup, t skins = both together. Untick a test to leave it out of the fits (it stays in the table and is drawn "
                           "as an open grey marker). Double-click a row to show the panel.")))
        # charts
        self.ratio_plot = PlotView(860)
        self.value_plot = PlotView(860)
        self.add(card("Correlation through skin thickness",
                      tabs((vbox(self.ratio_plot), "Test / theory vs skin thickness"),
                           (vbox(self.value_plot), "Measured and theory vs skin thickness"))))
        # knock-downs
        self.fit_table = Table()
        self.kd_table = Table()
        self.kd_note = note("")
        self.kd_note.setWordWrap(True)
        self.add(card("Knock-downs per sandwich layup",
                      self.fit_table,
                      note("Each sandwich layup of the Sandwich panels page gets knock-downs read from the fits at its total skin thickness: 3PB "
                           "stiffness → kd stiffness, 3PB failure load → kd strength, perimeter shear failure load → kd perimeter. Only the layups "
                           "and the test panels are used; nothing is read from the SES zones. The energy fits are for information. "
                           "Outside the tested thickness range the value at the nearest tested thickness is used (marked *)."),
                      self.kd_table,
                      Row(button("Write knock-downs to the SES zones using these layups", self.apply_kd, primary=True)), self.kd_note))

    # ---------------- set-up
    def _load_setup(self):
        c = tp.corr_settings(self.store.p)
        self._loading = True
        for typ, w in self.su.items():
            s = c["setup"][typ]
            for k, v in s["params"].items():
                if k in w:
                    w[k].set(v)
            w["kMethod"].set(td.stiffness_method(dict(s, type=typ)))
            w["nPoints"].set(s.get("nPoints", 300)); w["minDx"].set(s.get("minDx", 1.0)); w["gradR2"].set(s.get("gradR2", 0.995))
            w["wlo"].set(s.get("window", [0.1, 0.4])[0] * 100); w["whi"].set(s.get("window", [0.1, 0.4])[1] * 100)
            w["drop"].set(s.get("drop", 0.15) * 100)
            self._method_vis(typ)
        self.fit.set(c.get("fit", "linear"))
        self._loading = False

    def _method_vis(self, typ):
        w = self.su[typ]
        g = w["kMethod"].id() == "gradient"
        for k in ("nPoints", "minDx", "gradR2"):
            w[k].parentWidget().setVisible(g)
        for k in ("wlo", "whi"):
            w[k].parentWidget().setVisible(not g)

    def _save_setup(self, typ):
        if self._loading:
            return
        self._method_vis(typ)
        w = self.su[typ]
        s = tp.corr_settings(self.store.p)["setup"][typ]
        s["params"].update({k: w[k].get() for k in s["params"] if k in w})
        s["kMethod"] = w["kMethod"].id()
        s["nPoints"] = max(int(w["nPoints"].get()), 2)
        s["minDx"] = w["minDx"].get()
        s["gradR2"] = min(max(w["gradR2"].get(), 0.0), 1.0)
        s["window"] = [w["wlo"].get() / 100, w["whi"].get() / 100]
        s["drop"] = w["drop"].get() / 100
        self.store.touch(self)

    def _save_fit(self, v):
        if not self._loading:
            tp.corr_settings(self.store.p)["fit"] = v
            self.store.touch(self)

    # ---------------- table actions
    def _toggled(self, it):
        if getattr(self, "_filling", False) or it.column() != 0:
            return
        r = it.row()
        if 0 <= r < len(self.rows):
            row = self.rows[r]
            tp.set_excluded(self.store.p, row["panel"], row["test"], it.checkState() != Qt.Checked)
            self.store.touch(self)

    def _open_panel(self, r):
        if 0 <= r < len(getattr(self, "rows", [])):
            self.host.open_arg(self.rows[r]["panel"])
            self.host.verticalScrollBar().setValue(0)  # the panel details are at the top of the page

    def export(self):
        if getattr(self, "table_rows", None):
            exportable(self, "test-correlation.csv", [h.replace("\n", " ") for h in self.HEAD[1:]], [r[1:] for r in self.table_rows])

    def apply_kd(self):
        rows = getattr(self, "kd_rows", None) or []
        hit = tp.apply_knockdowns(self.store.p, rows)
        if not hit:
            self.kd_note.setText("Nothing applied: no fit yet, or no SES zone uses one of these layups.")
            return
        self.store.touch(self)
        self.kd_note.setText(f"Applied to the layups in the SES zones {', '.join(hit)}. See the kd columns on the SES zones page.")

    # ---------------- evaluation
    HEAD = ["Use", "Panel", "Layup", "Test", "t outer\nmm", "t inner\nmm", "t skins\nmm", "k test\nN/mm", "k theory\nN/mm", "k\ntest/th",
            "P test\nN", "P theory\nN", "P\ntest/th", "E test\nJ", "E theory\nJ", "E\ntest/th"]

    def refresh(self):
        p = self.store.p
        c = tp.corr_settings(p)
        if self.fit.id() != c.get("fit"):
            self._load_setup()
        names = {s["id"]: s["name"] for s in p["sandwiches"]}
        rows = tp.correlation_rows(p, self._gs)
        self.rows = rows
        fits = tp.thickness_fits(rows, c.get("fit", "linear"))
        self.fits = fits
        tone = lambda v: "ok" if 0.9 <= v <= 1.1 else ("warn" if 0.75 <= v <= 1.25 else "bad")
        rc = lambda v: (fmt(v, 3), tone(v)) if v is not None and np.isfinite(v) else "—"
        tr = []
        for r in rows:
            base = ["", r["name"] + ("  (synthetic)" if r["synthetic"] else ""), names.get(r["layup"], "?"), tp.PANEL_TESTS[r["test"]]]
            if "error" in r:
                tr.append(base + [(r["error"], "bad")] + [""] * 11)
                continue
            tr.append(base + [fmt(r["t_out"], 3), fmt(r["t_in"], 3), fmt(r["t_skin"], 3), fmt(r["k"]), fmt(r["th_k"]), rc(r["ratio_k"]),
                              fmt(r["P"]), fmt(r["th_P"]), rc(r["ratio_P"]), fmt(r["E"] / 1000, 3), fmt(r["th_E"] / 1000, 3), rc(r["ratio_E"])])
        self.table_rows = tr
        self._filling = True
        self.table.set_rows(tr, self.HEAD)
        from PySide6.QtWidgets import QTableWidgetItem
        for i, r in enumerate(rows):
            it = QTableWidgetItem()
            it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsUserCheckable)
            it.setCheckState(Qt.Unchecked if r["excluded"] else Qt.Checked)
            self.table.setItem(i, 0, it)
        self._filling = False
        self._plots(rows, fits, names)
        # fits and knock-downs
        ft = []
        for typ, key, kd in tp.CORR_QUANTITIES:
            f = fits[(typ, key)]
            lab = [tp.QTY_LABEL[key], tp.PANEL_TESTS[typ]]
            if f is None:
                ft.append(lab + ["no data", "", "", "0", "", "", f"kd {kd}" if kd else "—"])
                continue
            kind = td.FIT_KINDS[f["kind"]].split("  ")[0] + ("" if f["kind"] == f["requested"] else " (one thickness only)" if f["requested"] != "power" else " (fallback)")
            ft.append(lab + [kind, f["eq"], fmt(f["r2"], 3) if np.isfinite(f["r2"]) else "—", str(f["n"]), fmt(f["sd"], 3) if np.isfinite(f["sd"]) else "—",
                             f"{f['tmin']:.2f} – {f['tmax']:.2f}", f"kd {kd}" if kd else "—"])
        self.fit_table.set_rows(ft, ["Quantity", "Test", "Fit", "Equation (t = skins mm)", "R²", "n", "SD", "t tested mm", "Sets"])
        self.kd_rows = tp.layup_knockdowns(p, fits, self._gs)
        kt = []
        for r in self.kd_rows:
            cell = lambda k: ((fmt(r["kd"][k], 3) + (" *" if k in r["clamped"] else ""), "warn" if k in r["clamped"] else "") if k in r["kd"] else "—")
            kt.append([r["name"], fmt(r["t_out"], 3), fmt(r["t_in"], 3), fmt(r["t_skin"], 3), str(r["tests"]) if r["tests"] else "—",
                       cell("stiffness"), cell("strength"), cell("perimeter")])
        self.kd_table.set_rows(kt, ["Sandwich layup", "t outer mm", "t inner mm", "t skins mm", "Tests", "kd stiffness", "kd strength", "kd perimeter"])
        if not any(r["kd"] for r in self.kd_rows):
            self.kd_note.setText("No knock-downs yet: they need evaluated tests.")
        elif any(r["clamped"] for r in self.kd_rows):
            self.kd_note.setText("* layup outside the tested skin thickness range: the value at the nearest tested thickness is used.")
        else:
            self.kd_note.setText("")

    def _plots(self, rows, fits, names):
        ok = [r for r in rows if "error" not in r]
        lay_ids = [s["id"] for s in self.store.p["sandwiches"]]
        col = lambda lid: PALETTE[(lay_ids.index(lid) if lid in lay_ids else 0) % len(PALETTE)]
        ts = [r["t_skin"] for r in ok]
        lo, hi = (min(ts), max(ts)) if ts else (0.0, 1.0)
        pad = max((hi - lo) * 0.08, 0.05)
        xr = [lo - pad, hi + pad]
        units = {"ratio_k": ("k", 1.0, "N/mm"), "ratio_P": ("P", 1.0, "N"), "ratio_E": ("E", 1e-3, "J")}
        rd, vd, shown = [], [], set()
        cells = []
        for n, (typ, key, _kd) in enumerate(tp.CORR_QUANTITIES):
            # row = quantity, column = test
            row_i, col_i = ["ratio_k", "ratio_P", "ratio_E"].index(key), 0 if typ == "3pb" else 1
            ax = row_i * 2 + col_i + 1
            xa, ya = ("x", "y") if ax == 1 else (f"x{ax}", f"y{ax}")
            cells.append((ax, row_i, col_i, f"{tp.QTY_LABEL[key]} — {tp.PANEL_TESTS[typ]}", units[key]))
            sel = [r for r in ok if r["test"] == typ]
            for r in sel:
                lid = r["layup"]
                leg = lid not in shown and not r["excluded"]
                if leg:
                    shown.add(lid)
                mk = dict(size=10, color=col(lid)) if not r["excluded"] else dict(size=10, color="rgba(0,0,0,0)", line=dict(color="#888", width=1.5))
                hov = f"{r['name']}<br>{names.get(lid, '?')}<br>t skins %{{x:.2f}} mm<br>%{{y:.3g}}" + (" (excluded)" if r["excluded"] else "") + "<extra></extra>"
                rd.append(dict(type="scatter", x=[r["t_skin"]], y=[r[key]], mode="markers", marker=mk, name=names.get(lid, "?"), legendgroup=lid,
                               showlegend=leg, xaxis=xa, yaxis=ya, hovertemplate=hov))
                q, sc, _u = units[key]
                vd.append(dict(type="scatter", x=[r["t_skin"]], y=[r[q] * sc], mode="markers", marker=mk, name=names.get(lid, "?"), legendgroup=lid,
                               showlegend=leg, xaxis=xa, yaxis=ya, hovertemplate=f"{r['name']} test<br>%{{y:.4g}}<extra></extra>"))
                vd.append(dict(type="scatter", x=[r["t_skin"]], y=[r["th_" + q] * sc], mode="markers", marker=dict(size=9, symbol="x-thin", color="#ddd",
                               line=dict(width=2, color="#ddd")), name="theory", legendgroup="theory", showlegend=n == 0 and r is sel[0],
                               xaxis=xa, yaxis=ya, hovertemplate=f"{r['name']} theory<br>%{{y:.4g}}<extra></extra>"))
            f = fits[(typ, key)]
            if f is not None:
                xx = np.linspace(f["tmin"], f["tmax"], 30) if f["tmax"] > f["tmin"] else np.array(xr)
                rd.append(dict(type="scatter", x=xx.tolist(), y=np.asarray(f["f"](xx), float).tolist(), mode="lines", line=dict(color="white", width=2),
                               name=f["eq"], showlegend=False, xaxis=xa, yaxis=ya, hovertemplate=f["eq"] + "<extra></extra>"))
            rd.append(dict(type="scatter", x=xr, y=[1, 1], mode="lines", line=dict(color="#666", dash="dash", width=1), showlegend=False,
                           hoverinfo="skip", xaxis=xa, yaxis=ya))
        self.ratio_plot.show_fig(dict(data=rd, layout=self._grid(cells, xr, ratio=True, fits=fits)))
        self.value_plot.show_fig(dict(data=vd, layout=self._grid(cells, xr, ratio=False)))

    @staticmethod
    def _grid(cells, xr, ratio, fits=None):
        lay = layout(None, height=860, legend=True)
        rows_dom = [[0.72, 1.0], [0.38, 0.64], [0.04, 0.30]]
        cols_dom = [[0.0, 0.46], [0.54, 1.0]]
        axs = dict(gridcolor=C["border"], zerolinecolor="#3a4252", linecolor=C["border"])
        ann = []
        for ax, ri, ci, title, (q, _sc, unit) in cells:
            xk, yk = ("xaxis", "yaxis") if ax == 1 else (f"xaxis{ax}", f"yaxis{ax}")
            lay[xk] = dict(domain=cols_dom[ci], anchor=f"y{'' if ax == 1 else ax}", range=xr,
                           title=dict(text="total skin thickness t outer + t inner (mm)") if ri == 2 else None, **axs)
            lay[yk] = dict(domain=rows_dom[ri], anchor=f"x{'' if ax == 1 else ax}", title=dict(text="test / theory" if ratio else f"{q} ({unit})"),
                           rangemode="tozero", **axs)
            ann.append(dict(text=f"<b>{title}</b>", xref="paper", yref="paper", x=cols_dom[ci][0], y=rows_dom[ri][1] + 0.015, xanchor="left",
                            yanchor="bottom", showarrow=False, font=dict(size=12)))
        lay["annotations"] = ann
        lay["margin"] = dict(l=60, r=20, t=30, b=50)
        lay["legend"] = dict(orientation="h", y=-0.07, bgcolor="rgba(0,0,0,0)")
        return lay
