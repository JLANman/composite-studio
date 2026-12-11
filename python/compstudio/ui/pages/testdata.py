"""Test data: physical test panels (one sandwich layup each) with a 3-point bend and a perimeter shear test,
their raw load-displacement data, pictures, raw videos and other files. The correlation with theory (measured vs theory
through skin thickness, knock-downs) is the last section of the page."""
from __future__ import annotations

import os

import numpy as np
from PySide6.QtCore import Qt
from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QCheckBox, QFileDialog, QInputDialog, QLineEdit, QListWidget, QListWidgetItem, QMessageBox, QPlainTextEdit

from ... import project as prj
from ... import testpanels as tp
from ...core import testdata as td
from ..common import C, PALETTE, Combo, Flow, Num, Page, PlotView, Row, Table, button, card, exportable, fmt, hbox, layout, note, tabs, vbox
from ..media import MediaStrip, MediaViewer
from ..peak_chart import PeakChart
from ..correlation_panel import FIXTURE, CorrelationPanel
from ..import_dialog import ImportDialog


class TestDataPage(Page):
    title = "Test data — panels · raw data · pictures · videos"
    wiki = "8-07-test-data"

    def build(self):
        self._loading = False
        # ---------- panel list
        self.filter = Combo(width=220)
        self.filter.picked.connect(lambda _v: self._fill())
        self.list = QListWidget()
        self.list.setMinimumWidth(300)
        self.list.setMaximumWidth(360)
        self.list.setMinimumHeight(260)
        self.list.currentRowChanged.connect(lambda _i: self._load())
        left = vbox(Row(note("Layup"), self.filter), self.list,
                    Row(button("+ New panel", self.new_panel, primary=True), button("New panels from data files…", self.panels_from_files)),
                    Row(button("Duplicate", self.dup_panel), button("Combine with…", self.combine), button("Delete", self.del_panel, danger=True)),
                    Row(button("Export panel…", lambda: self.export_panels([self.cur()] if self.cur() else [])),
                        button("Export all panels…", lambda: self.export_panels(self.panels()))),
                    Row(button("Add synthetic example panels", self.example)))
        # ---------- panel details
        f = Flow(4)
        self.name = QLineEdit()
        self.name.setMinimumWidth(240)
        self.name.editingFinished.connect(self._save)
        f.add("Panel name", self.name)
        self.sw = f.add("Sandwich layup", Combo(width=300))
        self.sw.picked.connect(lambda _v: self._save())
        self.date = QLineEdit()
        self.date.setPlaceholderText("e.g. 2026-11-28")
        self.date.editingFinished.connect(self._save)
        f.add("Test date", self.date)
        self.notes = QPlainTextEdit()
        self.notes.setPlaceholderText("Manufacturing, cure, batch, fixture, failure description …")
        self.notes.setFixedHeight(60)
        self.notes.textChanged.connect(self._notes_changed)
        self.pmedia = MediaStrip(lambda: self.cur()["media"] if self.cur() else None, self._pp)
        self.pmedia.picked.connect(lambda m, path: self._show_media(m, path, None))
        self.pmedia.changed.connect(lambda: self.store.touch(self))
        detail = vbox(f, self.notes, note("Panel pictures and files (whole panel, layup, manufacturing):"), self.pmedia)
        self.add(hbox(card("Panels", left), card("Panel", detail), stretches=[0, 1]))
        # ---------- the two tests
        self.tw = {}
        cards = []
        for typ, lbl in tp.PANEL_TESTS.items():
            w = dict()
            w["status"] = note("")
            w["status"].setWordWrap(True)
            w["plot"] = PlotView(260)
            w["plot"].setFixedHeight(270)
            w["notes"] = QLineEdit()
            w["notes"].setPlaceholderText("Notes on this test (failure mode, observations) …")
            w["notes"].editingFinished.connect(lambda t=typ: self._save_test_notes(t))
            w["media"] = MediaStrip(lambda t=typ: self.cur()["tests"][t]["media"] if self.cur() else None, self._pp)
            w["media"].picked.connect(lambda m, path, t=typ: self._show_media(m, path, t))
            w["media"].changed.connect(lambda: self.store.touch(self))
            fx = Flow(4)
            w["fix"] = {k: fx.add(l, Num(0, 80), u) for k, l, u in FIXTURE[typ]}
            for k, x in w["fix"].items():
                x.value.connect(lambda v, t=typ, k=k: self._set_fixture(t, k, v))
            w["fixnote"] = note("")
            w["fixnote"].setWordWrap(True)
            fx.add("", button("Use set-up values", lambda t=typ: self._reset_fixture(t),
                              tip="Use the default fixture of the Test set-up at the bottom for this panel"))
            self.tw[typ] = w
            cards.append(card(lbl, note("Test fixture of <b>this panel</b> (e.g. its support span; the theory and the SES check of "
                                        "this panel use it):"), fx, w["fixnote"],
                              Row(button("Import raw data…", lambda t=typ: self.import_curve(t), primary=True),
                                       button("Re-select columns…", lambda t=typ: self.reselect(t))),
                              Row(button("Paste curve", lambda t=typ: self.paste(t)), button("Export CSV…", lambda t=typ: self.export_curve(t),
                                                                                                tip="Export this test's curve as CSV"),
                                  button("Clear curve", lambda t=typ: self.clear_curve(t), danger=True)),
                              w["status"], w["plot"], w["notes"], note("Pictures, raw videos and raw files of this test:"), w["media"]))
        self.add(hbox(*cards, stretches=[1, 1]))
        # ---------- viewer
        self.viewer = MediaViewer(440)
        self.add(card("Media viewer", self.viewer))
        # ---------- parsed points / max gradient (per panel test)
        self.gtest = Combo([("3pb", "3-point bend"), ("ps", "Perimeter shear")], "3pb")
        self.gtest.picked.connect(lambda _v: self._grad_view())
        self.gplot = PlotView(540)
        self.gnote = note("")
        self.gnote.setWordWrap(True)
        _d0tip = ("Per test of this panel: shift the exported displacement so it starts at 0 (for data sets that need it). "
                  "Off: 3-point bend exports the toe-corrected, perimeter shear the raw displacement.")
        self.g_d0 = QCheckBox("Displacement from 0 in exports")
        self.g_d0.setToolTip(_d0tip)
        self.g_d0.toggled.connect(lambda on: self._set_d0(self.gtest.id(), on))
        self.pk_d0 = QCheckBox("Displacement from 0 in export")
        self.pk_d0.setToolTip(_d0tip)
        self.pk_d0.toggled.connect(lambda on: self._set_d0("ps", on))
        self.add(card("Parsed points & max gradient",
                      Row(note("Test"), self.gtest, button("◀ panel", lambda: self._grad_step(-1)), button("panel ▶", lambda: self._grad_step(1))),
                      Row(button("Export this chart…", self.export_chart, primary=True), button("Export all charts…", self.export_all_charts),
                          button("Export picked points CSV…", self.export_points),
                          button("Export force + deflection TXT…", self.export_points_txt,
                                 tip="Two text files of the picked points: …_force.txt (kN) and …_deflection.txt (mm), one value per line"),
                          self.g_d0),
                      self.gnote, self.gplot,
                      note("The points picked from the recorded curve (default 300), the two points that give the highest positive gradient inside the "
                           "linear elastic region (before first failure, at least the minimum spacing apart, points between them on a line with R² ≥ the "
                           "limit), the linear segment and the resulting stiffness line. Point count, spacing and R² limit come from the "
                           "test set-up in Correlation with theory below. Exports are report-ready (light background, without "
                           "the theory line): PNG, SVG or PDF.")))
        # ---------- perimeter shear: parsed points with the 1st / 2nd peak marked by hand
        self.pk_which = Combo([("p1", "Marking: 1st peak (loaded skin)"), ("p2", "Marking: 2nd peak (second skin)")], "p1")
        self.pk_chart = PeakChart(470)
        self.pk_which.picked.connect(self.pk_chart.set_which)
        self.pk_chart.marked.connect(self._peak_marked)
        self.pk_info = note("")
        self.pk_info.setWordWrap(True)
        self.add(card("Perimeter shear — parsed points & peaks",
                      Row(self.pk_which, button("Clear marks (use automatic)", self.clear_peaks), button("◀ panel", lambda: self._peak_step(-1)),
                          button("panel ▶", lambda: self._peak_step(1))),
                      Row(button("Export this chart…", self.export_peak_chart, primary=True), button("Export all charts…", self.export_all_peak_charts),
                          button("Export parsed points CSV…", self.export_peak_points), self.pk_d0),
                      self.pk_info, self.pk_chart,
                      note("The raw curve is parsed into the set number of points (default 300) the same way as for the gradient, but every real "
                           "peak (local maximum standing out by ≥ 2 % of the maximum load) replaces its nearest pick, so the highest loads are never "
                           "missed. Open circles = real peaks; dashed = automatic 1st peak (last maximum before the first load drop) and 2nd peak "
                           "(highest load after it). Mark the peaks by hand to override them: the marked 1st peak is the shear strength used for the "
                           "panel's test/theory ratio and in Correlation with theory.")))
        # ---------- combined overview
        self.ov = Table()
        self.ov.cellDoubleClicked.connect(lambda r, _c: self._goto_row(r))
        self.lay = Table()
        self.both = PlotView(380)
        self.add(card("All panels — 3-point bend and perimeter shear combined",
                      tabs((vbox(self.ov, Row(button("Export table CSV", self.export), button("Collect media into the project folder…", self.collect)),
                                 note("Measured values and test/theory ratios of both tests of every panel. Each test uses the fixture and stiffness "
                                      "settings of the test set-up in Correlation with theory below "
                                      "and always the panel's own layup. Double-click a row to open the panel.")), "Per panel"),
                           (vbox(self.lay, note("Mean test/theory ratios per layup over all its panels (for information). The knock-downs for the SES zones come from "
                                                "the skin-thickness fits in Correlation with theory → Knock-downs.")), "Per layup"),
                           (vbox(self.both), "Selected panel: both curves"))))
        # ---------- correlation with theory (formerly the Test correlation page)
        self.corr = CorrelationPanel(self)
        self.add(card("Correlation with theory — 3-point bend · perimeter shear", self.corr), 1)

    def open_arg(self, panel_id):
        self.filter.set("*")
        self._fill(panel_id)

    # ---------------- helpers
    def _pp(self):
        return self.store.path

    def panels(self):
        return self.store.p.setdefault("panels", [])

    def _visible(self):
        f = self.filter.id()
        return [pn for pn in self.panels() if f in (None, "*") or pn.get("sandwich") == f]

    def cur(self):
        i = self.list.currentRow()
        v = self._visible()
        return v[i] if 0 <= i < len(v) else None

    def _label(self, pn):
        tick = lambda t: "✓" if tp.has_curve(pn, t) else "–"
        n = sum(1 for _ in tp.all_media({"panels": [pn]}))
        return f"{pn['name']}    3PB {tick('3pb')}  PS {tick('ps')}" + (f"   📎{n}" if n else "")

    def _fill(self, select_id=None):
        cur = self.cur()
        sel = select_id or (cur["id"] if cur else None)
        names = {s["id"]: s["name"] for s in self.store.p["sandwiches"]}
        self.filter.sync([("*", "All layups")] + [(k, v) for k, v in names.items()], self.filter.id() or "*")
        v = self._visible()
        self.list.blockSignals(True)
        self.list.clear()
        for pn in v:
            it = QListWidgetItem(self._label(pn))
            it.setToolTip(names.get(pn.get("sandwich"), "no layup"))
            self.list.addItem(it)
        idx = next((i for i, pn in enumerate(v) if pn["id"] == sel), 0 if v else -1)
        self.list.setCurrentRow(idx)
        self.list.blockSignals(False)
        self._load()

    def _load(self):
        pn = self.cur()
        self._loading = True
        on = pn is not None
        for w in (self.name, self.sw, self.date, self.notes):
            w.setEnabled(on)
        if on:
            self.name.setText(pn["name"])
            self.sw.sync(self.sw_items(), pn.get("sandwich"))
            self.date.setText(pn.get("date", ""))
            if self.notes.toPlainText() != pn.get("notes", ""):
                self.notes.setPlainText(pn.get("notes", ""))
            for typ, w in self.tw.items():
                w["notes"].setText(pn["tests"][typ].get("notes", ""))
        else:
            self.name.setText("")
            self.notes.setPlainText("")
        self._loading = False
        self._sync_fixture(force=True)
        self.pmedia.reload()
        for w in self.tw.values():
            w["media"].reload()
        self.viewer.show_none()
        self._tests_view()
        self._both_view()
        self._grad_view()
        self._peak_view()

    def _save(self):
        pn = self.cur()
        if self._loading or not pn:
            return
        pn["name"] = self.name.text().strip() or pn["name"]
        pn["sandwich"] = self.sw.id()
        pn["date"] = self.date.text().strip()
        it = self.list.currentItem()
        if it:
            it.setText(self._label(pn))
        self.store.touch(self)

    def _notes_changed(self):
        pn = self.cur()
        if not self._loading and pn is not None:
            pn["notes"] = self.notes.toPlainText()
            self.store.touch(self)

    def _save_test_notes(self, typ):
        pn = self.cur()
        if not self._loading and pn is not None:
            pn["tests"][typ]["notes"] = self.tw[typ]["notes"].text()
            self.store.touch(self)

    def _show_media(self, m, path, typ):
        pn = self.cur()
        curves = {k: pn["tests"][k].get("curve") for k in tp.PANEL_TESTS} if pn else {}
        # pictures of the panel and its tests can be put over a video; another file is linked to this test first
        images = [mm for _p, _k, mm in tp.all_media({"panels": [pn]}) if mm.get("kind") == "image"] if pn else []

        def add_image(path, pn=pn, typ=typ):
            mm = tp.new_media(path, kind="image", note="video overlay", project_path=self._pp())
            (pn["tests"][typ]["media"] if typ else pn["media"]).append(mm)
            for w in [self.pmedia] + [x["media"] for x in self.tw.values()]:
                w.reload()
            return mm

        self.viewer.show_media(m, path, dict(curves=curves, default_test=typ or "3pb", on_change=lambda: self.store.touch(self),
                                             images=images, add_image=add_image, project_path=self._pp()))

    # ---------------- panel management
    def _default_sw(self):
        f = self.filter.id()
        return f if f not in (None, "*") else self.store.p["sandwiches"][0]["id"]

    def new_panel(self):
        pn = tp.new_panel(tp.unique_name(self.store.p, f"Panel {len(self.panels()) + 1}"), self._default_sw())
        self.panels().append(pn)
        self._fill(pn["id"])
        self.store.touch(self)

    def dup_panel(self):
        pn = self.cur()
        if pn:
            q = tp.copy_panel(self.store.p, pn)
            self.panels().insert(self.panels().index(pn) + 1, q)
            self._fill(q["id"])
            self.store.touch(self)

    def del_panel(self):
        pn = self.cur()
        if not pn:
            return
        msg = f"Delete panel “{pn['name']}” with its curves and media links? The files themselves stay on disk."
        if QMessageBox.question(self, "Delete panel", msg) != QMessageBox.Yes:
            return
        for typ in tp.PANEL_TESTS:
            tp.set_excluded(self.store.p, pn["id"], typ, False)
        self.panels().remove(pn)
        self._fill()
        self.store.touch(self)

    def combine(self):
        pn = self.cur()
        if not pn:
            return
        others = [x for x in self.panels() if x is not pn]
        if not others:
            return
        names = [f"{x['name']}  (3PB {'✓' if tp.has_curve(x, '3pb') else '–'}, PS {'✓' if tp.has_curve(x, 'ps') else '–'})" for x in others]
        choice, ok = QInputDialog.getItem(self, "Combine panels", f"Merge this panel into “{pn['name']}”\n(its curves, media and notes move over):", names, 0, False)
        if not ok:
            return
        other = others[names.index(choice)]
        msgs = tp.combine_panels(self.store.p, pn["id"], other["id"])
        self._fill(pn["id"])
        self.store.touch(self)
        self.error.show_error("; ".join(msgs) if msgs else None)

    def panels_from_files(self):
        typ, ok = QInputDialog.getItem(self, "New panels from data files", "The files are the raw data of which test?", list(tp.PANEL_TESTS.values()), 0, False)
        if not ok:
            return
        typ = [k for k, v in tp.PANEL_TESTS.items() if v == typ][0]
        paths, _ = QFileDialog.getOpenFileNames(self, "Raw load-displacement files (one panel per file)", "", "Text data (*.csv *.txt *.tsv *.dat);;All files (*)")
        if not paths:
            return
        opts = self._import_opts(paths)
        if opts is None:
            return
        bad, made = [], None
        for pth in paths:
            try:
                pn = tp.new_panel(tp.unique_name(self.store.p, os.path.splitext(os.path.basename(pth))[0]), self._default_sw())
                self._set_curve(pn, typ, pth, opts)
                self.panels().append(pn)
                made = made or pn["id"]
            except Exception as e:
                bad.append(f"{os.path.basename(pth)}: {e}")
        self._fill(made)
        self.store.touch(self)
        self.error.show_error("; ".join(bad) if bad else None)

    def example(self):
        sid = self._default_sw()
        rng = np.random.default_rng(len(self.panels()) + 11)
        made = None
        for i in range(3):
            pn = tp.new_panel(tp.unique_name(self.store.p, f"SYNTHETIC panel {len(self.panels()) + 1}"), sid)
            pn["notes"] = "Synthetic example data — not a real test."
            for typ in tp.PANEL_TESTS:
                th = td.series_theory(tp.setup_for(self.store.p, pn, typ), lambda s: prj.sandwich(self.store.p, s), lambda _c: None)
                d, P = td.synth_curve(th["k"] * (0.85 + 0.08 * rng.standard_normal()), th["P_first"] * (0.9 + 0.07 * rng.standard_normal()),
                                      typ, seed=int(rng.integers(1e9)), P2=th["P"] * 0.8 if typ == "ps" else None)
                rate = 2.0 / 60  # synthetic machine: 2 mm/min crosshead
                pn["tests"][typ]["curve"] = dict(d=d.tolist(), P=P.tolist(), t=(np.asarray(d) / rate).tolist(), source="", synthetic=True)
            self.panels().append(pn)
            made = made or pn["id"]
        self._fill(made)
        self.store.touch(self)

    # ---------------- parsed points / max gradient
    def _grad_ci(self, pn, typ):
        from ..gradient_chart import chart_info
        g = tp.panel_gradient(self.store.p, pn, typ, lambda sid: prj.sandwich(self.store.p, sid))
        if not g["proc"].get("grad"):
            raise ValueError("no gradient could be found")
        return chart_info(pn["name"], g["setup"], g["proc"], g["th"]), g

    def _grad_panels(self, typ=None):
        typ = typ or self.gtest.id()
        return [pn for pn in self._visible() if tp.has_curve(pn, typ)]

    def _set_d0(self, typ, on):
        pn = self.cur()
        if pn is None or self._d0_busy:
            return
        tp.set_export_d_zero(pn, typ, on)
        self._show_d0()
        self.store.touch(self)

    _d0_busy = False

    def _show_d0(self):
        """Checkboxes follow the current panel (and the test chosen in the gradient card)."""
        pn = self.cur()
        self._d0_busy = True
        for cb, typ in ((self.g_d0, self.gtest.id()), (self.pk_d0, "ps")):
            cb.setEnabled(pn is not None)
            cb.setChecked(bool(pn) and tp.export_d_zero(pn, typ))
        self._d0_busy = False

    def _grad_view(self):
        from ..gradient_chart import plotly_fig
        self._show_d0()
        pn, typ = self.cur(), self.gtest.id()
        empty = lambda txt: (self.gnote.setText(txt), self.gplot.show_fig(dict(data=[], layout=layout(None, height=200))))
        if not pn:
            return empty("No panel selected.")
        if not tp.has_curve(pn, typ):
            return empty(f"“{pn['name']}” has no {tp.PANEL_TESTS[typ].lower()} curve.")
        try:
            ci, g = self._grad_ci(pn, typ)
        except Exception as e:
            return empty(f"{pn['name']}: {e}")
        s = g["setup"]
        txt = (f"{pn['name']} — {tp.PANEL_TESTS[typ]} · set-up: {s.get('name')} · {int(s.get('nPoints', 300))} points, min. spacing "
               f"{float(s.get('minDx', 1.0)):g} mm, R² ≥ {float(s.get('gradR2', 0.995)):g}")
        if g["method_of_series"] != "gradient":
            txt += "  ·  note: the set-up uses the load-window fit for its stiffness, not this gradient"
        self.gnote.setText(txt)
        self.gplot.show_fig(plotly_fig(ci))

    def _grad_step(self, step):
        v = self._grad_panels()
        if not v:
            return
        cur = self.cur()
        ids = [pn["id"] for pn in v]
        i = ids.index(cur["id"]) if cur and cur["id"] in ids else -1
        self._fill(ids[(i + step) % len(ids)])

    def export_chart(self):
        from ..gradient_chart import save_matplotlib
        pn, typ = self.cur(), self.gtest.id()
        if not pn or not tp.has_curve(pn, typ):
            return
        path, filt = QFileDialog.getSaveFileName(self, "Export gradient chart", f"{tp._safe(pn['name'])}_{typ}_gradient.png",
                                                 "PNG image (*.png);;SVG vector (*.svg);;PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith((".png", ".svg", ".pdf")):
            path += {"PNG": ".png", "SVG": ".svg", "PDF": ".pdf"}[filt.split()[0]]
        try:
            save_matplotlib(self._grad_ci(pn, typ)[0], path)
            self.gnote.setText(f"Saved {path}")
        except Exception as e:
            self.error.show_error(e)

    def export_all_charts(self):
        from ..gradient_chart import save_matplotlib
        typ = self.gtest.id()
        v = self._grad_panels(typ)
        if not v:
            return
        folder = QFileDialog.getExistingDirectory(self, f"Folder for the {tp.PANEL_TESTS[typ].lower()} gradient charts ({len(v)} panels)")
        if not folder:
            return
        fmt_, ok = QInputDialog.getItem(self, "Chart format", "File type:", ["png", "svg", "pdf"], 0, False)
        if not ok:
            return
        done, bad = 0, []
        for pn in v:
            try:
                save_matplotlib(self._grad_ci(pn, typ)[0], os.path.join(folder, f"{tp._safe(pn['name'])}_{typ}_gradient.{fmt_}"))
                done += 1
            except Exception as e:
                bad.append(f"{pn['name']}: {e}")
        self.gnote.setText(f"Saved {done} charts to {folder}" + (f" — not possible: {'; '.join(bad)}" if bad else ""))

    def export_points(self):
        from ..gradient_chart import points_csv_rows
        pn, typ = self.cur(), self.gtest.id()
        if not pn or not tp.has_curve(pn, typ):
            return
        try:
            ci = self._grad_ci(pn, typ)[0]
        except Exception as e:
            self.error.show_error(e)
            return
        d0 = tp.export_d_zero(pn, typ)
        exportable(self, f"{tp._safe(pn['name'])}_{typ}_picked_points.csv", ["load kN", "displacement from 0 mm" if d0 else "displacement (toe-corrected) mm"],
                   points_csv_rows(ci, d0), delimiter=";")

    def export_points_txt(self):
        from ..gradient_chart import points_txt
        pn, typ = self.cur(), self.gtest.id()
        if not pn or not tp.has_curve(pn, typ):
            return
        try:
            ci = self._grad_ci(pn, typ)[0]
        except Exception as e:
            self.error.show_error(e)
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export force + deflection TXT (two files)", f"{tp._safe(pn['name'])}_{typ}_force.txt", "Text (*.txt)")
        if not path:
            return
        base = os.path.splitext(path)[0]
        for suf in ("_force", "_deflection"):
            if base.endswith(suf):
                base = base[: -len(suf)]
        force, defl = points_txt(ci, tp.export_d_zero(pn, typ))
        files = [base + "_force.txt", base + "_deflection.txt"]
        if os.path.exists(files[1]) and QMessageBox.question(self, "Export force + deflection TXT", f"{os.path.basename(files[1])} already exists. Replace it?") != QMessageBox.Yes:
            return
        for f, txt in zip(files, (force, defl)):
            with open(f, "w", encoding="utf-8", newline="") as fh:
                fh.write(txt)
        self.gnote.setText(f"Saved {os.path.basename(files[0])} and {os.path.basename(files[1])} ({ci['n']} points) to {os.path.dirname(base)}")

    # ---------------- perimeter shear peaks
    def _peak_info(self, pn=None):
        pn = pn or self.cur()
        if not pn or not tp.has_curve(pn, "ps"):
            return None
        return tp.peak_info(self.store.p, pn, "ps")

    def _peak_theory(self, pn):
        try:
            return tp.series_theory_for(self.store.p, pn, "ps", lambda sid: prj.sandwich(self.store.p, sid))
        except Exception:
            return None

    def _peak_view(self):
        from ..peak_chart import peak_lines
        pn = self.cur()
        info = self._peak_info(pn)
        self.pk_chart.set_info(info)
        if info is None:
            self.pk_info.setText("This panel has no perimeter shear curve." if pn else "No panel selected.")
            return
        self.pk_info.setText(f"{pn['name']} · set-up: {info['setup']}  ·  " + "  ·  ".join(peak_lines(info, self._peak_theory(pn))))

    def _peak_marked(self, which, i):
        pn = self.cur()
        if not pn or not tp.has_curve(pn, "ps"):
            return
        pk = pn["tests"]["ps"].setdefault("peaks", {})
        pk[which] = int(i)
        self._peak_view()
        self.store.touch(self)

    def clear_peaks(self):
        pn = self.cur()
        if pn and pn["tests"]["ps"].get("peaks"):
            pn["tests"]["ps"].pop("peaks", None)
            self._peak_view()
            self.store.touch(self)

    def _peak_step(self, step):
        v = self._grad_panels("ps")
        if not v:
            return
        cur = self.cur()
        ids = [pn["id"] for pn in v]
        i = ids.index(cur["id"]) if cur and cur["id"] in ids else -1
        self._fill(ids[(i + step) % len(ids)])

    def export_peak_chart(self):
        from ..peak_chart import save_matplotlib
        pn = self.cur()
        info = self._peak_info(pn)
        if info is None:
            return
        path, filt = QFileDialog.getSaveFileName(self, "Export peak chart", f"{tp._safe(pn['name'])}_ps_peaks.png",
                                                 "PNG image (*.png);;SVG vector (*.svg);;PDF (*.pdf)")
        if not path:
            return
        if not path.lower().endswith((".png", ".svg", ".pdf")):
            path += {"PNG": ".png", "SVG": ".svg", "PDF": ".pdf"}[filt.split()[0]]
        try:
            save_matplotlib(info, path, self._peak_theory(pn))
            self.pk_info.setText(f"Saved {path}")
        except Exception as e:
            self.error.show_error(e)

    def export_all_peak_charts(self):
        from ..peak_chart import save_matplotlib
        v = self._grad_panels("ps")
        if not v:
            return
        folder = QFileDialog.getExistingDirectory(self, f"Folder for the perimeter shear peak charts ({len(v)} panels)")
        if not folder:
            return
        fmt_, ok = QInputDialog.getItem(self, "Chart format", "File type:", ["png", "svg", "pdf"], 0, False)
        if not ok:
            return
        done, bad = 0, []
        for pn in v:
            try:
                save_matplotlib(self._peak_info(pn), os.path.join(folder, f"{tp._safe(pn['name'])}_ps_peaks.{fmt_}"), self._peak_theory(pn))
                done += 1
            except Exception as e:
                bad.append(f"{pn['name']}: {e}")
        self.pk_info.setText(f"Saved {done} charts to {folder}" + (f" — not possible: {'; '.join(bad)}" if bad else ""))

    def export_peak_points(self):
        from ..peak_chart import csv_rows
        pn = self.cur()
        info = self._peak_info(pn)
        if info is not None:
            d0 = tp.export_d_zero(pn, "ps")
            exportable(self, f"{tp._safe(pn['name'])}_ps_parsed_points.csv", ["load kN", "displacement from 0 mm" if d0 else "displacement mm (raw)"],
                       csv_rows(info, d0), delimiter=";")

    # ---------------- export
    def export_curve(self, typ):
        pn = self.cur()
        if not pn or not tp.has_curve(pn, typ):
            self.error.show_error("This test has no curve to export.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Export curve", f"{tp._safe(pn['name'])}_{typ}.csv", "CSV (*.csv)")
        if path:
            with open(path, "w", encoding="utf-8", newline="") as fh:
                fh.write(tp.curve_csv(pn["tests"][typ]["curve"]))

    def export_panels(self, panels):
        from PySide6.QtWidgets import QProgressDialog
        if not panels:
            return
        folder = QFileDialog.getExistingDirectory(self, f"Export {len(panels)} panel(s) to folder (one sub-folder per panel)")
        if not folder:
            return
        names = {s["id"]: s["name"] for s in self.store.p["sandwiches"]}
        n_media = sum(1 for pn in panels for _ in tp.all_media({"panels": [pn]}))
        dlg = QProgressDialog("Exporting …", "", 0, max(n_media, 1), self)
        dlg.setCancelButton(None)
        dlg.setMinimumDuration(400)
        done = [0]

        def prog(name):
            dlg.setLabelText(f"Copying {name} …")
            dlg.setValue(done[0]); done[0] += 1
            QGuiApplication.processEvents()

        total, missing = 0, []
        try:
            for pn in panels:
                res = tp.panel_results(self.store.p, pn, lambda s: prj.sandwich(self.store.p, s))
                n, miss = tp.export_panel(self.store.p, pn, folder, self._pp(), names.get(pn.get("sandwich"), ""), res, progress=prog)
                total += n
                missing += miss
        except Exception as e:
            self.error.show_error(f"Export failed: {e}")
            return
        finally:
            dlg.close()
        self.error.show_error(f"Not found (not exported): {', '.join(missing)}" if missing else None)
        QMessageBox.information(self, "Export", f"Exported {len(panels)} panel(s), {total} file(s), to\n{folder}"
                                + (f"\n{len(missing)} linked file(s) were not found." if missing else ""))

    # ---------------- curves
    def _import_opts(self, paths, preset=None, title=None):
        sample = open(paths[0], encoding="utf-8", errors="replace").read()
        dlg = ImportDialog(self, sample, len(paths), with_time=True, preset=preset or self.store.p.get("importPreset"), title=title)
        if not dlg.exec():
            return None
        o = dlg.opts()
        self.store.p["importPreset"] = dict(o)  # the next import starts with the same selection (same machine, same format)
        return o

    def reselect(self, typ):
        """Select other columns / rows / units from the curve's raw file (e.g. to add the time column to an older import)."""
        pn = self.cur()
        if not pn:
            return
        c = pn["tests"][typ].get("curve") or {}
        src = c.get("source") if c.get("source") and os.path.isfile(c.get("source", "")) else None
        if src is None:  # the raw file linked to this test, if the curve's own path is gone
            raw = [tp.resolve_media(m, self._pp()) for m in pn["tests"][typ]["media"] if m.get("kind") == "raw"]
            src = next((r for r in raw if r), None)
        if src is None:
            src, _ = QFileDialog.getOpenFileName(self, f"Raw data file of {pn['name']} — {tp.PANEL_TESTS[typ]}", "", "Text data (*.csv *.txt *.tsv *.dat);;All files (*)")
            if not src:
                return
        opts = self._import_opts([src], preset=c.get("import"), title=f"{pn['name']} — {tp.PANEL_TESTS[typ]}: select the data in {os.path.basename(src)}")
        if opts is None:
            return
        try:
            self._set_curve(pn, typ, src, opts)
            self.error.show_error(None)
        except Exception as e:
            self.error.show_error(f"{os.path.basename(src)}: {e}")
            return
        self._fill(pn["id"])
        self.store.touch(self)

    def _set_curve(self, pn, typ, path, opts):
        c = td.read_curve(open(path, encoding="utf-8", errors="replace").read(), **opts)
        d, P, t = td.decimate(c["d"], c["P"], c["t"])
        pn["tests"][typ].pop("peaks", None)  # marked peaks are positions in the old curve
        pn["tests"][typ]["curve"] = dict(d=d, P=P, source=os.path.abspath(path), synthetic=False, **({"t": t} if t is not None else {}),
                                         **{"import": dict(opts)})  # the selection, offered again by "Re-select columns…"
        media = pn["tests"][typ]["media"]
        if not any(os.path.normcase(m["path"]) == os.path.normcase(os.path.abspath(path)) for m in media):
            media.append(tp.new_media(path, kind="raw", note="raw data of the curve", project_path=self._pp()))

    def import_curve(self, typ):
        pn = self.cur()
        if not pn:
            self.error.show_error("Create a panel first.")
            return
        path, _ = QFileDialog.getOpenFileName(self, f"Raw data — {tp.PANEL_TESTS[typ]}", "", "Text data (*.csv *.txt *.tsv *.dat);;All files (*)")
        if not path:
            return
        if tp.has_curve(pn, typ) and QMessageBox.question(self, "Replace curve", "This test already has a curve. Replace it?") != QMessageBox.Yes:
            return
        opts = self._import_opts([path])
        if opts is None:
            return
        try:
            self._set_curve(pn, typ, path, opts)
            self.error.show_error(None)
        except Exception as e:
            self.error.show_error(f"{os.path.basename(path)}: {e}")
            return
        self._fill(pn["id"])
        self.store.touch(self)

    def paste(self, typ):
        pn = self.cur()
        if not pn:
            return
        try:
            _h, d, P = td.curve_from_text(QGuiApplication.clipboard().text())
            d, P, _t = td.decimate(d, P)
            pn["tests"][typ].pop("peaks", None)
            pn["tests"][typ]["curve"] = dict(d=d, P=P, source="clipboard", synthetic=False)
            self._fill(pn["id"])
            self.store.touch(self)
        except Exception as e:
            self.error.show_error(f"Clipboard: {e}")

    def clear_curve(self, typ):
        pn = self.cur()
        if pn and tp.has_curve(pn, typ) and QMessageBox.question(self, "Clear curve", f"Remove the {tp.PANEL_TESTS[typ]} curve of “{pn['name']}”?") == QMessageBox.Yes:
            pn["tests"][typ]["curve"] = None
            pn["tests"][typ].pop("peaks", None)
            self._fill(pn["id"])
            self.store.touch(self)

    def _tests_view(self):
        pn = self.cur()
        res = tp.panel_results(self.store.p, pn, lambda s: prj.sandwich(self.store.p, s)) if pn else {}
        for typ, w in self.tw.items():
            if not pn or not tp.has_curve(pn, typ):
                w["status"].setText("No curve yet — import the raw data file (CSV / TXT) of this test, or paste a curve.")
                w["plot"].show_fig(dict(data=[], layout=layout(None, "displacement (mm)", "load (N)", height=260)))
                continue
            c = pn["tests"][typ]["curve"]
            r = res.get(typ, {})
            txt = (f"{len(c['d'])} points · max load {max(c['P']):.0f} N" + ("  · SYNTHETIC" if c.get("synthetic") else "")
                   + (f" · time-stamped {c['t'][0]:.1f}–{c['t'][-1]:.1f} s (video overlay possible)" if tp.has_time(c) else " · no time column"))
            if "k" in r:
                txt += (f" · k {r['k']:.0f} N/mm (test/theory {r['ratio_k']:.2f}) · P {r['P']:.0f} N (test/theory {r['ratio_P']:.2f})"
                        f" · E {r['E'] / 1000:.2f} J (test/theory {r['ratio_E']:.2f}) · skins {r['t_skin']:.2f} mm")
            elif r.get("error"):
                txt += f" · {r['error']}"
            if c.get("source"):
                txt += f"\nsource: {c['source']}"
            w["status"].setText(txt)
            w["plot"].show_fig(dict(data=[dict(type="scatter", x=c["d"], y=c["P"], mode="lines", name="raw", line=dict(color=PALETTE[0 if typ == "3pb" else 1]))],
                                    layout=layout(None, "displacement (mm), raw", "load (N)", height=260, legend=False)))

    def _both_view(self):
        pn = self.cur()
        if not pn:
            self.both.show_fig(dict(data=[], layout=layout(None, height=300)))
            return
        data = []
        for i, typ in enumerate(tp.PANEL_TESTS):
            if tp.has_curve(pn, typ):
                c = pn["tests"][typ]["curve"]
                data.append(dict(type="scatter", x=c["d"], y=c["P"], mode="lines", name=tp.PANEL_TESTS[typ], line=dict(color=PALETTE[i]),
                                 xaxis="x" if i == 0 else "x2", yaxis="y" if i == 0 else "y2"))
        lay = layout(f"{pn['name']} — raw curves of both tests", legend=True, height=380)
        ax = dict(gridcolor=C["border"], zerolinecolor="#3a4252")
        lay.update(xaxis=dict(domain=[0, 0.46], title=dict(text="3PB displacement (mm)"), **ax), yaxis=dict(title=dict(text="load (N)"), **ax),
                   xaxis2=dict(domain=[0.54, 1], title=dict(text="PS displacement (mm)"), **ax), yaxis2=dict(anchor="x2", **ax))
        self.both.show_fig(dict(data=data, layout=lay))

    # ---------------- overview
    def _set_fixture(self, typ, k, v):
        """Fixture size of the current panel's test; a value equal to the Test set-up removes the panel's own value."""
        pn = self.cur()
        if pn is None or self._loading:
            return
        if v <= 0:
            self.error.show_error("Fixture dimensions must be > 0 mm.")
            return
        tp.set_panel_fixture(self.store.p, pn, typ, k, v)
        self.store.touch(self)

    def _reset_fixture(self, typ):
        pn = self.cur()
        if pn is None:
            return
        pn["tests"][typ].pop("fixture", None)
        self._sync_fixture(force=True)
        self.store.touch(self)

    def _sync_fixture(self, force=False):
        """Show the current panel's effective fixture, and which sizes differ from the Test set-up."""
        p, pn = self.store.p, self.cur()
        setup = tp.corr_settings(p)["setup"]
        units = {typ: {k: (l, u) for k, l, u in FIXTURE[typ]} for typ in FIXTURE}
        for typ, w in self.tw.items():
            eff = tp.panel_fixture(p, pn, typ) if pn else setup[typ]["params"]
            own = tp.panel_fixture_overrides(pn, typ) if pn else {}
            for k, x in w["fix"].items():
                x.setEnabled(pn is not None)
                v = eff.get(k)
                if v is None:
                    continue
                if force:
                    x._t.stop()  # a pending edit belongs to the panel shown before
                if x.get() != v and (force or not x.hasFocus()):
                    x.set(v)
                x.setStyleSheet(f"border:1px solid {C['accent']}" if k in own else "")
            if own:
                diff = ", ".join(f"{units[typ][k][0]} {v:g} {units[typ][k][1]} (set-up {setup[typ]['params'].get(k, 0):g})" for k, v in own.items())
                w["fixnote"].setText(f"<span style='color:{C['accent']}'>Own values of this panel:</span> {diff}.")
            else:
                w["fixnote"].setText("Same as the <i>Test set-up</i> at the bottom (the default for all panels).")

    def refresh(self):
        self._sync_fixture()
        v = self._visible()
        if self.list.count() != len(v) or any(self.list.item(i).text() != self._label(pn) for i, pn in enumerate(v)):
            self._fill()
        else:
            self.sw.sync(self.sw_items(), self.cur().get("sandwich") if self.cur() else None)
        names = {s["id"]: s["name"] for s in self.store.p["sandwiches"]}
        rows, self._ov_ids = [], []
        per_lay = {}
        tone = lambda v: "ok" if 0.9 <= v <= 1.1 else ("warn" if 0.75 <= v <= 1.25 else "bad")
        for pn in self.panels():
            res = tp.panel_results(self.store.p, pn, lambda s: prj.sandwich(self.store.p, s))
            b, s_ = res.get("3pb", {}), res.get("ps", {})
            mc = tp.media_counts(pn)
            for t in tp.PANEL_TESTS:
                for k, n in tp.media_counts(pn, t).items():
                    mc[k] += n
            cell = lambda r, k, f=fmt: f(r[k]) if k in r else ("error" if r.get("error") else "—")
            rcell = lambda r, k: (fmt(r[k], 3), tone(r[k])) if k in r else ("—", "")
            rows.append([pn["name"], names.get(pn.get("sandwich"), "?"), pn.get("date", ""),
                         cell(b, "k"), cell(b, "Pmax"), rcell(b, "ratio_k"), rcell(b, "ratio_P"),
                         cell(s_, "P"), rcell(s_, "ratio_P"), str(mc["image"]), str(mc["video"]), str(mc["raw"] + mc["file"])])
            self._ov_ids.append(pn["id"])
            L = per_lay.setdefault(pn.get("sandwich"), dict(n=0, k=[], P=[], ps=[]))
            L["n"] += 1
            if "ratio_k" in b:
                L["k"].append(b["ratio_k"]); L["P"].append(b["ratio_P"])
            if "ratio_P" in s_:
                L["ps"].append(s_["ratio_P"])
        self.ov_rows = rows
        self.ov.set_rows(rows, ["Panel", "Layup", "Date", "3PB k N/mm", "3PB P max N", "3PB k test/th", "3PB P test/th", "PS P first N", "PS P test/th",
                                "Pictures", "Videos", "Raw / files"])
        mean = lambda a: (fmt(float(np.mean(a)), 3), tone(float(np.mean(a)))) if a else ("—", "")
        self.lay.set_rows([[names.get(k, "?"), str(L["n"]), str(len(L["k"])), mean(L["k"]), mean(L["P"]), str(len(L["ps"])), mean(L["ps"])]
                           for k, L in per_lay.items()],
                          ["Layup", "Panels", "3PB tests", "kd stiffness (mean k ratio)", "kd strength (mean P ratio)", "PS tests", "kd perimeter (mean P ratio)"])
        self._tests_view()
        self._grad_view()
        self._peak_view()
        self.corr.refresh()

    def _goto_row(self, r):
        if 0 <= r < len(getattr(self, "_ov_ids", [])):
            self.filter.set("*")
            self._fill(self._ov_ids[r])

    def export(self):
        if getattr(self, "ov_rows", None):
            exportable(self, "test-panels.csv", ["Panel", "Layup", "Date", "3PB k N/mm", "3PB P max N", "3PB k ratio", "3PB P ratio", "PS P first N", "PS P ratio",
                                                 "Pictures", "Videos", "Raw/files"], self.ov_rows)

    def collect(self):
        if not self.store.path:
            self.error.show_error("Save the project first — the media folder is created next to the .pfoerd file.")
            return
        md = tp.media_dir(self.store.path)
        if QMessageBox.question(self, "Collect media", f"Copy every linked picture, video and raw file into\n{md}\nand link the copies? "
                                                       "The originals are not changed. Large videos can take a while.") != QMessageBox.Yes:
            return
        QGuiApplication.setOverrideCursor(Qt.WaitCursor)
        try:
            n, missing = tp.collect_media(self.store.p, self.store.path)
        finally:
            QGuiApplication.restoreOverrideCursor()
        self.store.touch(self)
        self._load()
        self.error.show_error(f"Not found (not copied): {', '.join(missing)}" if missing else None)
        QMessageBox.information(self, "Collect media", f"Copied {n} file(s) to {md}." + (f"\n{len(missing)} file(s) not found." if missing else ""))
