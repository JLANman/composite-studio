"""Raw-data import dialog for test curves: choose displacement, load and time columns, units, signs and the row range."""
from __future__ import annotations

import numpy as np
from PySide6.QtWidgets import QCheckBox, QDialog, QDialogButtonBox, QPlainTextEdit, QVBoxLayout

from ..core import testdata as td
from .common import C, PALETTE, Combo, Flow, Num, PlotView, Row, layout, note


class ImportDialog(QDialog):
    """Select the data of one or more delimited text files (all files must share the format): displacement, load and
    (optionally) time columns, units, signs and the row range — with a live preview of the first file.
    `preset` (the last choice, stored in the project) is preselected when the file has enough columns."""

    def __init__(self, parent, sample_text, n_files, with_time=False, preset=None, title=None):
        super().__init__(parent)
        self.setWindowTitle(title or f"Import {n_files} curve file(s) — select the data")
        self.resize(1100, 760)
        l = QVBoxLayout(self)
        self.a = None
        try:
            header, a = td.parse_table(sample_text)
            self.a = a
            ncol = a.shape[1]
            cols = [(i, f"{i + 1}: {header[i] if header and i < len(header) else 'column ' + str(i + 1)}") for i in range(ncol)]
            prev = "\n".join(sample_text.splitlines()[:14])
        except Exception as e:
            cols, prev, ncol = [(0, "1"), (1, "2")], f"Could not parse the first file: {e}", 2
        pre = preset if preset and max(preset.get("d_col", 0), preset.get("P_col", 0), preset.get("t_col") or 0) < ncol else {}
        # sensible first guesses for files without a preset: displacement = first column with "weg/disp/inc/pos/ext",
        # load = first with "kraft/load/force/ch1", time = first with "time/zeit"
        def guess(words, default):
            return next((str(i) for i, n in cols if any(w in n.lower() for w in words)), default)
        f = Flow(4)
        items = [(str(i), n) for i, n in cols]
        self.dcol = f.add("Displacement column", Combo(items, str(pre.get("d_col", guess(("weg", "disp", "deform", "travers", "pos", "ext", "inc"), "0")))))
        self.pcol = f.add("Load column", Combo(items, str(pre.get("P_col", guess(("kraft", "load", "force", "last"), self._load_guess(cols))))))
        self.du = f.add("Displacement unit", Combo([(k, k) for k in td.UNIT_D], pre.get("d_unit", "mm")))
        self.pu = f.add("Load unit", Combo([(k, k) for k in td.UNIT_P], pre.get("P_unit", "N")))
        self.tcol = self.tu = None
        if with_time:
            tg = str(pre["t_col"]) if pre.get("t_col") is not None else guess(("time", "zeit", "[s]", "(s)"), "")
            self.tcol = f.add("Time column (for video sync)", Combo([("", "— none —")] + items, tg))
            self.tu = f.add("Time unit", Combo([(k, k) for k in td.UNIT_T], pre.get("t_unit") or self._t_unit_guess(tg, cols)))
            self.tcol.picked.connect(lambda v: (self.tu.set(self._t_unit_guess(v, cols)), self._preview()))
        n = len(self.a) if self.a is not None else 0
        self.r0 = f.add("First data row", Num(pre.get("row0", 1), 80), f"of {n}")
        self.r1 = f.add("Last data row (0 = to the end)", Num(pre.get("row1", 0), 80))
        self.negd = QCheckBox("Negate displacement")
        self.negp = QCheckBox("Negate load (compression recorded as negative)")
        # signs follow the selected columns (a mostly negative column is flipped) until the user ticks a box himself
        self._neg_manual = "neg_d" in pre or "neg_P" in pre
        if self._neg_manual:
            self.negd.setChecked(bool(pre.get("neg_d"))); self.negp.setChecked(bool(pre.get("neg_P")))
        else:
            self._auto_signs()
        for w in (self.negd, self.negp):
            w.clicked.connect(lambda _v: setattr(self, "_neg_manual", True))
        for w in (self.dcol, self.pcol):
            w.picked.connect(lambda _v: self._auto_signs())
        self.plot = PlotView(330)
        self.info = note("")
        pv = QPlainTextEdit(prev)
        pv.setReadOnly(True)
        pv.setFixedHeight(130)
        l.addWidget(note("First lines of the first file:"))
        l.addWidget(pv)
        l.addWidget(f)
        l.addWidget(Row(self.negd, self.negp))
        l.addWidget(self.plot)
        l.addWidget(self.info)
        bb = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept)
        bb.rejected.connect(self.reject)
        l.addWidget(bb)
        for w in (self.dcol, self.pcol, self.du, self.pu) + ((self.tu,) if self.tu else ()):
            w.picked.connect(lambda _v: self._preview())
        for w in (self.r0, self.r1):
            w.value.connect(lambda _v: self._preview())
        for w in (self.negd, self.negp):
            w.toggled.connect(lambda _v: self._preview())
        self._preview()

    def _auto_signs(self):
        if self.a is None or getattr(self, "_neg_manual", False) or not hasattr(self, "negp"):
            return
        for box, w in ((self.negd, self.dcol), (self.negp, self.pcol)):
            box.blockSignals(True)
            box.setChecked(self._mostly_negative(int(w.id())))
            box.blockSignals(False)
        self._preview()

    def _load_guess(self, cols):
        """No load-like name: the channel with the largest values, skipping index / time columns (monotonic) and the time guess."""
        if self.a is None or self.a.shape[1] < 2:
            return "0"
        best, bv = "1", -1.0
        for i, n in cols:
            c = self.a[:, i]
            if any(w in n.lower() for w in ("time", "zeit", "recno", "index", "nr")) or (len(c) > 2 and np.all(np.diff(c) >= 0)):
                continue
            v = float(np.nanmax(np.abs(c)))
            if v > bv:
                best, bv = str(i), v
        return best

    @staticmethod
    def _t_unit_guess(col, cols):
        name = next((n for i, n in cols if str(i) == str(col)), "").lower()
        if "ms" in name:
            return "ms"
        if "min" in name:
            return "min"
        return "s"

    def _mostly_negative(self, j):
        c = self.a[:, j]
        return float(np.nanmax(np.abs(c))) == -float(np.nanmin(c))

    def _preview(self):
        if self.a is None or not hasattr(self, "plot"):
            return
        o = self.opts()
        try:
            c = td.select_columns(self.a, **o)
        except Exception as e:
            self.info.setText(f"Cannot use this selection: {e}")
            return
        d, P, t = c["d"], c["P"], c["t"]
        step = max(1, len(d) // 1500)
        data = [dict(type="scatter", x=d[::step].tolist(), y=P[::step].tolist(), mode="lines", name="load–displacement", line=dict(color=PALETTE[0]))]
        lay = layout(None, "displacement (mm)", "load (N)", height=330, legend=False)
        if t is not None:
            data.append(dict(type="scatter", x=t[::step].tolist(), y=P[::step].tolist(), mode="lines", name="load–time", line=dict(color=PALETTE[1]),
                             xaxis="x2", yaxis="y2"))
            ax = dict(gridcolor=C["border"], zerolinecolor="#3a4252")
            lay.update(xaxis=dict(domain=[0, 0.47], title=dict(text="displacement (mm)"), **ax), yaxis=dict(title=dict(text="load (N)"), **ax),
                       xaxis2=dict(domain=[0.53, 1], title=dict(text="time (s)"), **ax), yaxis2=dict(anchor="x2", **ax))
        self.plot.show_fig(dict(data=data, layout=lay))
        self.info.setText(f"Rows {o['row0']}…{o['row1'] or len(self.a)}: {len(d)} points · displacement {d.min():.3f} … {d.max():.3f} mm · "
                          f"load {P.min():.0f} … {P.max():.0f} N" + (f" · time {t.min():.2f} … {t.max():.2f} s" if t is not None else "")
                          + ". Load should rise with positive displacement — if a curve points down or left, tick the matching ‘Negate’.")

    def opts(self):
        o = dict(d_col=int(self.dcol.id()), P_col=int(self.pcol.id()), d_unit=self.du.id(), P_unit=self.pu.id(),
                 neg_d=self.negd.isChecked(), neg_P=self.negp.isChecked(), row0=max(int(self.r0.get()), 1), row1=max(int(self.r1.get()), 0))
        if self.tcol is not None and self.tcol.id():
            o.update(t_col=int(self.tcol.id()), t_unit=self.tu.id())
        return o
