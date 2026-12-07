"""Media widgets for test panels: a thumbnail strip (pictures, videos, raw files) and a viewer (image / video player)."""
from __future__ import annotations

import os

import shutil

from PySide6.QtCore import QPointF, QRectF, QSize, QSizeF, Qt, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QFont, QIcon, QImage, QImageReader, QPainter, QPen, QPixmap, QPolygonF
from PySide6.QtWidgets import (QCheckBox, QFileDialog, QGraphicsItem, QGraphicsScene, QGraphicsView, QHBoxLayout, QLabel, QListView,
                               QListWidget, QListWidgetItem, QMenu, QMessageBox, QProgressDialog, QSlider, QStackedWidget, QVBoxLayout, QWidget)

from .. import testpanels as tp
from . import overlay_draw as od
from .common import C, Combo, Flow, Num, Row, button, note, vbox

THUMB = QSize(112, 80)
_cache: dict = {}


def _glyph_icon(text, col, sub=""):
    pm = QPixmap(THUMB)
    pm.fill(QColor(C["panel2"]))
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QColor(col))
    f = QFont()
    f.setPointSize(22)
    p.setFont(f)
    p.drawText(pm.rect().adjusted(0, -10, 0, 0), Qt.AlignCenter, text)
    f.setPointSize(8)
    p.setFont(f)
    p.drawText(pm.rect().adjusted(4, 0, -4, -4), Qt.AlignHCenter | Qt.AlignBottom, sub)
    p.end()
    return QIcon(pm)


def thumbnail(m: dict, path: str | None) -> QIcon:
    if path is None:
        return _glyph_icon("✕", C["bad"], "file not found")
    kind = m.get("kind")
    if kind == "image":
        try:
            key = (path, os.path.getmtime(path))
        except OSError:
            key = (path, 0)
        if key not in _cache:
            r = QImageReader(path)
            r.setAutoTransform(True)
            sz = r.size()
            if sz.isValid() and sz.width() > 0:
                r.setScaledSize(sz.scaled(THUMB, Qt.KeepAspectRatio))
            img = r.read()
            _cache[key] = QIcon(QPixmap.fromImage(img)) if not img.isNull() else _glyph_icon("🖼", C["muted"], "picture")
        return _cache[key]
    if kind == "video":
        return _glyph_icon("▶", C["accent"], "video")
    if kind == "raw":
        return _glyph_icon("📈", C["ok"], "raw data")
    return _glyph_icon("📄", C["muted"], "file")


class MediaStrip(QWidget):
    """Thumbnails of one media list. get_items() returns the list (it is edited in place); emits picked(media, path)."""
    picked = Signal(object, object)
    changed = Signal()

    def __init__(self, get_items, get_project_path, height=118):
        super().__init__()
        self.get_items, self.get_pp = get_items, get_project_path
        self.list = QListWidget()
        self.list.setViewMode(QListView.IconMode)
        self.list.setFlow(QListView.LeftToRight)
        self.list.setWrapping(False)
        self.list.setIconSize(THUMB)
        self.list.setGridSize(QSize(THUMB.width() + 14, THUMB.height() + 30))
        self.list.setMovement(QListView.Static)
        self.list.setFixedHeight(height)
        self.list.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
        self.list.setSelectionMode(QListWidget.ExtendedSelection)
        self.list.currentRowChanged.connect(self._picked)
        self.list.itemDoubleClicked.connect(lambda _i: self.open_external())
        l = QVBoxLayout(self)
        l.setContentsMargins(0, 0, 0, 0)
        l.setSpacing(4)
        self.buttons = vbox(Row(button("+ Pictures…", lambda: self.add("image")), button("+ Videos…", lambda: self.add("video")),
                                button("+ Files…", lambda: self.add(None), tip="Raw data and other files")),
                            Row(button("Open", self.open_external), button("Save copy…", self.save_copies), button("Remove", self.remove, danger=True)))
        l.addWidget(self.buttons)
        l.addWidget(self.list)

    def items(self):
        it = self.get_items()
        return it if it is not None else []

    def reload(self):
        items = self.items()
        cur = self.list.currentRow()
        self.list.blockSignals(True)
        self.list.clear()
        for m in items:
            path = tp.resolve_media(m, self.get_pp())
            label = m.get("name", "")
            if len(label) > 18:
                label = label[:8] + "…" + label[-8:]
            it = QListWidgetItem(thumbnail(m, path), label)
            it.setToolTip(f"{tp.KIND_LABEL.get(m.get('kind'), 'file')}: {path or m.get('path')}" + ("" if path else "\nNOT FOUND — move the file back or use “Collect media”")
                          + (f"\n{m['note']}" if m.get("note") else ""))
            if path is None:
                it.setForeground(QColor(C["bad"]))
            self.list.addItem(it)
        if 0 <= cur < self.list.count():
            self.list.setCurrentRow(cur)
        self.list.blockSignals(False)
        self.setEnabled(self.get_items() is not None)

    def _picked(self, i):
        items = self.items()
        if 0 <= i < len(items):
            self.picked.emit(items[i], tp.resolve_media(items[i], self.get_pp()))

    def add(self, kind):
        if self.get_items() is None:
            return
        filt = {"image": "Pictures (" + " ".join("*" + e for e in sorted(tp.IMAGE_EXT)) + ");;All files (*)",
                "video": "Videos (" + " ".join("*" + e for e in sorted(tp.VIDEO_EXT)) + ");;All files (*)",
                None: "All files (*);;Raw data (" + " ".join("*" + e for e in sorted(tp.RAW_EXT)) + ")"}[kind]
        paths, _ = QFileDialog.getOpenFileNames(self, "Add files (they are linked, not copied)", "", filt)
        if not paths:
            return
        self.add_paths(paths, kind)

    def add_paths(self, paths, kind=None):
        items = self.get_items()
        have = {os.path.normcase(os.path.abspath(m["path"])) for m in items}
        for pth in paths:
            if os.path.normcase(os.path.abspath(pth)) in have:
                continue
            items.append(tp.new_media(pth, kind=kind or tp.media_kind(pth), project_path=self.get_pp()))
        self.reload()
        self.changed.emit()

    def remove(self):
        items = self.items()
        rows = sorted({i.row() for i in self.list.selectedIndexes()} | ({self.list.currentRow()} if self.list.currentRow() >= 0 else set()), reverse=True)
        for r in rows:
            if 0 <= r < len(items):
                del items[r]  # only the link is removed; the file stays on disk
        self.reload()
        self.changed.emit()

    def save_copies(self):
        """Copy the selected files (all if none is selected) to a folder."""
        items = self.items()
        rows = sorted({i.row() for i in self.list.selectedIndexes()}) or list(range(len(items)))
        if not rows:
            return
        folder = QFileDialog.getExistingDirectory(self, "Save copies of the files to")
        if not folder:
            return
        for r in rows:
            src = tp.resolve_media(items[r], self.get_pp())
            if src:
                shutil.copy2(src, os.path.join(folder, items[r]["name"]))

    def open_external(self):
        items = self.items()
        i = self.list.currentRow()
        if 0 <= i < len(items):
            path = tp.resolve_media(items[i], self.get_pp())
            if path:
                QDesktopServices.openUrl(QUrl.fromLocalFile(path))


class OverlayItem(QGraphicsItem):
    """All overlays of the current video (pictures, then the load–displacement box), drawn by overlay_draw so the
    export looks the same. The selected / hovered overlay gets an outline and a resize handle."""

    def __init__(self, viewer):
        super().__init__()
        self.v = viewer
        self.setZValue(10)
        self.rects = {}

    def boundingRect(self):
        return QRectF(self.v.gview.viewport().rect())

    def paint(self, p, _opt=None, _w=None):
        v = self.v
        R = v.picture_rect()
        self.rects = od.draw_all(p, R, v.sync, v.cd, (v.m or {}).get("overlays", []), v.ctx.get("images", []), v.ctx.get("project_path"),
                                 v.position_s())
        for key in {v.sel_ov, v.gview.hover}:
            r = self.rects.get(key)
            if r is None:
                continue
            p.setPen(QPen(QColor(C["accent"]), 1.5, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRect(r)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(C["accent"]))
            p.drawRect(QRectF(r.right() - 10, r.bottom() - 10, 10, 10))


class OverlayView(QGraphicsView):
    """Graphics view of the video: drag an overlay to move it, drag its bottom-right corner to resize it."""

    def __init__(self, scene, viewer):
        super().__init__(scene)
        self.v = viewer
        self.drag = None
        self.hover = None
        self.setMouseTracking(True)

    def _hit(self, pos):
        rects = self.v.overlay.rects
        order = (["curve"] if "curve" in rects else []) + sorted((k for k in rects if k != "curve"), reverse=True)
        for k in order:
            r = rects[k]
            if r.adjusted(-4, -4, 4, 4).contains(pos):
                corner = QRectF(r.right() - 14, r.bottom() - 14, 18, 18).contains(pos)
                return k, ("resize" if corner else "move"), r
        return None

    def mousePressEvent(self, e):
        h = self._hit(e.position())
        if h is None or e.button() != Qt.LeftButton:
            return super().mousePressEvent(e)
        key, mode, r = h
        self.drag = (key, mode, e.position(), QRectF(r))
        self.v.select_overlay(key)

    def mouseMoveEvent(self, e):
        if self.drag is None:
            h = self._hit(e.position())
            new = h[0] if h else None
            self.setCursor(Qt.SizeFDiagCursor if h and h[1] == "resize" else (Qt.SizeAllCursor if h else Qt.ArrowCursor))
            if new != self.hover:
                self.hover = new
                self.v.overlay.update()
            return super().mouseMoveEvent(e)
        key, mode, start, r0 = self.drag
        R = self.v.picture_rect()
        dx, dy = e.position().x() - start.x(), e.position().y() - start.y()
        if mode == "move":
            r = r0.translated(dx, dy)
            r.moveLeft(min(max(r.left(), R.left() - r.width() * 0.8), R.right() - r.width() * 0.2))
            r.moveTop(min(max(r.top(), R.top() - r.height() * 0.8), R.bottom() - r.height() * 0.2))
        else:
            w = min(max(r0.width() + dx, 0.06 * R.width()), 1.5 * R.width())
            r = QRectF(r0.left(), r0.top(), w, r0.height() * w / r0.width())
        fr = od.fractions(R, r)
        if key == "curve":
            self.v.sync["box"] = fr
        else:
            self.v.m["overlays"][key].update(fr)
        self.v.overlay.update()

    def mouseReleaseEvent(self, e):
        if self.drag is None:
            return super().mouseReleaseEvent(e)
        key = self.drag[0]
        self.drag = None
        if key == "curve":
            self.v._store_sync()
        else:
            self.v._store_overlays()


class DataPicker(QWidget):
    """Clickable plot of a time-stamped curve for choosing the data point a video frame is synced to.

    Click / drag: nearest point · ← → one point, Shift ± 10 · wheel: zoom around the cursor · double-click: reset zoom.
    x is time (mode "t") or displacement (mode "d"); y is load. Blue = selected point, red = where the video is now,
    dashed = the first sync point."""
    picked = Signal(int)

    def __init__(self, height=210):
        super().__init__()
        self.setMinimumHeight(height)
        self.setFocusPolicy(Qt.StrongFocus)
        self.setMouseTracking(True)
        self.mode = "t"
        self.t = self.d = self.P = None
        self.sel = None
        self.now_t = None
        self.p1_t = None
        self.view = None  # (x0, x1) zoom window

    def set_curve(self, c):
        import numpy as np
        if c is None or not tp.has_time(c):
            self.t = self.d = self.P = None
            self.sel = None
        else:
            self.t, self.d, self.P = (np.asarray(c[k], float) for k in ("t", "d", "P"))
            if self.sel is not None and self.sel >= len(self.t):
                self.sel = None
        self.view = None
        self.update()

    def set_mode(self, mode):
        self.mode = mode
        self.view = None
        self.update()

    def _x(self):
        return self.t if self.mode == "t" else self.d

    def select_index(self, i, emit=True):
        if self.t is None:
            return
        i = int(min(max(i, 0), len(self.t) - 1))
        self.sel = i
        self.update()
        if emit:
            self.picked.emit(i)

    def select_time(self, t_data):
        """Select the point nearest to a data time (no signal)."""
        if self.t is None:
            return
        import numpy as np
        self.select_index(int(np.argmin(np.abs(self.t - t_data))), emit=False)

    def set_now(self, t_data):
        self.now_t = t_data
        self.update()

    # ---- geometry
    def _area(self):
        return QRectF(58, 22, max(self.width() - 72, 10), max(self.height() - 52, 10))

    def _ranges(self):
        x = self._x()
        x0, x1 = self.view or (float(x.min()), float(x.max()))
        if x1 <= x0:
            x1 = x0 + 1.0
        P0, P1 = min(0.0, float(self.P.min())), float(self.P.max()) or 1.0
        return x0, x1, P0, P1

    def _map(self):
        a = self._area()
        x0, x1, P0, P1 = self._ranges()
        return (lambda xv: a.left() + (xv - x0) / (x1 - x0) * a.width(),
                lambda Pv: a.bottom() - (Pv - P0) / (P1 - P0) * a.height())

    def _nearest(self, pos):
        import numpy as np
        X, Y = self._map()
        x = self._x()
        sx = X(x)
        sy = Y(self.P)
        x0, x1, _P0, _P1 = self._ranges()
        vis = (x >= x0) & (x <= x1)
        dist = np.where(vis, (sx - pos.x()) ** 2 + (sy - pos.y()) ** 2, np.inf)
        return int(np.argmin(dist))

    # ---- painting
    def paintEvent(self, _e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(C["panel2"]))
        f = QFont(self.font()); f.setPointSizeF(8); p.setFont(f)
        if self.t is None:
            p.setPen(QColor(C["muted"]))
            p.drawText(self.rect(), Qt.AlignCenter, "No time-stamped data for this test — re-import its raw data with the time column.")
            p.end()
            return
        a = self._area()
        X, Y = self._map()
        x0, x1, P0, P1 = self._ranges()
        x = self._x()
        p.setPen(QPen(QColor(C["border"]), 1))
        p.drawRect(a)
        p.setPen(QColor(C["muted"]))
        for k in range(5):
            xv = x0 + (x1 - x0) * k / 4
            p.drawText(QRectF(X(xv) - 40, a.bottom() + 2, 80, 14), Qt.AlignHCenter, f"{xv:.3g}")
            Pv = P0 + (P1 - P0) * k / 4
            p.drawText(QRectF(0, Y(Pv) - 7, 52, 14), Qt.AlignRight | Qt.AlignVCenter, f"{Pv / 1000:.3g}")
        p.drawText(QRectF(a.left(), a.bottom() + 14, a.width(), 14), Qt.AlignHCenter, "time (s)" if self.mode == "t" else "displacement (mm)")
        p.drawText(QRectF(2, 2, 54, 14), Qt.AlignRight, "P (kN)")
        p.setClipRect(a)
        vis = (x >= x0) & (x <= x1)
        idx = vis.nonzero()[0]
        if len(idx):
            lo, hi = max(idx[0] - 1, 0), min(idx[-1] + 2, len(x))
            step = max(1, (hi - lo) // 2000)
            p.setPen(QPen(QColor(C["accent"]), 1.4))
            p.drawPolyline(QPolygonF([QPointF(X(x[i]), Y(self.P[i])) for i in range(lo, hi, step)]))
            if (hi - lo) <= 400:  # zoomed in: show the individual samples
                p.setPen(Qt.NoPen); p.setBrush(QColor(C["text"]))
                for i in range(lo, hi):
                    p.drawEllipse(QPointF(X(x[i]), Y(self.P[i])), 1.8, 1.8)
                p.setBrush(Qt.NoBrush)
        if self.mode == "t":
            if self.p1_t is not None:
                p.setPen(QPen(QColor(C["warn"]), 1, Qt.DashLine))
                p.drawLine(QPointF(X(self.p1_t), a.top()), QPointF(X(self.p1_t), a.bottom()))
            if self.now_t is not None:
                p.setPen(QPen(QColor(C["bad"]), 1))
                p.drawLine(QPointF(X(self.now_t), a.top()), QPointF(X(self.now_t), a.bottom()))
        if self.now_t is not None:
            cur = tp.curve_at(dict(t=self.t, d=self.d, P=self.P), self.now_t)
            xv = cur["t"] if self.mode == "t" else cur["d"]
            p.setPen(QPen(QColor("#ffffff"), 1)); p.setBrush(QColor(C["bad"]))
            p.drawEllipse(QPointF(X(xv), Y(cur["P"])), 4, 4)
        if self.sel is not None:
            i = self.sel
            pt = QPointF(X(x[i]), Y(self.P[i]))
            p.setPen(QPen(QColor(C["ok"]), 1, Qt.DotLine))
            p.drawLine(QPointF(pt.x(), a.top()), QPointF(pt.x(), a.bottom()))
            p.setPen(QPen(QColor("#ffffff"), 2)); p.setBrush(QColor(C["ok"]))
            p.drawEllipse(pt, 6, 6)
        p.end()

    # ---- interaction
    def mousePressEvent(self, e):
        if self.t is not None and e.button() == Qt.LeftButton:
            self.setFocus()
            self.select_index(self._nearest(e.position()))

    def mouseMoveEvent(self, e):
        if self.t is not None and e.buttons() & Qt.LeftButton:
            self.select_index(self._nearest(e.position()))

    def mouseDoubleClickEvent(self, _e):
        self.view = None
        self.update()

    def wheelEvent(self, e):
        if self.t is None:
            return
        a = self._area()
        x0, x1, _P0, _P1 = self._ranges()
        xm = x0 + (e.position().x() - a.left()) / a.width() * (x1 - x0)
        k = 0.8 if e.angleDelta().y() > 0 else 1.25
        full = self._x()
        lo, hi = float(full.min()), float(full.max())
        n0, n1 = xm - (xm - x0) * k, xm + (x1 - xm) * k
        if n1 - n0 >= (hi - lo):
            self.view = None
        else:
            self.view = (max(n0, lo), min(n1, hi))
        self.update()

    def keyPressEvent(self, e):
        if self.t is None or self.sel is None:
            return super().keyPressEvent(e)
        n = 10 if e.modifiers() & Qt.ShiftModifier else 1
        if e.key() == Qt.Key_Left:
            self.select_index(self.sel - n)
        elif e.key() == Qt.Key_Right:
            self.select_index(self.sel + n)
        else:
            super().keyPressEvent(e)


class MediaViewer(QWidget):
    """Shows one media item: pictures scaled to fit, videos in a player with an optional load–displacement overlay
    (synchronised by hand), other files as a link."""

    def __init__(self, height=440):
        super().__init__()
        self.path = None
        self.player = None
        self.m = None
        self.ctx = {}
        self.sync = dict(tp.SYNC_DEFAULT)
        self.fps = 30.0
        self.title = QLabel("Select a picture, video or file above.")
        self.title.setObjectName("note")
        self.stack = QStackedWidget()
        self.stack.setMinimumHeight(height)
        self.img = QLabel()
        self.img.setAlignment(Qt.AlignCenter)
        self.img.setStyleSheet(f"background:{C['panel2']}; border-radius:6px")
        self.info = QLabel()
        self.info.setAlignment(Qt.AlignCenter)
        self.info.setWordWrap(True)
        # video: graphics scene (video item + overlay item)
        self.scene = QGraphicsScene(self)
        self.sel_ov = None
        self.cd = None
        self.gview = OverlayView(self.scene, self)
        self.gview.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.gview.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.gview.setFrameShape(QGraphicsView.NoFrame)
        self.gview.setBackgroundBrush(QColor("#000000"))
        self.gview.setRenderHint(QPainter.Antialiasing)
        self.vitem = None
        self.overlay = OverlayItem(self)
        self.scene.addItem(self.overlay)
        self.stack.addWidget(self.img)
        self.stack.addWidget(self.info)
        self.stack.addWidget(self.gview)
        # transport
        self.play_btn = button("▶ Play", self.toggle)
        self.slider = QSlider(Qt.Horizontal)
        self.slider.sliderMoved.connect(lambda v: self.player and self.player.setPosition(v))
        self.time = QLabel("")
        self.controls = QWidget()
        cl = QHBoxLayout(self.controls)
        cl.setContentsMargins(0, 0, 0, 0)
        cl.addWidget(self.play_btn)
        for txt, dt in (("−1 s", -1.0), ("◀ frame", None), ("frame ▶", "f"), ("+1 s", 1.0)):
            cl.addWidget(button(txt, lambda _c=False, dt=dt: self.step(dt)))
        cl.addWidget(self.slider, 1)
        cl.addWidget(self.time)
        self.controls.hide()
        # synchronisation (by hand)
        self.sy_test = Combo([("3pb", "3-point bend data"), ("ps", "Perimeter shear data"), ("", "no data")], "3pb")
        self.sy_off = Num(0.0, 80)
        self.sy_rate = Num(1.0, 70, tip="Data seconds per video second: 1 = real time; slow motion recorded at 240 fps and played at 30 fps = 0.125")
        self.sy_show = QCheckBox("Show overlay")
        self.sy_show.setChecked(True)
        self.sy_corner = Combo([("tr", "top right"), ("tl", "top left"), ("br", "bottom right"), ("bl", "bottom left")], "tr")
        self.sy_size = Num(0.42, 60, tip="Overlay width as a fraction of the video width")
        self.sy_t = Num(0.0, 80)
        self.sy_state = QLabel("")
        self.sy_state.setObjectName("note")
        self.sy_state.setWordWrap(True)
        self.title.setWordWrap(True)
        f = Flow(8)
        f.add("Overlay data", self.sy_test)
        f.add("Offset: video time at data t = 0", self.sy_off, "s")
        f.add("Speed: data s per video s", self.sy_rate)
        f.add("Put the plot in a corner", self.sy_corner)
        f.add("Plot size", self.sy_size)
        f.add("", self.sy_show)
        # picture overlays
        self.ov_list = QListWidget()
        self.ov_list.setFixedHeight(64)
        self.ov_list.setMaximumWidth(360)
        self.ov_list.currentRowChanged.connect(self._ov_selected)
        self.ov_add = button("+ Picture overlay…", self.add_overlay)
        self.ov_op = Num(1.0, 60, tip="0 = invisible, 1 = opaque")
        self.ov_w = Num(0.25, 60, tip="Width as a fraction of the video width")
        self.ov_show = QCheckBox("Show")
        self.ov_op.value.connect(lambda _v: self._ov_from_ui())
        self.ov_w.value.connect(lambda _v: self._ov_from_ui())
        self.ov_show.toggled.connect(lambda _v: self._ov_from_ui())
        self.ov_box = Row(note("Picture overlays:"), self.ov_list,
                          vbox(Row(self.ov_add, button("Remove", self.remove_overlay, danger=True)),
                               Row(note("Opacity"), self.ov_op, note("Width"), self.ov_w, self.ov_show)),
                          vbox(button("Export video with overlays…", self.export_video, primary=True),
                               note("MP4 (H.264, sound as mono AAC), same resolution; takes as long as the video plays.")))
        # pick the force data point the current frame is synced to
        self.picker = DataPicker(210)
        self.picker.picked.connect(self._point_picked)
        self.pick_mode = Combo([("t", "load over time"), ("d", "load over displacement")], "t")
        self.pick_mode.picked.connect(self.picker.set_mode)
        self.pick_info = QLabel("Click the data point you want to sync this frame with.")
        self.sy_t.value.connect(lambda v: self.picker.select_time(v))
        self.sync_box = vbox(f, self.ov_box,
                             note("Drag an overlay in the video to move it; drag its bottom-right corner to resize it."),
                             Row(note("Data point:"), self.pick_mode, self.pick_info), self.picker,
                             note("Click or drag to choose the point · ← → step one point (Shift: 10) · mouse wheel zooms · double-click resets the zoom. "
                                  "Green = chosen point, red = where the video is now, dashed = first sync point."),
                             Row(note("Data time"), self.sy_t, note("s"), button("= peak load", self.t_peak), button("= start of data", self.t_start),
                                 button("Sync: this frame = chosen point", self.sync_here, primary=True),
                                 button("2nd point: this frame = chosen point (sets the speed)", self.sync_second)),
                             self.sy_state)
        self.sync_box.hide()
        for w in (self.sy_off, self.sy_rate, self.sy_size):
            w.value.connect(lambda _v: self._sync_from_ui())
        self.sy_test.picked.connect(lambda _v: self._sync_from_ui())
        self.sy_corner.picked.connect(lambda _v: self._snap_corner())
        self.sy_show.toggled.connect(lambda _v: self._sync_from_ui())
        l = QVBoxLayout(self)
        l.setContentsMargins(0, 0, 0, 0)
        l.addWidget(Row(self.title, button("Open in default app", self.open_external)))
        l.addWidget(self.stack, 1)
        l.addWidget(self.controls)
        l.addWidget(self.sync_box)
        self._pix = None
        self.show_none()

    # ---------------- generic
    def show_none(self, text="Select a picture, video or file above."):
        self._stop()
        self.path = self.m = None
        self.title.setText(text)
        self.info.setText("")
        self.stack.setCurrentWidget(self.info)
        self.sync_box.hide()

    def show_media(self, m: dict, path, ctx=None):
        self._stop()
        self.path, self.m, self.ctx = path, m, ctx or {}
        kind = m.get("kind")
        self.sync_box.hide()
        self.title.setText(f"{tp.KIND_LABEL.get(kind, 'file')}: {m.get('name')}" + (f" — {m['note']}" if m.get("note") else ""))
        if path is None:
            self.info.setText(f"File not found:\n{m.get('path')}\n\nMove it back, or save the project next to its “_media” folder.")
            self.stack.setCurrentWidget(self.info)
            return
        if kind == "image":
            r = QImageReader(path)
            r.setAutoTransform(True)
            img = r.read()
            self._pix = QPixmap.fromImage(img) if not img.isNull() else None
            if self._pix is None:
                self.info.setText(f"Cannot display this picture format here.\n{path}")
                self.stack.setCurrentWidget(self.info)
                return
            self.stack.setCurrentWidget(self.img)
            self._fit()
        elif kind == "video":
            self._load_sync()
            self._video(path)
        else:
            size = os.path.getsize(path)
            self.info.setText(f"{path}\n{size / 1e6:.2f} MB\n\nDouble-click the thumbnail or use “Open in default app”.")
            self.stack.setCurrentWidget(self.info)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._fit()

    def _fit(self):
        if self._pix is not None and self.stack.currentWidget() is self.img:
            self.img.setPixmap(self._pix.scaled(self.img.size() * 0.98, Qt.KeepAspectRatio, Qt.SmoothTransformation))
        vp = self.gview.viewport().rect()
        self.scene.setSceneRect(QRectF(vp))
        if self.vitem is not None:
            self.vitem.setPos(0, 0)
            self.vitem.setSize(QSizeF(vp.size()))
        self.overlay.prepareGeometryChange()
        self.overlay.update()

    def picture_rect(self) -> QRectF:
        """The video picture inside the view (letterboxed); the whole view until the video size is known."""
        if self.vitem is not None and self.vitem.nativeSize().isValid() and not self.vitem.nativeSize().isEmpty():
            return self.vitem.boundingRect()
        return QRectF(self.gview.viewport().rect())

    # ---------------- video
    def _video(self, path):
        try:
            from PySide6.QtMultimedia import QAudioOutput, QMediaPlayer
            from PySide6.QtMultimediaWidgets import QGraphicsVideoItem
        except Exception as e:  # multimedia not available: open externally
            self.info.setText(f"Video playback is not available ({e}).\nUse “Open in default app”.")
            self.stack.setCurrentWidget(self.info)
            return
        if self.player is None:
            self.vitem = QGraphicsVideoItem()
            self.vitem.setZValue(0)
            self.scene.addItem(self.vitem)
            self.player = QMediaPlayer(self)
            self.audio = QAudioOutput(self)
            self.player.setAudioOutput(self.audio)
            self.player.setVideoOutput(self.vitem)
            self.player.durationChanged.connect(lambda d: self.slider.setRange(0, d))
            self.player.positionChanged.connect(self._pos)
            self.player.mediaStatusChanged.connect(self._status)
            self.player.playbackStateChanged.connect(lambda st: self.play_btn.setText("⏸ Pause" if st == QMediaPlayer.PlayingState else "▶ Play"))
            self.player.errorOccurred.connect(lambda _e, msg: self.title.setText(f"Video error: {msg} — try “Open in default app”."))
        self.player.setSource(QUrl.fromLocalFile(path))
        self.stack.setCurrentWidget(self.gview)
        self.controls.show()
        self.sync_box.show()
        self._fit()
        self._pos(0)

    def _status(self, _st):
        try:
            from PySide6.QtMultimedia import QMediaMetaData
            fr = self.player.metaData().value(QMediaMetaData.Key.VideoFrameRate)
            if fr and float(fr) > 0:
                self.fps = float(fr)
        except Exception:
            pass

    def position_s(self):
        return (self.player.position() if self.player is not None else self._fake_pos) / 1000.0

    _fake_pos = 0  # position (ms) used when no player exists (tests / screenshots)

    def _pos(self, v):
        if not self.slider.isSliderDown():
            self.slider.setValue(v)
        d = self.player.duration() if self.player else 0
        txt = f"{v / 1000:.2f} / {d / 1000:.1f} s"
        c = self.overlay_curve()
        if c is not None:
            txt += f"  →  data {tp.data_time(v / 1000, self.sync):.2f} s"
            self.picker.set_now(tp.data_time(v / 1000, self.sync))
        self.time.setText(txt)
        self.overlay.update()

    def step(self, dt):
        if self.player is None:
            return
        self.player.pause()
        if dt in (None, "f"):
            dt = (-1 if dt is None else 1) / (self.fps or 30.0)
        self.player.setPosition(max(0, int(self.player.position() + dt * 1000)))

    def toggle(self):
        if self.player is None:
            return
        from PySide6.QtMultimedia import QMediaPlayer
        if self.player.playbackState() == QMediaPlayer.PlayingState:
            self.player.pause()
        else:
            self.player.play()

    def _stop(self):
        if self.player is not None:
            self.player.stop()
        self.controls.hide()
        self._pix = None

    def open_external(self):
        if self.path:
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.path))

    # ---------------- overlay data and sync
    def overlay_curve(self):
        c = (self.ctx.get("curves") or {}).get(self.sync.get("test") or "")
        return c if tp.has_time(c) else None

    def _prepare_curve(self):
        c = self.overlay_curve()
        if c is not getattr(self.picker, "_src", None):
            self.picker._src = c
            self.picker.set_curve(c)
        self.picker.p1_t = (self.sync.get("p1") or [None, None])[1]
        self.cd = od.prepare_curve(c) if c is not None else None

    def _load_sync(self):
        m = self.m
        self.sync = tp.video_sync(m, self.ctx.get("default_test") or "3pb")
        self._ui_busy = True
        self.sy_test.set(self.sync["test"] or "")
        self.sy_off.set(self.sync["offset"]); self.sy_rate.set(self.sync["rate"]); self.sy_size.set(self.sync["size"])
        self.sy_corner.set(self.sync["corner"]); self.sy_show.setChecked(bool(self.sync["show"]))
        self._ui_busy = False
        self.sel_ov = None
        self._ov_fill()
        self._prepare_curve()
        self._sync_state()

    def _sync_from_ui(self):
        if getattr(self, "_ui_busy", False) or self.m is None:
            return
        rate = self.sy_rate.get()
        size = min(max(self.sy_size.get(), 0.1), 1.0)
        if self.sync.get("box") and abs(size - float(self.sync.get("size", size))) > 1e-9:
            self.sync["box"] = dict(self.sync["box"], w=size)  # resize in place
        self.sync.update(test=self.sy_test.id() or "", offset=self.sy_off.get(), rate=rate if rate > 0 else 1.0, size=size, show=self.sy_show.isChecked())
        self._store_sync()

    def _snap_corner(self):
        if getattr(self, "_ui_busy", False) or self.m is None:
            return
        self.sync["corner"] = self.sy_corner.id()
        self.sync.pop("box", None)  # back to the corner position
        self._store_sync()

    # ---------------- picture overlays
    def overlays(self):
        return self.m.setdefault("overlays", []) if self.m is not None else []

    def _ov_name(self, ov):
        mm = od.find_media(self.ctx.get("images", []), ov.get("media"))
        return (mm or {}).get("name", "missing picture")

    def _ov_fill(self):
        self.ov_list.blockSignals(True)
        self.ov_list.clear()
        for ov in self.overlays():
            self.ov_list.addItem(self._ov_name(ov) + ("" if ov.get("show", True) else "  (hidden)"))
        self.ov_list.blockSignals(False)
        idx = self.sel_ov if isinstance(self.sel_ov, int) and self.sel_ov < len(self.overlays()) else -1
        self.ov_list.setCurrentRow(idx)
        self._ov_selected(idx)

    def _ov_selected(self, i):
        ok = 0 <= i < len(self.overlays())
        for w in (self.ov_op, self.ov_w, self.ov_show):
            w.setEnabled(ok)
        if ok:
            ov = self.overlays()[i]
            self._ui_busy = True
            self.ov_op.set(ov.get("opacity", 1.0)); self.ov_w.set(ov.get("w", 0.25)); self.ov_show.setChecked(ov.get("show", True))
            self._ui_busy = False
            self.sel_ov = i
            self.overlay.update()

    def select_overlay(self, key):
        self.sel_ov = key
        if isinstance(key, int):
            self.ov_list.setCurrentRow(key)
        self.overlay.update()

    def _ov_from_ui(self):
        if getattr(self, "_ui_busy", False):
            return
        i = self.ov_list.currentRow()
        if 0 <= i < len(self.overlays()):
            self.overlays()[i].update(opacity=min(max(self.ov_op.get(), 0.0), 1.0), w=min(max(self.ov_w.get(), 0.02), 1.5), show=self.ov_show.isChecked())
            self._store_overlays()

    def add_overlay(self):
        if self.m is None:
            return
        menu = QMenu(self)
        images = self.ctx.get("images", [])
        for i, mm in enumerate(images):
            menu.addAction(f"{mm.get('name')}").setData(i)
        if images:
            menu.addSeparator()
        menu.addAction("Other picture file…").setData(-1)
        chosen = menu.exec(self.ov_add.mapToGlobal(self.ov_add.rect().bottomLeft()))
        if chosen is None:
            return
        k = chosen.data()
        mm = images[k] if isinstance(k, int) and 0 <= k < len(images) else None
        if k == -1:
            path, _ = QFileDialog.getOpenFileName(self, "Picture for the video overlay", "",
                                                  "Pictures (" + " ".join("*" + e for e in sorted(tp.IMAGE_EXT)) + ");;All files (*)")
            if not path or not self.ctx.get("add_image"):
                return
            mm = self.ctx["add_image"](path)  # linked to the test, so “Collect media” and panel export include it
            self.ctx.setdefault("images", []).append(mm)
        if mm is None:
            return
        n = len(self.overlays())
        self.overlays().append(dict(media=mm["id"], x=0.02 + 0.03 * n, y=0.02 + 0.03 * n, w=0.25, opacity=1.0, show=True))
        self.sel_ov = n
        self._ov_fill()
        self._store_overlays()

    def remove_overlay(self):
        i = self.ov_list.currentRow()
        if 0 <= i < len(self.overlays()):
            del self.overlays()[i]
            self.sel_ov = None
            self._ov_fill()
            self._store_overlays()

    def _store_overlays(self):
        i = self.ov_list.currentRow()
        if 0 <= i < len(self.overlays()):  # a resize by dragging shows in the width field
            self._ui_busy = True
            self.ov_w.set(round(float(self.overlays()[i].get("w", 0.25)), 3))
            self._ui_busy = False
        for i, ov in enumerate(self.overlays()):
            it = self.ov_list.item(i)
            if it is not None:
                it.setText(self._ov_name(ov) + ("" if ov.get("show", True) else "  (hidden)"))
        self.overlay.update()
        cb = self.ctx.get("on_change")
        if cb:
            cb()

    # ---------------- export
    def compose(self, img: QImage, t_video: float):
        """Draw every overlay on a video frame (used by the export)."""
        p = QPainter(img)
        p.setRenderHint(QPainter.Antialiasing)
        p.setRenderHint(QPainter.SmoothPixmapTransform)
        od.draw_all(p, QRectF(img.rect()), self.sync, self.cd, self.overlays(), self.ctx.get("images", []), self.ctx.get("project_path"), t_video)
        p.end()

    def export_video(self):
        from PySide6.QtWidgets import QInputDialog
        from .video_export import export_video
        if self.m is None or not self.path:
            return
        base = os.path.splitext(self.m.get("name", "video"))[0]
        dst, _ = QFileDialog.getSaveFileName(self, "Export video with overlays", f"{base}_overlay.mp4", "MP4 video (*.mp4)")
        if not dst:
            return
        if not dst.lower().endswith(".mp4"):
            dst += ".mp4"
        ranges = ["Whole video"]
        if self.cd is not None:
            ranges.append("Only while there is test data (± 2 s)")
        if self.player is not None and self.player.position() > 0:
            ranges.append("From the current frame to the end")
        choice, ok = QInputDialog.getItem(self, "Export range", "Export which part of the video?", ranges, 0, False)
        if not ok:
            return
        t0, t1 = 0.0, None
        if choice.startswith("Only while"):
            t = self.cd["t"]
            t0, t1 = max(0.0, tp.video_time(float(t[0]), self.sync) - 2.0), tp.video_time(float(t[-1]), self.sync) + 2.0
        elif choice.startswith("From the current"):
            t0 = self.position_s()
        if self.player is not None:
            self.player.pause()
        dlg = QProgressDialog("Exporting the video with overlays … (it plays once in the background)", "Cancel", 0, 1000, self)
        dlg.setMinimumDuration(0)
        dlg.setValue(0)
        try:
            res = export_video(self.path, dst, self.compose, t0, t1, progress=lambda f: dlg.setValue(int(f * 1000)), should_cancel=dlg.wasCanceled)
        except Exception as e:
            dlg.close()
            QMessageBox.warning(self, "Export video", str(e))
            return
        dlg.close()
        msg = (f"Saved {res['frames']} frames ({res['duration']:.1f} s at {res['fps']:.0f} fps)"
               + (" with sound" if res.get("audio") else " (the video has no sound)") + f" to\n{res['path']}")
        if res["dropped_estimate"] > max(2, 0.02 * res["frames"]):
            msg += f"\n\nAbout {res['dropped_estimate']} frames were skipped during decoding; the timing is kept."
        QMessageBox.information(self, "Export video", msg)

    def _store_sync(self):
        if self.sync.get("box"):  # a resize by dragging shows in the size field
            self.sync["size"] = round(float(self.sync["box"]["w"]), 3)
            self._ui_busy = True
            self.sy_size.set(self.sync["size"])
            self._ui_busy = False
        self.m["sync"] = {k: self.sync[k] for k in ("offset", "rate", "test", "show", "corner", "size", "p1", "box") if k in self.sync}
        self._prepare_curve()
        self._sync_state()
        self._pos(self.player.position() if self.player else self._fake_pos)
        cb = self.ctx.get("on_change")
        if cb:
            cb()

    def _sync_state(self):
        c = (self.ctx.get("curves") or {}).get(self.sync.get("test") or "")
        if not self.sync.get("test"):
            txt = "No overlay data chosen."
        elif not c:
            txt = "This test has no curve yet."
        elif not tp.has_time(c):
            txt = ("This test's raw data has no time column, so it cannot follow the video. Re-import the raw data and choose the time column "
                   "in the import dialog.")
        else:
            t = c["t"]
            txt = (f"Data {t[0]:.2f} … {t[-1]:.2f} s ({len(t)} points), peak load at {tp.peak_time(c):.2f} s. Synchronise by hand: go to a frame "
                   "you can identify in the data (first contact, failure / load drop), click that force data point in the plot (or press "
                   "“= peak load”) and press “Sync”. For slow-motion videos set the speed, or sync a second, later frame the same way.")
            if self.sync.get("p1"):
                txt += f"  1st sync point: video {self.sync['p1'][0]:.3f} s = data {self.sync['p1'][1]:.3f} s."
        self.sy_state.setText(txt)

    def _point_picked(self, i):
        c = self.overlay_curve()
        if c is None:
            return
        t, d, P = c["t"][i], c["d"][i], c["P"][i]
        self.sy_t.set(t)  # exact time of the chosen sample
        self.pick_info.setText(f"point {i + 1} of {len(c['t'])}:  t {t:.3f} s · δ {d:.3f} mm · P {P:.0f} N")

    def t_peak(self):
        c = self.overlay_curve()
        if c is not None:
            self.picker.select_index(int(max(range(len(c["P"])), key=lambda k: c["P"][k])))

    def t_start(self):
        c = self.overlay_curve()
        if c is not None:
            self.picker.select_index(0)

    def sync_here(self):
        if self.m is None:
            return
        v = self.position_s()
        self.sync["offset"] = tp.offset_for(v, self.sy_t.get(), self.sync.get("rate", 1.0))
        self.sync["p1"] = [v, self.sy_t.get()]
        self.sy_off.set(round(self.sync["offset"], 4))
        self._store_sync()

    def sync_second(self):
        if self.m is None:
            return
        p1 = self.sync.get("p1")
        if not p1:
            self.sy_state.setText("Set the first sync point with “Sync: this frame = data time” first.")
            return
        try:
            rate, off = tp.rate_from_two(p1[0], p1[1], self.position_s(), self.sy_t.get())
        except ValueError as e:
            self.sy_state.setText(str(e))
            return
        self.sync.update(rate=rate, offset=off)
        self.sy_rate.set(round(rate, 6)); self.sy_off.set(round(off, 4))
        self._store_sync()
