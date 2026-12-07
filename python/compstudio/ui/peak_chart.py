"""Perimeter shear: parsed points (all real peaks included) with the 1st and 2nd peak marked by hand.

PeakChart is a native widget (clicks go straight to Python): choose which peak to mark, click a parsed point,
← / → move the mark one parsed point (Shift: 10), the mouse wheel zooms, double-click resets the zoom.
save_matplotlib / csv_rows export the same chart (light, report-ready) and the parsed points.
"""
from __future__ import annotations

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QWidget

from .common import C

COL1, COL2 = "#f3b24a", "#ff5c8a"  # 1st / 2nd peak


class PeakChart(QWidget):
    marked = Signal(str, int)  # ("p1" | "p2", index into the stored curve)

    def __init__(self, height=460):
        super().__init__()
        self.setMinimumHeight(height)
        self.setFocusPolicy(Qt.StrongFocus)
        self.info = None
        self.which = "p1"
        self.view = None
        self.hover = None
        self.setMouseTracking(True)

    def set_info(self, info):
        same = self.info is not None and info is not None and self.info.get("name") == info.get("name") and len(self.info["d"]) == len(info["d"])
        self.info = info
        if not same:
            self.view = None
        self.update()

    def set_which(self, which):
        self.which = which
        self.update()

    # ---- geometry
    def _area(self):
        return QRectF(62, 34, max(self.width() - 80, 10), max(self.height() - 74, 10))

    def _ranges(self):
        d, P = self.info["d"], self.info["P"]
        x0, x1 = self.view or (min(0.0, float(d.min())), float(d.max()))
        if x1 <= x0:
            x1 = x0 + 1.0
        Pmax = float(P.max()) or 1.0
        Pmin = float(P.min())
        return x0, x1, (Pmin if Pmin < -0.02 * Pmax else 0.0), Pmax * 1.08  # ignore tiny negative noise at the start

    def _map(self):
        a = self._area()
        x0, x1, y0, y1 = self._ranges()
        return (lambda x: a.left() + (x - x0) / (x1 - x0) * a.width(), lambda y: a.bottom() - (y - y0) / (y1 - y0) * a.height())

    def _nearest_parsed(self, pos):
        X, Y = self._map()
        inf = self.info
        sx, sy = X(inf["pd"]), Y(inf["pP"])
        x0, x1, _y0, _y1 = self._ranges()
        vis = (inf["pd"] >= x0) & (inf["pd"] <= x1)
        dist = np.where(vis, (sx - pos.x()) ** 2 + (sy - pos.y()) ** 2, np.inf)
        return int(inf["idx"][int(np.argmin(dist))])

    # ---- painting
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(C["panel2"]))
        f = QFont(self.font())
        f.setPointSizeF(8.5)
        p.setFont(f)
        inf = self.info
        if inf is None:
            p.setPen(QColor(C["muted"]))
            p.drawText(self.rect(), Qt.AlignCenter, "No perimeter shear curve for this panel.")
            p.end()
            return
        a = self._area()
        X, Y = self._map()
        x0, x1, y0, y1 = self._ranges()
        p.setPen(QPen(QColor(C["border"]), 1))
        p.drawRect(a)
        p.setPen(QColor(C["muted"]))
        for k in range(6):
            xv = x0 + (x1 - x0) * k / 5
            yv = y0 + (y1 - y0) * k / 5
            p.setPen(QPen(QColor(C["border"]), 1))
            p.drawLine(QPointF(X(xv), a.top()), QPointF(X(xv), a.bottom()))
            p.drawLine(QPointF(a.left(), Y(yv)), QPointF(a.right(), Y(yv)))
            p.setPen(QColor(C["muted"]))
            p.drawText(QRectF(X(xv) - 40, a.bottom() + 3, 80, 14), Qt.AlignHCenter, f"{xv:.3g}")
            p.drawText(QRectF(0, Y(yv) - 7, 56, 14), Qt.AlignRight | Qt.AlignVCenter, f"{yv / 1000:.3g}")
        p.drawText(QRectF(a.left(), a.bottom() + 18, a.width(), 14), Qt.AlignHCenter, "displacement (mm, raw)")
        p.drawText(QRectF(2, a.top() - 22, 58, 14), Qt.AlignRight, "P (kN)")
        p.setClipRect(a.adjusted(-8, -8, 8, 8))
        d, P = inf["d"], inf["P"]
        p.setPen(QPen(QColor(255, 255, 255, 70), 1))
        step = max(1, len(d) // 3000)
        p.drawPolyline(QPolygonF([QPointF(X(d[i]), Y(P[i])) for i in range(0, len(d), step)]))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(C["accent"]))
        for x, y in zip(inf["pd"], inf["pP"]):
            if x0 <= x <= x1:
                p.drawEllipse(QPointF(X(x), Y(y)), 2.2, 2.2)
        # every real peak the parsing kept
        p.setBrush(Qt.NoBrush)
        p.setPen(QPen(QColor(C["text"]), 1))
        for k in inf["peaks"]:
            p.drawEllipse(QPointF(X(d[k]), Y(P[k])), 5, 5)
        # automatic suggestion (dashed) where not marked, marked peaks filled
        for key, col, lbl, n in (("p1", COL1, "1st peak", 0), ("p2", COL2, "2nd peak", 1)):
            i = inf["marked"][n] if inf["marked"][n] is not None else inf["auto"][n]
            if i is None:
                continue
            hand = inf["marked"][n] is not None
            pt = QPointF(X(d[i]), Y(P[i]))
            p.setPen(QPen(QColor(col), 1.2, Qt.SolidLine if hand else Qt.DashLine))
            p.drawLine(QPointF(pt.x(), a.bottom()), QPointF(pt.x(), pt.y()))
            p.setPen(QPen(QColor("#ffffff") if hand else QColor(col), 2))
            p.setBrush(QColor(col) if hand else Qt.NoBrush)
            p.drawEllipse(pt, 7 if key == self.which else 6, 7 if key == self.which else 6)
            p.setBrush(Qt.NoBrush)
            p.setPen(QColor(col))
            txt = f"{lbl} {P[i] / 1000:.2f} kN @ {d[i]:.2f} mm" + ("" if hand else " (auto)")
            p.drawText(QRectF(pt.x() - 110, pt.y() - 24, 220, 16), Qt.AlignHCenter, txt)
        if self.hover is not None:
            p.setPen(QPen(QColor(C["text"]), 1, Qt.DotLine))
            p.drawEllipse(QPointF(X(d[self.hover]), Y(P[self.hover])), 9, 9)
        p.setClipping(False)
        p.setPen(QColor(COL1 if self.which == "p1" else COL2))
        p.drawText(QRectF(a.left(), 4, a.width(), 16), Qt.AlignLeft,
                   f"Click a parsed point to mark the {'1st' if self.which == 'p1' else '2nd'} peak · ← → move it · wheel zooms · double-click resets")
        p.end()

    # ---- interaction
    def mousePressEvent(self, e):
        if self.info is not None and e.button() == Qt.LeftButton and self._area().adjusted(-8, -8, 8, 8).contains(e.position()):
            self.setFocus()
            self.marked.emit(self.which, self._nearest_parsed(e.position()))

    def mouseMoveEvent(self, e):
        if self.info is None:
            return
        h = self._nearest_parsed(e.position()) if self._area().contains(e.position()) else None
        if h != self.hover:
            self.hover = h
            self.update()

    def mouseDoubleClickEvent(self, _e):
        self.view = None
        self.update()

    def wheelEvent(self, e):
        if self.info is None:
            return
        a = self._area()
        x0, x1, _y0, _y1 = self._ranges()
        xm = x0 + (e.position().x() - a.left()) / a.width() * (x1 - x0)
        k = 0.8 if e.angleDelta().y() > 0 else 1.25
        lo, hi = min(0.0, float(self.info["d"].min())), float(self.info["d"].max())
        n0, n1 = xm - (xm - x0) * k, xm + (x1 - xm) * k
        self.view = None if n1 - n0 >= hi - lo else (max(n0, lo), min(n1, hi))
        self.update()

    def keyPressEvent(self, e):
        if self.info is None or e.key() not in (Qt.Key_Left, Qt.Key_Right):
            return super().keyPressEvent(e)
        n = 0 if self.which == "p1" else 1
        cur = self.info["marked"][n] if self.info["marked"][n] is not None else self.info["auto"][n]
        idx = list(self.info["idx"])
        if cur is None:
            return
        j = min(range(len(idx)), key=lambda j: abs(idx[j] - cur))
        j += (10 if e.modifiers() & Qt.ShiftModifier else 1) * (1 if e.key() == Qt.Key_Right else -1)
        self.marked.emit(self.which, int(idx[min(max(j, 0), len(idx) - 1)]))


def peak_lines(info, th=None) -> list[str]:
    out = []
    for n, lbl in ((0, "1st peak"), (1, "2nd peak")):
        i = info["marked"][n] if info["marked"][n] is not None else info["auto"][n]
        if i is None:
            out.append(f"{lbl}: —")
            continue
        out.append(f"{lbl}: P = {info['P'][i]:.0f} N at δ = {info['d'][i]:.3f} mm" + (" (marked by hand)" if info["marked"][n] is not None else " (automatic)"))
    if th:
        i = info["marked"][0] if info["marked"][0] is not None else info["auto"][0]
        out.append(f"theory (loaded skin) {th['P_first']:.0f} N → 1st peak / theory = {info['P'][i] / th['P_first']:.3f}")
    out.append(f"{info['n']} parsed points, all {len(info['peaks'])} real peaks included; max load {info['P'].max():.0f} N")
    return out


def save_matplotlib(info, path, th=None, dpi=200):
    """Report chart (light theme): curve, parsed points, the 1st and 2nd peak, and a box reading out the two peaks.
    Marked and automatic peaks look the same here (the report shows the result, not how it was chosen)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 5), dpi=dpi)
    d, P = info["d"], info["P"]
    ax.plot(d, P / 1000, color="#9aa3b2", lw=0.8, label="recorded curve", zorder=1)
    ax.plot(info["pd"], info["pP"] / 1000, "o", ms=2.4, color="#2f6fdb", label=f"{info['n']} parsed points", zorder=2)
    box = []
    for n, col, lbl in ((0, "#e08a00", "1st peak"), (1, "#d6336c", "2nd peak")):
        i = info["marked"][n] if info["marked"][n] is not None else info["auto"][n]
        if i is None:
            continue
        ax.plot([d[i]], [P[i] / 1000], "o", ms=9, color=col, mew=1.8, zorder=4, label=f"{lbl}: {P[i] / 1000:.2f} kN")
        ax.axvline(d[i], color=col, lw=0.8, zorder=0)
        box.append(f"{lbl}: P = {P[i]:.0f} N at δ = {d[i]:.3f} mm")
    ax.set_xlabel("displacement (mm, raw)")
    ax.set_ylabel("load (kN)")
    ax.set_title(f"{info['name']} — perimeter shear: parsed points and peaks", fontsize=11)
    ax.grid(True, color="#e3e6eb", lw=0.6)
    ax.legend(loc="upper left", fontsize=7.5, frameon=False)
    if box:
        ax.text(0.99, 0.02, "\n".join(box), transform=ax.transAxes, ha="right", va="bottom", fontsize=7.5,
                family="monospace", bbox=dict(boxstyle="round", fc="white", ec="#c8ccd4"))
    fig.tight_layout()
    fig.savefig(path, facecolor="white")
    plt.close(fig)


def csv_rows(info, d_zero: bool = False):
    """Two columns per parsed point: load in kN from the first recorded point and the raw displacement in mm (with d_zero,
    set per test, shifted to start at 0), decimal comma (written with ';'), like the 3PB picked-points export."""
    d, P = np.asarray(info["d"], float), np.asarray(info["P"], float)
    ok = np.isfinite(d) & np.isfinite(P)
    p0 = float(P[ok][0]) if ok.any() else 0.0
    s = float(d[ok][0]) if d_zero and ok.any() else 0.0
    c = lambda v: f"{v:.6g}".replace(".", ",")
    return [[c((P[i] - p0) / 1000), c(d[i] - s)] for i in info["idx"]]
