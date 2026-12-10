"""Shared UI infrastructure: theme, project store, input widgets, editable dict tables, Plotly views, page base."""
from __future__ import annotations

import json
import math
import os
import traceback

from PySide6.QtCore import QEvent, QObject, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QPalette
from PySide6.QtWebEngineCore import QWebEnginePage, QWebEngineSettings
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import (QAbstractItemView, QApplication, QCheckBox, QComboBox, QFrame, QGridLayout, QGroupBox, QHBoxLayout,
                               QHeaderView, QLabel, QLineEdit, QPushButton, QScrollArea, QSizePolicy, QSlider, QTableWidget, QTableWidgetItem,
                               QTabWidget, QVBoxLayout, QWidget)

# ---------------------------------------------------------------- theme
C = dict(bg="#13161c", panel="#1a1e26", panel2="#20252f", border="#2b3240", text="#d9dee8", muted="#8b95a7", accent="#4f8cff",
         ok="#3ccf91", warn="#f3b24a", bad="#ff5c5c")
PALETTE = ["#4f8cff", "#f3b24a", "#3ccf91", "#ff5c8a", "#b57bff", "#4fd1e0", "#ff8f4f", "#a0d84f", "#e0e04f", "#9aa5b8"]

STYLE = f"""
* {{ font-family: 'Segoe UI', 'Inter', sans-serif; font-size: 10pt; color: {C['text']}; }}
QMainWindow, QWidget#page, QScrollArea, QScrollArea > QWidget > QWidget {{ background: {C['bg']}; }}
QGroupBox {{ background: {C['panel']}; border: 1px solid {C['border']}; border-radius: 8px; margin-top: 14px; padding: 10px 10px 8px 10px; }}
QGroupBox::title {{ subcontrol-origin: margin; left: 10px; padding: 0 4px; color: {C['text']}; font-weight: 600; }}
QLineEdit, QComboBox, QPlainTextEdit, QTextEdit, QSpinBox {{ background: {C['panel2']}; border: 1px solid {C['border']}; border-radius: 5px; padding: 3px 6px; selection-background-color: {C['accent']}; }}
QLineEdit:focus, QComboBox:focus {{ border: 1px solid {C['accent']}; }}
QComboBox QAbstractItemView {{ background: {C['panel2']}; selection-background-color: {C['accent']}; }}
QPushButton {{ background: {C['panel2']}; border: 1px solid {C['border']}; border-radius: 5px; padding: 5px 12px; }}
QPushButton:hover {{ border-color: {C['accent']}; }}
QPushButton[primary="true"] {{ background: {C['accent']}; border-color: {C['accent']}; color: white; font-weight: 600; }}
QPushButton[danger="true"] {{ color: {C['bad']}; }}
QTableWidget {{ background: {C['panel']}; gridline-color: {C['border']}; border: 1px solid {C['border']}; border-radius: 6px; alternate-background-color: {C['panel2']}; }}
QHeaderView::section {{ background: {C['panel2']}; border: none; border-right: 1px solid {C['border']}; border-bottom: 1px solid {C['border']}; padding: 4px; font-weight: 600; }}
QTabWidget::pane {{ border: none; }}
QTabBar::tab {{ background: transparent; padding: 7px 14px; border-bottom: 2px solid transparent; color: {C['muted']}; }}
QTabBar::tab:selected {{ color: {C['text']}; border-bottom: 2px solid {C['accent']}; }}
QTreeWidget {{ background: {C['panel']}; border: none; }}
QTreeWidget::item {{ padding: 4px 2px; }}
QTreeWidget::item:selected {{ background: {C['panel2']}; color: white; border-left: 3px solid {C['accent']}; }}
QLabel#h1 {{ font-size: 16pt; font-weight: 600; }}
QLabel#note {{ color: {C['muted']}; }}
QLabel#error {{ color: {C['bad']}; background: #3a1e22; border: 1px solid #5a2a30; border-radius: 6px; padding: 6px; }}
QFrame#tile {{ background: {C['panel2']}; border: 1px solid {C['border']}; border-radius: 8px; }}
QCheckBox::indicator {{ width: 14px; height: 14px; }}
QScrollBar:vertical {{ background: {C['bg']}; width: 11px; }}
QScrollBar::handle:vertical {{ background: {C['border']}; border-radius: 5px; min-height: 24px; }}
QToolTip {{ background: {C['panel2']}; color: {C['text']}; border: 1px solid {C['border']}; }}
"""


def apply_theme(app: QApplication):
    app.setStyle("Fusion")
    pal = QPalette()
    for role, col in [(QPalette.Window, C["bg"]), (QPalette.Base, C["panel2"]), (QPalette.AlternateBase, C["panel"]),
                      (QPalette.Text, C["text"]), (QPalette.WindowText, C["text"]), (QPalette.Button, C["panel2"]),
                      (QPalette.ButtonText, C["text"]), (QPalette.Highlight, C["accent"]), (QPalette.HighlightedText, "#ffffff"),
                      (QPalette.ToolTipBase, C["panel2"]), (QPalette.ToolTipText, C["text"])]:
        pal.setColor(role, QColor(col))
    app.setPalette(pal)
    app.setStyleSheet(STYLE)


# ---------------------------------------------------------------- formatting
def fmt(v, sig=4):
    if v is None:
        return "—"
    if isinstance(v, str):
        return v
    try:
        v = float(v)
    except Exception:
        return str(v)
    if math.isnan(v):
        return "—"
    if math.isinf(v):
        return "∞" if v > 0 else "−∞"
    if v == 0:
        return "0"
    a = abs(v)
    if a >= 1e6 or a < 1e-3:
        return f"{v:.{max(sig - 1, 1)}e}"
    s = f"{v:.{sig}g}"
    if "e" in s:
        s = f"{v:.{max(sig - int(math.floor(math.log10(a))) - 1, 0)}f}"
    return s


def tone_sf(sf, ok=1.5, warn=1.0):
    if sf is None or (isinstance(sf, float) and math.isnan(sf)):
        return None
    return "ok" if sf >= ok else ("warn" if sf >= warn else "bad")


# ---------------------------------------------------------------- project store
class Store(QObject):
    changed = Signal(object)  # source
    replaced = Signal()

    def __init__(self, project: dict):
        super().__init__()
        self.p = project
        self.path = None
        self.dirty = False

    def touch(self, source=None):
        self.dirty = True
        self.changed.emit(source)

    def replace(self, project, path=None):
        self.p, self.path, self.dirty = project, path, False
        self.replaced.emit()


# ---------------------------------------------------------------- inputs
class Num(QLineEdit):
    """Float input that accepts scientific notation and commas; emits value(float) live (debounced) and on Enter."""
    value = Signal(float)

    def __init__(self, v=0.0, width=90, tip=None):
        super().__init__()
        self.setFixedWidth(width)
        self._v = float(v)
        self.setText(fmt(v, 6))
        self._t = QTimer(self, singleShot=True, interval=450)
        self._t.timeout.connect(self._commit)
        self.textEdited.connect(lambda _s: self._t.start())
        self.editingFinished.connect(self._commit)
        if tip:
            self.setToolTip(tip)

    def _commit(self):
        try:
            v = float(self.text().replace(",", ".").replace("−", "-"))
        except ValueError:
            self.setStyleSheet(f"border:1px solid {C['bad']}")
            return
        self.setStyleSheet("")
        if v != self._v:
            self._v = v
            self.value.emit(v)

    def get(self) -> float:
        return self._v

    def set(self, v):
        self._v = float(v)
        self.setText(fmt(v, 6))


class Combo(QComboBox):
    """Combo of (id, label) items. `sync(items)` repopulates keeping the current id. Emits picked(id)."""
    picked = Signal(str)

    def __init__(self, items=(), current=None, width=None):
        super().__init__()
        if width:
            self.setMinimumWidth(width)
        self.setSizeAdjustPolicy(QComboBox.AdjustToContents)
        self.currentIndexChanged.connect(lambda _i: self.picked.emit(self.id()))
        self.sync(items, current)

    def sync(self, items, current=None):
        cur = current if current is not None else self.id()
        items = list(items)
        if [(self.itemData(i), self.itemText(i)) for i in range(self.count())] == items and (cur is None or cur == self.id()):
            return
        self.blockSignals(True)
        self.clear()
        for k, lbl in items:
            self.addItem(lbl, k)
        i = self.findData(cur)
        self.setCurrentIndex(i if i >= 0 else 0)
        self.blockSignals(False)

    def id(self):
        return self.currentData()

    def set(self, k):
        i = self.findData(k)
        if i >= 0:
            self.setCurrentIndex(i)


class ComboSlider(QWidget):
    """Vertical slider beside a graph that steps through the items of a Combo (e.g. the plies): drag it, use the wheel or
    the arrow keys. The first item is at the top (ply 1 = top ply). The slider follows the combo's items, current item
    and enabled state, and setting it picks the item in the combo (which then emits `picked` as usual)."""

    def __init__(self, combo: Combo, title="Ply", short=None):
        super().__init__()
        self.combo, self.short = combo, short or (lambda i, _lbl: str(i + 1))
        lay = QVBoxLayout(self)
        lay.setContentsMargins(2, 0, 2, 0)
        lay.setSpacing(4)
        self.title = QLabel(title)
        self.title.setAlignment(Qt.AlignHCenter)
        self.title.setStyleSheet(f"color:{C['muted']}")
        self.slider = QSlider(Qt.Vertical)
        self.slider.setInvertedAppearance(True)  # index 0 at the top
        self.slider.setInvertedControls(True)
        self.slider.setTickPosition(QSlider.TicksRight)
        self.slider.setPageStep(1)
        self.slider.setMinimumHeight(120)
        self.cur = QLabel("")
        self.cur.setAlignment(Qt.AlignHCenter)
        self.cur.setStyleSheet("font-weight:600")
        lay.addWidget(self.title)
        lay.addWidget(self.slider, 1, Qt.AlignHCenter)
        lay.addWidget(self.cur)
        self.setFixedWidth(58)
        self.slider.valueChanged.connect(self._slid)
        combo.currentIndexChanged.connect(lambda _i: self._sync())
        m = combo.model()
        for sig in (m.rowsInserted, m.rowsRemoved, m.modelReset):
            sig.connect(lambda *_a: QTimer.singleShot(0, self._sync))
        combo.installEventFilter(self)
        self._sync()

    def eventFilter(self, obj, ev):
        if obj is self.combo and ev.type() == QEvent.EnabledChange:
            self._sync()
        return False

    def _slid(self, v):
        if self.combo.currentIndex() != v and 0 <= v < self.combo.count():
            self.combo.setCurrentIndex(v)
        self._label()

    def _sync(self):
        n, i = self.combo.count(), self.combo.currentIndex()
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(n - 1, 0))
        self.slider.setValue(max(i, 0))
        self.slider.blockSignals(False)
        on = self.combo.isEnabled() and n > 1
        self.slider.setEnabled(on)
        self.title.setEnabled(on)
        self._label()

    def _label(self):
        i = self.combo.currentIndex()
        self.cur.setText(self.short(i, self.combo.itemText(i)) if i >= 0 else "—")
        self.slider.setToolTip(self.combo.itemText(i) if i >= 0 else "")


def field(label, widget, unit=""):
    w = QWidget()
    l = QVBoxLayout(w)
    l.setContentsMargins(0, 0, 0, 0)
    l.setSpacing(2)
    lab = QLabel(label + (f"  <span style='color:{C['muted']}'>[{unit}]</span>" if unit else ""))
    lab.setTextFormat(Qt.RichText)
    l.addWidget(lab)
    l.addWidget(widget)
    return w


class Row(QWidget):
    def __init__(self, *widgets, stretch=True):
        super().__init__()
        self.l = QHBoxLayout(self)
        self.l.setContentsMargins(0, 0, 0, 0)
        self.l.setSpacing(10)
        self._stretch = stretch
        if stretch:
            self.l.addStretch(1)
        for w in widgets:
            self.add(w)

    def add(self, w):
        if isinstance(w, QWidget):
            self.l.insertWidget(self.l.count() - 1 if self._stretch else self.l.count(), w, 0, Qt.AlignBottom)
        return w


class Flow(QWidget):
    """Grid of fields that wraps into `cols` columns."""

    def __init__(self, cols=6):
        super().__init__()
        self.g = QGridLayout(self)
        self.g.setContentsMargins(0, 0, 0, 0)
        self.g.setHorizontalSpacing(14)
        self.g.setVerticalSpacing(6)
        self.cols = cols
        self.n = 0

    def add(self, label, widget, unit=""):
        self.g.addWidget(field(label, widget, unit), self.n // self.cols, self.n % self.cols, Qt.AlignLeft | Qt.AlignTop)
        self.n += 1
        self.g.setColumnStretch(self.cols, 1)
        return widget


def button(text, slot=None, primary=False, danger=False, tip=None):
    b = QPushButton(text)
    if primary:
        b.setProperty("primary", True)
    if danger:
        b.setProperty("danger", True)
    if slot:
        # QPushButton.clicked sends `checked` (False); never let it land in a slot's first (default) parameter
        b.clicked.connect(lambda _checked=False, f=slot: f())
    if tip:
        b.setToolTip(tip)
    return b


def card(title="", *widgets):
    g = QGroupBox(title.replace("&", "&&"))
    l = QVBoxLayout(g)
    l.setSpacing(8)
    for w in widgets:
        l.addWidget(w)
    l.addStretch(1)
    return g


def note(text):
    l = QLabel(text)
    l.setObjectName("note")
    l.setWordWrap(True)
    l.setTextFormat(Qt.RichText)
    return l


class ErrorLabel(QLabel):
    def __init__(self):
        super().__init__()
        self.setObjectName("error")
        self.setWordWrap(True)
        self.hide()

    def show_error(self, e):
        if e is None:
            self.hide()
            return
        self.setText(str(e) if not isinstance(e, BaseException) else f"{type(e).__name__}: {e}")
        self.show()


class Tiles(QWidget):
    """Row(s) of small result cards."""

    def __init__(self, cols=6):
        super().__init__()
        self.g = QGridLayout(self)
        self.g.setContentsMargins(0, 0, 0, 0)
        self.g.setSpacing(8)
        self.cols = cols

    def set(self, items):
        """items: [(label, value, unit, tone)] with unit/tone optional."""
        while self.g.count():
            w = self.g.takeAt(0).widget()
            if w:
                w.deleteLater()
        for i, it in enumerate(items):
            label, value = it[0], it[1]
            unit = it[2] if len(it) > 2 else ""
            tone = it[3] if len(it) > 3 else None
            f = QFrame()
            f.setObjectName("tile")
            l = QVBoxLayout(f)
            l.setContentsMargins(10, 6, 10, 6)
            l.setSpacing(0)
            a = QLabel(label)
            a.setStyleSheet(f"color:{C['muted']}; font-size:8.5pt")
            a.setWordWrap(True)
            col = {"ok": C["ok"], "warn": C["warn"], "bad": C["bad"]}.get(tone, C["text"])
            b = QLabel(f"<span style='font-size:13pt;font-weight:600;color:{col}'>{value if isinstance(value, str) else fmt(value)}</span>"
                       f"<span style='color:{C['muted']}'> {unit}</span>")
            b.setTextFormat(Qt.RichText)
            b.setTextInteractionFlags(Qt.TextSelectableByMouse)
            l.addWidget(a)
            l.addWidget(b)
            self.g.addWidget(f, i // self.cols, i % self.cols)


class Table(QTableWidget):
    """Read-only results table. rows: list of lists; a cell may be (text, tone)."""

    def __init__(self, headers=(), height=None, stretch_last=True):
        super().__init__()
        self.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.setAlternatingRowColors(True)
        self.verticalHeader().setVisible(False)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.horizontalHeader().setStretchLastSection(stretch_last)
        if headers:
            self.set_headers(headers)
        if height:
            self.setMinimumHeight(height)

    def set_headers(self, headers):
        self.setColumnCount(len(headers))
        self.setHorizontalHeaderLabels(list(headers))

    def set_rows(self, rows, headers=None, fit=True):
        if headers:
            self.set_headers(headers)
        self.setRowCount(len(rows))
        for r, row in enumerate(rows):
            for c, v in enumerate(row):
                tone = None
                if isinstance(v, tuple):
                    v, tone = v
                it = QTableWidgetItem(v if isinstance(v, str) else fmt(v))
                if tone:
                    it.setForeground(QColor({"ok": C["ok"], "warn": C["warn"], "bad": C["bad"], "muted": C["muted"]}[tone]))
                self.setItem(r, c, it)
        if fit:
            self.resizeColumnsToContents()
            h = self.horizontalHeader().height() + sum(self.rowHeight(i) for i in range(min(len(rows), 18))) + 6
            self.setMinimumHeight(min(max(h, 60), 520))
            self.setMaximumHeight(max(h, 60) + 4 if len(rows) <= 18 else 560)


def dget(d, key):
    """Get a possibly dotted key ("kd.stiffness") from nested dicts."""
    for k in key.split("."):
        d = d.get(k) if isinstance(d, dict) else None
    return d


def dput(d, key, v):
    ks = key.split(".")
    for k in ks[:-1]:
        d = d.setdefault(k, {})
    d[ks[-1]] = v


class CheckList(QScrollArea):
    """Scrollable list of real check boxes (visible in the dark theme; the label toggles too).
    set_items([(id, label, checked)]) rebuilds it; changed(list of checked ids) is emitted on a user click."""
    changed = Signal(list)

    def __init__(self, max_height=170):
        super().__init__()
        self.setWidgetResizable(True)
        self.setFixedHeight(max_height)
        self.setFrameShape(QFrame.NoFrame)
        self._w = QWidget()
        self._lay = QVBoxLayout(self._w)
        self._lay.setContentsMargins(6, 4, 6, 4)
        self._lay.setSpacing(3)
        self._lay.addStretch(1)
        self.setWidget(self._w)
        self.boxes = []  # [(id, QCheckBox)]

    def set_items(self, items):
        for _k, cb in self.boxes:
            cb.setParent(None)
            cb.deleteLater()
        self.boxes = []
        for k, label, on in items:
            cb = QCheckBox(label)
            cb.setChecked(bool(on))
            cb.toggled.connect(lambda _on: self.changed.emit(self.checked()))
            self._lay.insertWidget(self._lay.count() - 1, cb)
            self.boxes.append((k, cb))

    def ids(self):
        return [k for k, _cb in self.boxes]

    def set_checked(self, ids):
        ids = set(ids)
        for k, cb in self.boxes:
            if cb.isChecked() != (k in ids):
                cb.blockSignals(True)
                cb.setChecked(k in ids)
                cb.blockSignals(False)

    def checked(self):
        return [k for k, cb in self.boxes if cb.isChecked()]

    def count(self):
        return len(self.boxes)


def parse_nums(txt: str):
    """"275; 320,5 / 400" → [275.0, 320.5, 400.0]; None if a part is not a number or nothing is given."""
    import re
    parts = [x for x in re.split(r"[;/\s]+", txt.strip()) if x]
    try:
        out = [float(x.replace(",", ".")) for x in parts]
    except ValueError:
        return None
    return out or None


class DictTable(QTableWidget):
    """Editable table bound to a list of dicts. cols: [(key, label, kind, extra)] kind in num|nums|text|combo|check|ro
    (nums: a list of numbers, typed as "275; 320" — separated by ; / or spaces, comma or point as decimal mark).
    For combo, extra is a callable returning [(id, label)]. Rows with builtIn=True are read-only.
    Emits edited(row_dict, key) after a value is written into the dict.
    movable_rows: rows can be dragged by their number on the left (the bound list is reordered in place); emits moved(old, new)."""
    edited = Signal(object, str)
    moved = Signal(int, int)

    def __init__(self, cols, rows=None, readonly_key="builtIn", movable_rows=False, row_label=None):
        super().__init__()
        self.cols = cols
        self.rows = []
        self.ro_key = readonly_key
        self.movable_rows = movable_rows
        self.row_label = row_label or (lambda i: str(i + 1))
        self.setAlternatingRowColors(True)
        vh = self.verticalHeader()
        vh.setVisible(movable_rows)
        if movable_rows:
            vh.setSectionsMovable(True)
            vh.setDefaultAlignment(Qt.AlignCenter)
            vh.setCursor(Qt.OpenHandCursor)
            vh.setToolTip("Drag a row by its number to move it")
            vh.sectionMoved.connect(self._row_dragged)
        self.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.setColumnCount(len(cols))
        self.setHorizontalHeaderLabels([c[1] for c in cols])
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Interactive)
        self.itemChanged.connect(self._item_changed)
        self._building = False
        if rows is not None:
            self.set_rows(rows)

    def _cell_combo(self, items, current, d, key):
        """Combo that always fits inside its cell: it never grows wider than the column (long names are elided, the
        full name shows in the tooltip and in the drop-down list), so it cannot cover the neighbouring column."""
        cb = Combo(items, current)
        cb.setSizeAdjustPolicy(QComboBox.AdjustToMinimumContentsLengthWithIcon)
        cb.setMinimumContentsLength(8)
        cb.setMinimumWidth(0)
        cb.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Fixed)
        fm = cb.fontMetrics()
        cb.view().setMinimumWidth(max([fm.horizontalAdvance(lbl) for _k, lbl in items] + [100]) + 40)
        cb.setToolTip(cb.currentText())
        cb.picked.connect(lambda v, d=d, key=key, cb=cb: (cb.setToolTip(cb.currentText()), self._set(d, key, v)))
        return cb

    def set_rows(self, rows):
        self._building = True
        self.rows = rows
        self.setRowCount(len(rows))
        if self.movable_rows:
            self.setVerticalHeaderLabels([f"⠿ {self.row_label(i)}" for i in range(len(rows))])
        combo_w = {}
        for r, d in enumerate(rows):
            ro = bool(d.get(self.ro_key))
            for c, (key, _lbl, kind, *extra) in enumerate(self.cols):
                self.removeCellWidget(r, c)
                if kind == "combo" and not ro:
                    items = extra[0]() if extra else []
                    cb = self._cell_combo(items, dget(d, key), d, key)
                    self.setCellWidget(r, c, cb)
                    self.setItem(r, c, QTableWidgetItem(""))
                    if c not in combo_w:  # width that shows the longest choice (capped)
                        fm = cb.fontMetrics()
                        combo_w[c] = max([fm.horizontalAdvance(lbl) for _k, lbl in items] + [60]) + 44
                    continue
                if kind == "check":
                    it = QTableWidgetItem()
                    it.setFlags(Qt.ItemIsEnabled | (Qt.ItemIsUserCheckable if not ro else Qt.NoItemFlags))
                    it.setCheckState(Qt.Checked if dget(d, key) else Qt.Unchecked)
                    self.setItem(r, c, it)
                    continue
                v = dget(d, key)
                if kind == "nums":
                    v = "; ".join(fmt(x, 6) for x in (v or []))
                if kind == "combo":
                    lab = dict(extra[0]()).get(v, v) if extra else v
                    txt = "" if lab is None else str(lab)
                else:
                    txt = "" if v is None else (fmt(v, 6) if isinstance(v, (int, float)) and not isinstance(v, bool) else str(v))
                it = QTableWidgetItem(txt)
                if ro or kind == "ro":
                    it.setFlags(Qt.ItemIsEnabled | Qt.ItemIsSelectable)
                    it.setForeground(QColor(C["muted"]))
                self.setItem(r, c, it)
        self.resizeColumnsToContents()
        for c in range(self.columnCount()):
            self.setColumnWidth(c, min(max(self.columnWidth(c), combo_w.get(c, 0), 60), 360 if c in combo_w else 300))
        h = self.horizontalHeader().height() + sum(self.rowHeight(i) for i in range(min(len(rows), 14))) + 8
        self.setMinimumHeight(min(max(h, 80), 480))
        self._building = False

    def _set(self, d, key, v):
        dput(d, key, v)
        self.edited.emit(d, key)

    def _item_changed(self, it: QTableWidgetItem):
        if self._building:
            return
        r, c = it.row(), it.column()
        if r >= len(self.rows):
            return
        key, _lbl, kind, *_ = self.cols[c]
        d = self.rows[r]
        if kind == "check":
            self._set(d, key, it.checkState() == Qt.Checked)
            return
        txt = it.text().strip()
        if kind == "nums":
            v = parse_nums(txt)
            if v is None:
                self._building = True
                it.setText("; ".join(fmt(x, 6) for x in (dget(d, key) or [])))
                self._building = False
                return
        elif kind == "num":
            if txt == "":
                v = None
            else:
                try:
                    v = float(txt.replace(",", "."))
                    if v.is_integer() and isinstance(dget(d, key), int):
                        v = int(v)
                except ValueError:
                    self._building = True
                    it.setText(fmt(dget(d, key), 6) if dget(d, key) is not None else "")
                    self._building = False
                    return
        else:
            v = txt
        self._set(d, key, v)

    def _row_dragged(self, _logical, old, new):
        """A row was dropped at another place: put the header back in order, move the dict in the bound list, rebuild."""
        vh = self.verticalHeader()
        vh.blockSignals(True)
        vh.moveSection(new, old)
        vh.blockSignals(False)
        if old == new or not (0 <= old < len(self.rows)) or not (0 <= new < len(self.rows)):
            return
        self.move_row(old, new)

    def move_row(self, old, new):
        """Move row `old` to position `new` in the bound list (in place), rebuild and keep it selected."""
        d = self.rows.pop(old)
        self.rows.insert(new, d)
        self.set_rows(self.rows)
        self.selectRow(new)
        self.moved.emit(old, new)

    def selected_index(self):
        r = self.currentRow()
        return r if 0 <= r < len(self.rows) else None


# ---------------------------------------------------------------- Plotly view
PLOTLY_DIR = os.path.join(os.path.dirname(__import__("plotly").__file__), "package_data")
_SHELL = """<!doctype html><html><head><meta charset="utf-8"><script src="plotly.min.js"></script>
<style>html,body{margin:0;background:%s;overflow:hidden}#p{width:100vw;height:100vh}</style></head>
<body><div id="p"></div><script>
function render(f){try{Plotly.react('p', f.data, f.layout, {responsive:true, displaylogo:false,
 toImageButtonOptions:{format:'png', scale:2}, modeBarButtonsToRemove:['sendDataToCloud']}).catch(e=>console.error('plot failed: '+e));}
 catch(e){console.error('plot failed: '+e);}}
window.addEventListener('resize', ()=>Plotly.Plots.resize('p'));
</script></body></html>""" % C["panel"]


class _QuietPage(QWebEnginePage):
    def javaScriptConsoleMessage(self, level, msg, line, src):
        if level == QWebEnginePage.JavaScriptConsoleMessageLevel.ErrorMessageLevel:
            print(f"[plot js] {msg} ({line})")


class PlotView(QWebEngineView):
    def __init__(self, height=380):
        super().__init__()
        self.setPage(_QuietPage(self))
        self.page().setBackgroundColor(QColor(C["panel"]))
        self.settings().setAttribute(QWebEngineSettings.LocalContentCanAccessFileUrls, True)
        self.setMinimumHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self._ready = False
        self._pending = None
        self.loadFinished.connect(self._loaded)
        self.setHtml(_SHELL, QUrl.fromLocalFile(PLOTLY_DIR + os.sep))

    def _loaded(self, ok):
        self._ready = True
        if self._pending:
            self.page().runJavaScript(f"render({self._pending})")
            self._pending = None

    def show_fig(self, fig):
        from plotly.utils import PlotlyJSONEncoder
        js = fig.to_json() if hasattr(fig, "to_json") else json.dumps(fig, cls=PlotlyJSONEncoder)
        if self._ready:
            self.page().runJavaScript(f"render({js})")
        else:
            self._pending = js


def layout(title=None, x=None, y=None, height=None, legend=True, **kw):
    ax = dict(gridcolor=C["border"], zerolinecolor="#3a4252", linecolor=C["border"])
    lay = dict(template="plotly_dark", paper_bgcolor=C["panel"], plot_bgcolor=C["panel"], font=dict(color=C["text"], size=11),
               margin=dict(l=60, r=20, t=40 if title else 16, b=50), showlegend=legend,
               legend=dict(bgcolor="rgba(0,0,0,0)"), colorway=PALETTE,
               xaxis=dict(title=dict(text=x) if x else None, **ax), yaxis=dict(title=dict(text=y) if y else None, **ax))
    if title:
        lay["title"] = dict(text=title, x=0.01, font=dict(size=13))
    if height:
        lay["height"] = height
    for k, v in kw.items():
        if isinstance(v, dict) and isinstance(lay.get(k), dict):
            lay[k] = {**lay[k], **v}
        else:
            lay[k] = v
    return lay


def scene(x="x", y="y", z="z", aspect="data", **kw):
    ax = dict(gridcolor=C["border"], backgroundcolor=C["panel"], zerolinecolor="#3a4252", showbackground=True)
    return dict(xaxis=dict(title=dict(text=x), **ax), yaxis=dict(title=dict(text=y), **ax), zaxis=dict(title=dict(text=z), **ax),
                aspectmode=aspect, bgcolor=C["panel"], **kw)


# ---------------------------------------------------------------- page base
class Page(QScrollArea):
    """Scrollable page. Subclasses build widgets into self.body and implement refresh().
    refresh() runs when the page is shown and (debounced) when the project changes while it is visible."""
    title = "Page"
    wiki = None

    def __init__(self, store: Store, nav=None):
        super().__init__()
        self.store = store
        self.nav = nav
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.NoFrame)
        inner = QWidget()
        inner.setObjectName("page")
        self.body = QVBoxLayout(inner)
        self.body.setContentsMargins(22, 16, 22, 22)
        self.body.setSpacing(10)
        head = QHBoxLayout()
        h1 = QLabel(self.title)
        h1.setObjectName("h1")
        head.addWidget(h1)
        head.addStretch(1)
        if self.wiki and nav:
            head.addWidget(button("📖 Theory", lambda: nav("wiki", self.wiki)))
        self.body.addLayout(head)
        self.error = ErrorLabel()
        self.body.addWidget(self.error)
        self.setWidget(inner)
        self._dirty = True
        self._t = QTimer(self, singleShot=True, interval=120)
        self._t.timeout.connect(self._do_refresh)
        store.changed.connect(self._on_changed)
        self.build()

    def build(self):
        pass

    def refresh(self):
        pass

    def add(self, w, stretch=0):
        self.body.addWidget(w, stretch)
        return w

    def _on_changed(self, source=None):
        if self.isVisible():
            self._t.start()
        else:
            self._dirty = True

    def showEvent(self, e):
        super().showEvent(e)
        if self._dirty:
            self._t.start(10)

    def schedule(self):
        self._t.start()

    def _do_refresh(self):
        self._dirty = False
        try:
            self.error.show_error(None)
            self.refresh()
        except Exception as e:  # keep the page alive and show the problem
            traceback.print_exc()
            self.error.show_error(e)

    # handy lists for pickers
    def lam_items(self):
        return [(l["id"], l["name"]) for l in self.store.p["laminates"]]

    def sw_items(self):
        return [(s["id"], s["name"]) for s in self.store.p["sandwiches"]]

    def core_items(self):
        return [(c["id"], c["name"]) for c in self.store.p["cores"]]

    def ply_items(self):
        return [(c["id"], c["name"]) for c in self.store.p["plies"]]


def exportable(parent, default_name, headers, rows, delimiter=","):
    """Ask for a file name and write rows as CSV. Cells may be (text, tone) tuples."""
    import csv
    from PySide6.QtWidgets import QFileDialog
    path, _ = QFileDialog.getSaveFileName(parent, "Export CSV", default_name, "CSV (*.csv)")
    if not path:
        return None
    with open(path, "w", newline="", encoding="utf-8") as fh:
        w = csv.writer(fh, delimiter=delimiter)
        w.writerow(headers)
        for r in rows:
            w.writerow([c[0] if isinstance(c, tuple) else c for c in r])
    return path


def tabs(*pairs):
    t = QTabWidget()
    for w, name in pairs:
        t.addTab(w, name)
    return t


def vbox(*widgets, margins=0):
    w = QWidget()
    l = QVBoxLayout(w)
    l.setContentsMargins(margins, margins, margins, margins)
    l.setSpacing(10)
    for x in widgets:
        if isinstance(x, QWidget):
            l.addWidget(x)
        elif x == "stretch":
            l.addStretch(1)
    return w


def hbox(*widgets, stretches=None):
    w = QWidget()
    l = QHBoxLayout(w)
    l.setContentsMargins(0, 0, 0, 0)
    l.setSpacing(12)
    for i, x in enumerate(widgets):
        l.addWidget(x, stretches[i] if stretches else 0)
    return w
