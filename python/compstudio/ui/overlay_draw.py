"""Video overlays: geometry and drawing shared by the on-screen player and the video export, so both look the same.

Positions are stored as fractions of the video picture (independent of the window size and the video resolution):
    curve overlay    sync["box"]     = dict(x, y, w)   top-left corner and width; height = w · CURVE_ASPECT (of the width)
    picture overlay  m["overlays"][i] = dict(media=<media id>, x, y, w, opacity, show); height from the picture's aspect
"""
from __future__ import annotations

import os

import numpy as np
from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QImage, QImageReader, QPainter, QPen, QPolygonF

from .. import testpanels as tp
from .common import C

CURVE_ASPECT = 0.7  # curve overlay height / width
_img_cache: dict = {}


# ---------------------------------------------------------------- geometry
def curve_box(R: QRectF, sync: dict) -> QRectF:
    """Rect of the load–displacement overlay inside the picture rect R."""
    W, H = R.width(), R.height()
    b = sync.get("box")
    if b:
        w = float(b["w"]) * W
        return QRectF(R.left() + float(b["x"]) * W, R.top() + float(b["y"]) * H, w, w * CURVE_ASPECT)
    w = min(max(float(sync.get("size", 0.36)), 0.1), 1.0) * W
    h, m = w * CURVE_ASPECT, 0.015 * W
    corner = sync.get("corner", "tr")
    return QRectF(R.left() + (W - w - m if corner in ("tr", "br") else m), R.top() + (m if corner in ("tr", "tl") else H - h - m), w, h)


def fractions(R: QRectF, rect: QRectF) -> dict:
    return dict(x=(rect.left() - R.left()) / R.width(), y=(rect.top() - R.top()) / R.height(), w=rect.width() / R.width())


def load_image(path) -> QImage | None:
    if not path:
        return None
    try:
        key = (path, os.path.getmtime(path))
    except OSError:
        return None
    if key not in _img_cache:
        r = QImageReader(path)
        r.setAutoTransform(True)
        img = r.read()
        _img_cache[key] = None if img.isNull() else img
    return _img_cache[key]


def picture_rect(R: QRectF, ov: dict, img: QImage | None) -> QRectF:
    w = float(ov.get("w", 0.25)) * R.width()
    asp = img.height() / img.width() if img is not None and img.width() else 0.75
    return QRectF(R.left() + float(ov.get("x", 0.02)) * R.width(), R.top() + float(ov.get("y", 0.02)) * R.height(), w, w * asp)


def find_media(images: list, mid):
    return next((m for m in images or [] if m.get("id") == mid), None)


# ---------------------------------------------------------------- drawing
def prepare_curve(curve) -> dict | None:
    if not tp.has_time(curve):
        return None
    d, P, t = (np.asarray(curve[k], float) for k in ("d", "P", "t"))
    step = max(1, len(d) // 800)
    return dict(curve=curve, d=d, P=P, t=t, dd=d[::step], PP=P[::step])


def draw_picture(p: QPainter, rect: QRectF, img: QImage | None, opacity=1.0):
    p.save()
    p.setOpacity(max(0.0, min(1.0, float(opacity))))
    if img is None:
        p.setPen(QPen(QColor(C["bad"]), 2, Qt.DashLine))
        p.drawRect(rect)
        p.drawText(rect, Qt.AlignCenter, "picture not found")
    else:
        p.drawImage(rect, img)
    p.restore()


def draw_curve(p: QPainter, rect: QRectF, cd: dict, t_video: float, sync: dict):
    """Load–displacement box: full curve (grey), the part already run (blue), the current point (red) and t / δ / P.
    All sizes scale with the box, so the export at full video resolution looks like the screen."""
    s = rect.width() / 400.0
    x0, y0, w, h = rect.left(), rect.top(), rect.width(), rect.height()
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(QPen(QColor(255, 255, 255, 60), max(1.0, s)))
    p.setBrush(QColor(12, 14, 19, 200))
    p.drawRoundedRect(rect, 6 * s, 6 * s)
    cur = tp.curve_at(cd["curve"], tp.data_time(t_video, sync))
    f = QFont()
    f.setPixelSize(max(8, int(12 * s)))
    p.setFont(f)
    state = {"before": "  · before the data", "after": "  · after the data"}.get(cur["state"], "")
    p.setPen(QColor("#ffffff"))
    p.drawText(QRectF(x0 + 8 * s, y0 + 4 * s, w - 16 * s, 18 * s), Qt.AlignLeft | Qt.AlignVCenter,
               f"t {cur['t']:.2f} s   δ {cur['d']:.2f} mm   P {cur['P'] / 1000:.2f} kN{state}")
    pl, pr, pt, pb = 44 * s, 12 * s, 26 * s, 26 * s
    ax = QRectF(x0 + pl, y0 + pt, w - pl - pr, h - pt - pb)
    d, P = cd["d"], cd["P"]
    dmin, dmax = min(0.0, float(d.min())), float(d.max()) or 1.0
    Pmin, Pmax = min(0.0, float(P.min())), float(P.max()) or 1.0
    X = lambda dd: ax.left() + (dd - dmin) / (dmax - dmin) * ax.width()
    Y = lambda PP: ax.bottom() - (PP - Pmin) / (Pmax - Pmin) * ax.height()
    p.setPen(QPen(QColor(255, 255, 255, 90), max(1.0, s)))
    p.drawLine(QPointF(ax.left(), ax.bottom()), QPointF(ax.right(), ax.bottom()))
    p.drawLine(QPointF(ax.left(), ax.top()), QPointF(ax.left(), ax.bottom()))
    f.setPixelSize(max(7, int(10 * s)))
    p.setFont(f)
    p.setPen(QColor("#b8c0cc"))
    p.drawText(QRectF(ax.left(), ax.bottom() + 2 * s, ax.width(), 16 * s), Qt.AlignHCenter, "δ (mm)")
    p.drawText(QRectF(ax.right() - 60 * s, ax.bottom() + 2 * s, 60 * s, 16 * s), Qt.AlignRight, f"{dmax:.2f}")
    p.drawText(QRectF(x0 + 2 * s, ax.top() - 6 * s, pl - 6 * s, 16 * s), Qt.AlignRight, f"{Pmax / 1000:.1f}")
    p.drawText(QRectF(x0 + 2 * s, (ax.top() + ax.bottom()) / 2 - 8 * s, pl - 6 * s, 16 * s), Qt.AlignRight, "kN")
    p.setPen(QPen(QColor(255, 255, 255, 70), 1.2 * s))
    p.drawPolyline(QPolygonF([QPointF(X(a), Y(b)) for a, b in zip(cd["dd"], cd["PP"])]))
    i = cur["i"]
    if cur["state"] != "before":
        run = [QPointF(X(a), Y(b)) for a, b in zip(d[: i + 1], P[: i + 1])] + [QPointF(X(cur["d"]), Y(cur["P"]))]
        if len(run) > 1500:
            run = run[:: max(1, len(run) // 1500)] + run[-1:]
        p.setPen(QPen(QColor(C["accent"]), 2 * s))
        p.drawPolyline(QPolygonF(run))
    p.setPen(QPen(QColor("#ffffff"), 1.5 * s))
    p.setBrush(QColor(C["bad"]))
    p.drawEllipse(QPointF(X(cur["d"]), Y(cur["P"])), 5 * s, 5 * s)
    p.restore()


def draw_all(p: QPainter, R: QRectF, sync: dict, cd: dict | None, overlays: list, images: list, project_path, t_video: float):
    """Every overlay of a video at video time t_video inside the picture rect R. Returns {key: rect} (for hit tests);
    keys: "curve" and the overlay indices."""
    rects = {}
    for i, ov in enumerate(overlays or []):
        if not ov.get("show", True):
            continue
        mm = find_media(images, ov.get("media"))
        img = load_image(tp.resolve_media(mm, project_path)) if mm else None
        r = picture_rect(R, ov, img)
        draw_picture(p, r, img, ov.get("opacity", 1.0))
        rects[i] = r
    if cd is not None and sync.get("show", True):
        r = curve_box(R, sync)
        draw_curve(p, r, cd, t_video, sync)
        rects["curve"] = r
    return rects
