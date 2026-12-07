"""2D editors of the simplified monocoque: top view (x–y) and side view (x–z) with draggable handles.

Both views paint straight from the monocoque dict, so an edit in one shows in the other while dragging.
Both:      drag ● (station x), ◆ (torque points), ▼ (bending load); double-click to add a station;
           right-click for bulkheads, open/closed top, deleting and placing the loads; Delete removes the selected station.
Top view:  □ top width, ■ floor width (both sides together).
Side view: ■ floor height (top stays), □ top height.
"""
from __future__ import annotations

import copy
import math

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QBrush, QColor, QFont, QPainter, QPen, QPolygonF
from PySide6.QtWidgets import QMenu, QSizePolicy, QWidget

from .common import C, PALETTE

MIN_GAP = 10.0  # mm between stations / torque points
MIN_DIM = 20.0  # mm smallest width or height


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool)


# ---------------------------------------------------------------- model edits (pure, on the monocoque dict)
def insert_station(m: dict, x: float) -> int | None:
    """Add a station at x (interpolated between its neighbours, or a copy of the end station). Returns its index."""
    st, segs = m["stations"], m["segments"]
    if any(abs(s["x"] - x) < MIN_GAP for s in st):
        return None
    k = sum(1 for s in st if s["x"] < x)
    if 0 < k < len(st):
        a, b = st[k - 1], st[k]
        f = (x - a["x"]) / (b["x"] - a["x"])
        new = {key: round(a[key] + (b[key] - a[key]) * f, 1) if _num(a[key]) else a[key] for key in a}
        seg_new, seg_at = copy.deepcopy(segs[k - 1]), k
        seg_new["name"] = segs[k - 1]["name"] + " b"
    else:
        new = copy.deepcopy(st[0] if k == 0 else st[-1])
        seg_new = copy.deepcopy(segs[0] if k == 0 else segs[-1])
        seg_new["name"] = f"Segment {len(segs) + 1}"
        seg_at = 0 if k == 0 else len(segs)
    new["x"] = float(x)
    new["name"] = f"Station {len(st) + 1}"
    st.insert(k, new)
    segs.insert(seg_at, seg_new)
    for bh in m.get("bulkheads", []):
        if bh["station"] >= k:
            bh["station"] += 1
    clamp_loads(m)
    return k


def delete_station(m: dict, i: int) -> bool:
    if len(m["stations"]) <= 2 or not 0 <= i < len(m["stations"]):
        return False
    del m["stations"][i]
    del m["segments"][min(i, len(m["segments"]) - 1)]
    m["bulkheads"] = [b | {"station": b["station"] - (1 if b["station"] > i else 0)} for b in m["bulkheads"] if b["station"] != i]
    clamp_loads(m)
    return True


def clamp_loads(m: dict):
    """Keep the torque points and the bending load on the tub, front ahead of rear."""
    x0, x1 = m["stations"][0]["x"], m["stations"][-1]["x"]
    xf = min(max(float(m.get("frontTorqueX", x0)), x0), x1)
    xr = min(max(float(m.get("rearTorqueX", x1)), x0), x1)
    if xr - xf < MIN_GAP:
        xf, xr = x0, x1
    m["frontTorqueX"], m["rearTorqueX"] = xf, xr
    m["bendLoadX"] = min(max(float(m.get("bendLoadX", (xf + xr) / 2)), xf), xr)


def segment_at(m: dict, x: float) -> int | None:
    st = m["stations"]
    for i in range(len(st) - 1):
        if st[i]["x"] <= x <= st[i + 1]["x"]:
            return i
    return None


# ---------------------------------------------------------------- widget
class TubSketch(QWidget):
    edited = Signal()  # an edit is finished (drag released, station added, menu action)
    moving = Signal()  # live drag (repaint the other view)
    picked = Signal(int)  # station selected

    def __init__(self, mode: str, get_m, height=330):
        super().__init__()
        assert mode in ("xy", "xz")
        self.mode, self.get_m = mode, get_m
        self.sel = 0
        self.drag = None
        self.hover = None
        self._bounds = None
        self.setMinimumHeight(height)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        self.setMouseTracking(True)
        self.setFocusPolicy(Qt.ClickFocus)

    # -------- public
    def set_selected(self, i):
        n = len(self.get_m()["stations"])
        self.sel = min(max(int(i), 0), n - 1)
        self.update()

    def reset_view(self):
        self._bounds = None
        self.update()

    # -------- geometry helpers
    def _wmax(self, m):
        return max(max(s["wBot"], s["wTop"]) for s in m["stations"])

    def _ztop(self, m):
        return max(s["z0"] + s["h"] for s in m["stations"])

    def _span(self, s):
        """(low, high) of a station across the view: ±half width (top view) or floor to top (side view)."""
        if self.mode == "xy":
            w = max(s["wBot"], s["wTop"]) / 2
            return -w, w
        return s["z0"], s["z0"] + s["h"]

    def _world_bounds(self, m):
        if self.drag and self._bounds:  # no rescaling while dragging
            return self._bounds
        xs = [s["x"] for s in m["stations"]]
        L = max(xs) - min(xs) or 1.0
        if self.mode == "xy":
            W = self._wmax(m)
            b = (min(xs) - 0.06 * L, max(xs) + 0.06 * L, -W / 2 - 0.30 * W, W / 2 + 0.34 * W)
        else:
            Z = self._ztop(m)
            b = (min(xs) - 0.06 * L, max(xs) + 0.06 * L, -0.36 * Z, 1.40 * Z)
        self._bounds = b
        return b

    def _xf(self, m):
        u0, u1, v0, v1 = self._world_bounds(m)
        pl, pr, pt, pb = 46, 14, 26, 30
        w, h = max(self.width() - pl - pr, 10), max(self.height() - pt - pb, 10)
        s = min(w / (u1 - u0), h / (v1 - v0))
        ox = pl + (w - s * (u1 - u0)) / 2
        oy = pt + (h - s * (v1 - v0)) / 2
        return s, ox - u0 * s, oy + v1 * s  # screen = (a + s·u, b − s·v)

    def _to_s(self, m, u, v):
        s, a, b = self._xf(m)
        return QPointF(a + s * u, b - s * v)

    def _to_w(self, m, p):
        s, a, b = self._xf(m)
        return (p.x() - a) / s, (b - p.y()) / s

    def _marker_v(self, m, kind="T"):
        if self.mode == "xz":
            Z = self._ztop(m)
            return -0.16 * Z if kind == "T" else 1.22 * Z
        W = self._wmax(m)
        return -W / 2 - 0.16 * W if kind == "T" else W / 2 + 0.2 * W

    def _handles(self, m):
        """[(kind, index, u, v)] in world coordinates."""
        out = []
        st = m["stations"]
        for i, s in enumerate(st):
            if self.mode == "xy":
                out += [("x", i, s["x"], 0.0), ("wTop", i, s["x"], s["wTop"] / 2), ("wBot", i, s["x"], -s["wBot"] / 2)]
            else:
                out += [("x", i, s["x"], s["z0"] + s["h"] / 2), ("zTop", i, s["x"], s["z0"] + s["h"]), ("z0", i, s["x"], s["z0"])]
        vm = self._marker_v(m)
        out += [("tf", 0, m["frontTorqueX"], vm), ("tr", 0, m["rearTorqueX"], vm), ("P", 0, m["bendLoadX"], self._marker_v(m, "P"))]
        return out

    def _hit(self, m, pos, r=8):
        best, bd = None, r
        for hd in self._handles(m):
            p = self._to_s(m, hd[2], hd[3])
            d = math.hypot(p.x() - pos.x(), p.y() - pos.y())
            if d <= bd:
                best, bd = hd, d
        return best

    def _station_near(self, m, pos, r=6):
        u, v = self._to_w(m, pos)
        s, _a, _b = self._xf(m)
        best, bd = None, r / s
        for i, st in enumerate(m["stations"]):
            lo, hi = self._span(st)
            if abs(st["x"] - u) <= bd and lo - r / s <= v <= hi + r / s:
                best, bd = i, abs(st["x"] - u)
        return best

    # -------- painting
    def paintEvent(self, _e):
        m = self.get_m()
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(C["panel"]))
        if len(m.get("stations", [])) < 2:
            p.end()
            return
        f = QFont(self.font())
        f.setPointSizeF(8)
        p.setFont(f)
        self._grid(p, m)
        if self.mode == "xy":
            self._paint_xy(p, m)
        else:
            self._paint_xz(p, m)
        self._paint_loads(p, m)
        p.end()

    def _grid(self, p, m):
        u0, u1, v0, v1 = self._world_bounds(m)
        s, _a, _b = self._xf(m)
        step = next((g for g in (10, 20, 25, 50, 100, 200, 250, 500, 1000) if g * s >= 45), 1000)
        pen = QPen(QColor(C["border"]), 1)
        p.setPen(pen)
        muted = QColor(C["muted"])
        u = math.ceil(u0 / step) * step
        while u <= u1:
            a, b = self._to_s(m, u, v0), self._to_s(m, u, v1)
            p.setPen(pen); p.drawLine(a, b)
            p.setPen(muted); p.drawText(QPointF(a.x() - 14, self.height() - 16), f"{u + 0:g}")
            u += step
        v = math.ceil(v0 / step) * step
        while v <= v1:
            a, b = self._to_s(m, u0, v), self._to_s(m, u1, v)
            p.setPen(pen); p.drawLine(a, b)
            p.setPen(muted); p.drawText(QRectF(0, a.y() - 7, 40, 14), Qt.AlignRight | Qt.AlignVCenter, f"{(-v if self.mode == 'xy' else v) + 0:g}")
            v += step
        p.setPen(muted)
        hu, hv = ("x (mm, rearward)", "top view · y (mm, + = left)" if self.mode == "xy" else "side view · z (mm, up)")
        p.drawText(QRectF(0, self.height() - 14, self.width() - 8, 14), Qt.AlignRight | Qt.AlignVCenter, hu)
        p.drawText(QPointF(4, 12), hv)

    def _handle(self, p, pt, shape, col, active):
        r = 6 if active else 4.5
        p.setPen(QPen(QColor(col), 1.6))
        p.setBrush(QBrush(QColor(col)) if shape in ("dot", "fsq", "dia", "tri") else Qt.NoBrush)
        if shape in ("dot", "ring"):
            p.drawEllipse(pt, r, r)
        elif shape in ("sq", "fsq"):
            p.drawRect(QRectF(pt.x() - r, pt.y() - r, 2 * r, 2 * r))
        elif shape == "dia":
            p.drawPolygon(QPolygonF([QPointF(pt.x(), pt.y() - r - 1), QPointF(pt.x() + r + 1, pt.y()), QPointF(pt.x(), pt.y() + r + 1), QPointF(pt.x() - r - 1, pt.y())]))
        elif shape == "tri":
            p.drawPolygon(QPolygonF([QPointF(pt.x() - r, pt.y() - r), QPointF(pt.x() + r, pt.y() - r), QPointF(pt.x(), pt.y() + r)]))
        p.setBrush(Qt.NoBrush)

    def _is_active(self, kind, idx):
        for h in (self.drag, self.hover):
            if h and h[0] == kind and h[1] == idx:
                return True
        return False

    def _paint_xy(self, p, m):
        st, segs = m["stations"], m["segments"]
        S = lambda u, v: self._to_s(m, u, v)
        acc = QColor(C["accent"])
        # segment fills: closed = top outline, open = floor outline with the cockpit opening
        for i, sg in enumerate(segs):
            a, b = st[i], st[i + 1]
            closed = bool(sg.get("top"))
            if closed:
                poly = [S(a["x"], a["wTop"] / 2), S(b["x"], b["wTop"] / 2), S(b["x"], -b["wTop"] / 2), S(a["x"], -a["wTop"] / 2)]
                c = QColor(acc); c.setAlpha(55)
            else:
                poly = [S(a["x"], a["wBot"] / 2), S(b["x"], b["wBot"] / 2), S(b["x"], -b["wBot"] / 2), S(a["x"], -a["wBot"] / 2)]
                c = QColor(C["muted"]); c.setAlpha(22)
            p.setPen(Qt.NoPen); p.setBrush(c); p.drawPolygon(QPolygonF(poly)); p.setBrush(Qt.NoBrush)
            mid = S((a["x"] + b["x"]) / 2, 0)
            wpx = S(b["x"], 0).x() - S(a["x"], 0).x() - 12
            p.setPen(QColor(C["text"] if closed else C["muted"]))
            if wpx > 24:
                fm = p.fontMetrics()
                p.drawText(QRectF(mid.x() - wpx / 2, mid.y() - 22, wpx, 14), Qt.AlignCenter, fm.elidedText(sg["name"], Qt.ElideRight, int(wpx)))
                p.drawText(QRectF(mid.x() - wpx / 2, mid.y() + 8, wpx, 14), Qt.AlignCenter, fm.elidedText("closed" if closed else "open", Qt.ElideRight, int(wpx)))
            rim = float(sg.get("rim") or 0)
            if not closed and rim > 0:
                p.setPen(QPen(QColor(C["muted"]), 1, Qt.DotLine))
                for sgn in (1, -1):
                    p.drawLine(S(a["x"], sgn * (a["wTop"] / 2 - rim)), S(b["x"], sgn * (b["wTop"] / 2 - rim)))
        # outlines: floor solid, top dashed
        p.setPen(QPen(QColor(C["text"]), 1.4))
        for sgn in (1, -1):
            p.drawPolyline(QPolygonF([S(s["x"], sgn * s["wBot"] / 2) for s in st]))
        p.setPen(QPen(QColor(C["text"]), 1.2, Qt.DashLine))
        for sgn in (1, -1):
            p.drawPolyline(QPolygonF([S(s["x"], sgn * s["wTop"] / 2) for s in st]))
        # bulkheads
        p.setPen(QPen(QColor(PALETTE[4]), 5, Qt.SolidLine, Qt.FlatCap))
        for bh in m.get("bulkheads", []):
            if 0 <= bh["station"] < len(st):
                s = st[bh["station"]]
                p.drawLine(S(s["x"], -s["wBot"] / 2), S(s["x"], s["wBot"] / 2))
        # stations
        for i, s in enumerate(st):
            w = max(s["wBot"], s["wTop"]) / 2
            on = i == self.sel
            p.setPen(QPen(acc if on else QColor(C["muted"]), 2 if on else 1))
            p.drawLine(S(s["x"], -w), S(s["x"], w))
            top = S(s["x"], w)
            p.setPen(acc if on else QColor(C["muted"]))
            p.drawText(QRectF(top.x() - 40, top.y() - 22, 80, 14), Qt.AlignCenter, str(i))
            self._handle(p, S(s["x"], 0), "dot", C["accent"] if on else C["text"], self._is_active("x", i))
            self._handle(p, S(s["x"], s["wTop"] / 2), "sq", C["text"], self._is_active("wTop", i))
            self._handle(p, S(s["x"], -s["wBot"] / 2), "fsq", C["text"], self._is_active("wBot", i))

    def _paint_loads(self, p, m):
        S = lambda u, v: self._to_s(m, u, v)
        vm = self._marker_v(m)
        if self.mode == "xy":
            lo_t, hi_p = self._wmax(m) / 2, -self._wmax(m) / 2  # torque line runs up to the far side, load line down to the near side
        else:
            lo_t, hi_p = self._ztop(m), 0.0
        vp = self._marker_v(m, "P")
        for kind, x, col, lbl in (("tf", m["frontTorqueX"], C["warn"], "⟳ T front"), ("tr", m["rearTorqueX"], C["warn"], "⟳ T rear"),
                                  ("P", m["bendLoadX"], C["bad"], "▼ P bending")):
            v = vp if kind == "P" else vm
            p.setPen(QPen(QColor(col), 1.2, Qt.DashLine))
            p.drawLine(S(x, v), S(x, hi_p if kind == "P" else lo_t))
            pt = S(x, v)
            self._handle(p, pt, "tri" if kind == "P" else "dia", col, self._is_active(kind, 0))
            p.setPen(QColor(col))
            dy = 8 if kind != "P" else -24
            p.drawText(QRectF(pt.x() - 70, pt.y() + dy, 140, 14), Qt.AlignCenter, f"{lbl}  {x:g}")
        a, b = S(m["frontTorqueX"], vm), S(m["rearTorqueX"], vm)
        p.setPen(QPen(QColor(C["warn"]), 1))
        p.drawLine(a, b)
        p.drawText(QRectF((a.x() + b.x()) / 2 - 80, a.y() - 17, 160, 14), Qt.AlignCenter,
                   f"torque span {m['rearTorqueX'] - m['frontTorqueX']:g} mm")

    def _paint_xz(self, p, m):
        st, segs = m["stations"], m["segments"]
        S = lambda u, v: self._to_s(m, u, v)
        acc = QColor(C["accent"])
        u0, u1, _v0, _v1 = self._world_bounds(m)
        p.setPen(QPen(QColor(C["muted"]), 2))
        p.drawLine(S(u0, 0), S(u1, 0))
        p.drawText(S(u0, 0) + QPointF(4, 12), "ground")
        for i, sg in enumerate(segs):
            a, b = st[i], st[i + 1]
            closed = bool(sg.get("top"))
            poly = [S(a["x"], a["z0"]), S(b["x"], b["z0"]), S(b["x"], b["z0"] + b["h"]), S(a["x"], a["z0"] + a["h"])]
            c = QColor(acc) if closed else QColor(C["muted"])
            c.setAlpha(55 if closed else 22)
            p.setPen(Qt.NoPen); p.setBrush(c); p.drawPolygon(QPolygonF(poly)); p.setBrush(Qt.NoBrush)
            # top edge: solid for a closed top, dashed for the open cockpit
            p.setPen(QPen(QColor(C["text"]), 1.4, Qt.SolidLine if closed else Qt.DashLine))
            p.drawLine(poly[3], poly[2])
            p.setPen(QPen(QColor(C["text"]), 1.4))
            p.drawLine(poly[0], poly[1])
            mid = S((a["x"] + b["x"]) / 2, (a["z0"] + b["z0"] + (a["h"] + b["h"]) / 2) / 2)
            wpx = S(b["x"], 0).x() - S(a["x"], 0).x() - 12
            p.setPen(QColor(C["text"] if closed else C["muted"]))
            if wpx > 24:
                fm = p.fontMetrics()
                p.drawText(QRectF(mid.x() - wpx / 2, mid.y() - 22, wpx, 14), Qt.AlignCenter, fm.elidedText(sg["name"], Qt.ElideRight, int(wpx)))
                p.drawText(QRectF(mid.x() - wpx / 2, mid.y() + 8, wpx, 14), Qt.AlignCenter, fm.elidedText("closed" if closed else "open", Qt.ElideRight, int(wpx)))
        p.setPen(QPen(QColor(PALETTE[4]), 5, Qt.SolidLine, Qt.FlatCap))
        for bh in m.get("bulkheads", []):
            if 0 <= bh["station"] < len(st):
                s = st[bh["station"]]
                p.drawLine(S(s["x"], s["z0"]), S(s["x"], s["z0"] + s["h"]))
        for i, s in enumerate(st):
            on = i == self.sel
            top = s["z0"] + s["h"]
            p.setPen(QPen(acc if on else QColor(C["muted"]), 2 if on else 1))
            p.drawLine(S(s["x"], s["z0"]), S(s["x"], top))
            pt = S(s["x"], top)
            p.setPen(acc if on else QColor(C["muted"]))
            p.drawText(QRectF(pt.x() - 40, pt.y() - 22, 80, 14), Qt.AlignCenter, str(i))
            self._handle(p, S(s["x"], s["z0"] + s["h"] / 2), "dot", C["accent"] if on else C["text"], self._is_active("x", i))
            self._handle(p, pt, "sq", C["text"], self._is_active("zTop", i))
            self._handle(p, S(s["x"], s["z0"]), "fsq", C["text"], self._is_active("z0", i))
        s = st[min(self.sel, len(st) - 1)]
        p.setPen(QColor(C["accent"]))
        p.drawText(QPointF(48, 26), f"Station {self.sel}: {s['name']}   x {s['x']:g} · floor z {s['z0']:g} · height {s['h']:g} · top z {s['z0'] + s['h']:g} mm")

    # -------- interaction
    def _step(self, e):
        return 1.0 if e.modifiers() & Qt.ShiftModifier else 5.0

    def mousePressEvent(self, e):
        m = self.get_m()
        if e.button() != Qt.LeftButton:
            return
        h = self._hit(m, e.position())
        if h:
            self.drag = h
            if h[0] in ("x", "wTop", "wBot", "zTop", "z0") and h[1] != self.sel:
                self.sel = h[1]
                self.picked.emit(self.sel)
            self.update()
            return
        i = self._station_near(m, e.position())
        if i is not None and i != self.sel:
            self.sel = i
            self.picked.emit(i)
            self.update()

    def mouseMoveEvent(self, e):
        m = self.get_m()
        if not self.drag:
            h = self._hit(m, e.position())
            if h != self.hover:
                self.hover = h
                self.setCursor(Qt.SizeAllCursor if h else Qt.ArrowCursor)
                self.update()
            return
        u, v = self._to_w(m, e.position())
        step = self._step(e)
        sn = lambda x: round(x / step) * step
        kind, idx = self.drag[0], self.drag[1]
        st = m["stations"]
        if kind == "x":
            lo = st[idx - 1]["x"] + MIN_GAP if idx > 0 else -1e9
            hi = st[idx + 1]["x"] - MIN_GAP if idx < len(st) - 1 else 1e9
            st[idx]["x"] = float(min(max(sn(u), lo), hi))
        elif kind == "wTop":
            st[idx]["wTop"] = float(max(sn(2 * abs(v)), MIN_DIM))
        elif kind == "wBot":
            st[idx]["wBot"] = float(max(sn(2 * abs(v)), MIN_DIM))
        elif kind == "tf":
            m["frontTorqueX"] = float(min(max(sn(u), st[0]["x"]), m["rearTorqueX"] - MIN_GAP))
            m["bendLoadX"] = min(max(m["bendLoadX"], m["frontTorqueX"]), m["rearTorqueX"])
        elif kind == "tr":
            m["rearTorqueX"] = float(min(max(sn(u), m["frontTorqueX"] + MIN_GAP), st[-1]["x"]))
            m["bendLoadX"] = min(max(m["bendLoadX"], m["frontTorqueX"]), m["rearTorqueX"])
        elif kind == "P":
            m["bendLoadX"] = float(min(max(sn(u), m["frontTorqueX"]), m["rearTorqueX"]))
        elif kind == "z0":
            s = st[idx]
            top = s["z0"] + s["h"]
            s["z0"] = float(min(max(sn(v), 0.0), top - MIN_DIM))
            s["h"] = float(top - s["z0"])
        elif kind == "zTop":
            s = st[idx]
            s["h"] = float(max(sn(v) - s["z0"], MIN_DIM))
        self.update()
        self.moving.emit()

    def mouseReleaseEvent(self, e):
        if self.drag:
            self.drag = None
            self._bounds = None
            self.update()
            self.edited.emit()

    def mouseDoubleClickEvent(self, e):
        if e.button() != Qt.LeftButton:
            return
        m = self.get_m()
        if self._hit(m, e.position()):
            return
        u, _v = self._to_w(m, e.position())
        k = insert_station(m, round(u / 5) * 5)
        if k is not None:
            self.sel = k
            self._bounds = None
            self.edited.emit()
            self.picked.emit(k)

    def keyPressEvent(self, e):
        if e.key() == Qt.Key_Delete:
            m = self.get_m()
            if delete_station(m, self.sel):
                self.sel = min(self.sel, len(m["stations"]) - 1)
                self._bounds = None
                self.edited.emit()
                self.picked.emit(self.sel)
            return
        super().keyPressEvent(e)

    def contextMenuEvent(self, e):
        m = self.get_m()
        pos = QPointF(e.pos())
        u, _v = self._to_w(m, pos)
        x = round(u / 5) * 5
        i = self._station_near(m, pos)
        menu = QMenu(self)
        acts = []

        def act(text, fn, enabled=True):
            a = menu.addAction(text)
            a.setEnabled(enabled)
            acts.append((a, fn))

        if i is not None:
            s = m["stations"][i]
            menu.addSection(f"Station {i}: {s['name']}")
            has_bh = [b for b in m["bulkheads"] if b["station"] == i]
            if has_bh:
                act("Remove bulkhead", lambda: m.__setitem__("bulkheads", [b for b in m["bulkheads"] if b["station"] != i]))
            else:
                sg = m["segments"][min(i, len(m["segments"]) - 1)]
                act("Add bulkhead here", lambda: m["bulkheads"].append(dict(station=i, sandwich=sg["side"], opening=0.0, zone="", name=f"Bulkhead at {s['name']}")))
            act("Delete station", lambda: delete_station(m, i), len(m["stations"]) > 2)
            act("Put front torque point here", lambda: self._set_load(m, "frontTorqueX", s["x"]), s["x"] < m["rearTorqueX"])
            act("Put rear torque point here", lambda: self._set_load(m, "rearTorqueX", s["x"]), s["x"] > m["frontTorqueX"])
        else:
            k = segment_at(m, x)
            if k is not None:
                sg = m["segments"][k]
                menu.addSection(f"Segment: {sg['name']}")
                if sg.get("top"):
                    act("Open the top (cockpit)", lambda: sg.__setitem__("top", ""))
                else:
                    act("Close the top (closed box)", lambda: sg.__setitem__("top", sg["side"]))
            menu.addSection(f"At x = {x:g} mm")
            act("Insert station here", lambda: insert_station(m, x))
            act("Put front torque point here", lambda: self._set_load(m, "frontTorqueX", x), k is not None and x < m["rearTorqueX"] - MIN_GAP)
            act("Put rear torque point here", lambda: self._set_load(m, "rearTorqueX", x), k is not None and x > m["frontTorqueX"] + MIN_GAP)
            act("Put bending load here", lambda: self._set_load(m, "bendLoadX", x), m["frontTorqueX"] <= x <= m["rearTorqueX"])
        chosen = menu.exec(e.globalPos())
        for a, fn in acts:
            if a is chosen:
                fn()
                clamp_loads(m)
                self.sel = min(self.sel, len(m["stations"]) - 1)
                self._bounds = None
                self.update()
                self.edited.emit()
                self.picked.emit(self.sel)

    @staticmethod
    def _set_load(m, key, x):
        m[key] = float(x)
