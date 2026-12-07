"""UI smoke test: open every page, run its refresh, exercise the main buttons, optionally save screenshots.

    python tests/smoke_ui.py [screenshot_dir]
"""
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
os.environ.setdefault("APPDATA", os.path.join(os.path.dirname(os.path.abspath(__file__)), "_smoke_appdata"))

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from compstudio import project as prj
from compstudio import testpanels as tp_mod
from compstudio.ui.app import NAV, MainWindow
from compstudio.ui.common import apply_theme

out_dir = sys.argv[1] if len(sys.argv) > 1 else None
QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
app = QApplication(sys.argv)
apply_theme(app)
w = MainWindow()
w.store.replace(prj.default_project())  # do not depend on the user's autosave
w.resize(1600, 1000)
w.show()

errors = []


def pump(sec):
    t = time.time()
    while time.time() - t < sec:
        app.processEvents()
        time.sleep(0.02)


for _g, pages in NAV:
    for key, label, _c in pages:
        try:
            w.go(key)
            pump(0.4)
            page = w.pages[key]
            page._do_refresh()
            if page.error.isVisible():
                errors.append(f"{key}: {page.error.text()}")
            # exercise page-specific actions
            if key == "plate":
                for mode in ("buck", "defl", "vib"):
                    page.mode.set(mode)
                    page.solve()
                    if page.error.isVisible():
                        errors.append(f"plate/{mode}: {page.error.text()}")
            if key == "analysis":
                for i in range(page.tabs.count()):
                    page.tabs.setCurrentIndex(i)
                    page._do_refresh()
                    if page.error.isVisible():
                        errors.append(f"analysis tab {i}: {page.error.text()}")
                page.tabs.setCurrentIndex(4)
            if key == "bodies":
                page.tabs.setCurrentIndex(1)
                page._do_refresh()
                if page.error.isVisible():
                    errors.append(f"bodies/laminate: {page.error.text()}")
                page.tabs.setCurrentIndex(0)
                page._do_refresh()
            if key == "monocoque":
                for c in ("zone", "mass", "twist", "sw"):
                    page.color.set(c)
                    page._do_refresh()
                for i in range(len(page._m()["stations"])):
                    page._select(i)
                    page.xy.grab(); page.xz.grab()
                m = page._m()
                from compstudio.ui.tub_sketch import insert_station, delete_station
                k = insert_station(m, (m["stations"][1]["x"] + m["stations"][2]["x"]) / 2)
                page._rebuild(); page._do_refresh()
                delete_station(m, k); page._rebuild(); page._do_refresh()
                if page.error.isVisible():
                    errors.append(f"monocoque 2D edit: {page.error.text()}")
            if key == "testdata":
                from PySide6.QtTest import QTest
                # perimeter shear peaks: click a parsed point as 1st peak, export the chart
                page.example(); page._do_refresh()
                _ch = page.pk_chart; _ch.resize(1200, 470)
                if _ch.info is None:
                    errors.append("testdata: no peak chart for a panel with a shear curve")
                else:
                    _X, _Y = _ch._map(); _k = int(_ch.info["idx"][100])
                    QTest.mouseClick(_ch, Qt.LeftButton, Qt.NoModifier, __import__("PySide6.QtCore", fromlist=["QPoint"]).QPoint(round(_X(_ch.info["d"][_k])), round(_Y(_ch.info["P"][_k]))))
                    if page.cur()["tests"]["ps"].get("peaks", {}).get("p1") != _k:
                        errors.append(f"testdata: peak mark ({page.cur()['tests']['ps'].get('peaks')} vs {_k})")
                    import tempfile as _tf2
                    from compstudio.ui.peak_chart import save_matplotlib as _spk
                    _f = os.path.join(_tf2.mkdtemp(), "pk.png"); _spk(page._peak_info(), _f)
                    if not os.path.getsize(_f):
                        errors.append("testdata: peak chart export")
                    page.clear_peaks()
                # parsed points / max gradient card 
                page.example(); page._do_refresh()
                page.gtest.set("3pb"); page._grad_view()
                if "points" not in page.gnote.text():
                    errors.append(f"testdata: gradient chart ({page.gnote.text()})")
                import tempfile as _tf
                _png = os.path.join(_tf.mkdtemp(), "g.png")
                from compstudio.ui.gradient_chart import save_matplotlib as _sm
                _sm(page._grad_ci(page.cur(), "3pb")[0], _png)
                if not os.path.getsize(_png):
                    errors.append("testdata: gradient chart export")
                # displacement-from-0 toggle for exports: per panel test, real clicks
                QTest.mouseClick(page.g_d0, Qt.LeftButton, pos=page.g_d0.rect().bottomLeft() + __import__("PySide6.QtCore", fromlist=["QPoint"]).QPoint(8, -6))
                if not tp_mod.export_d_zero(page.cur(), "3pb") or tp_mod.export_d_zero(page.cur(), "ps"):
                    errors.append("testdata: displacement-from-0 toggle (3pb)")
                page.gtest.set("ps"); page._grad_view()
                if page.g_d0.isChecked():
                    errors.append("testdata: d0 checkbox does not follow the test")
                page.pk_d0.setChecked(True)
                if not tp_mod.export_d_zero(page.cur(), "ps"):
                    errors.append("testdata: displacement-from-0 toggle (ps)")
                page.gtest.set("3pb"); page._grad_view()
                # real button clicks must pass the test type (regression: clicked(False) used to replace it)
                from PySide6.QtTest import QTest
                from PySide6.QtWidgets import QPushButton
                got = []
                orig = (page.import_curve, page.reselect)
                page.import_curve = lambda t: got.append(t)
                page.reselect = lambda t: got.append(t)
                for b in page.findChildren(QPushButton):
                    if b.text() in ("Import raw data…", "Re-select columns…"):
                        QTest.mouseClick(b, Qt.LeftButton)
                page.import_curve, page.reselect = orig
                if sorted(got) != ["3pb", "3pb", "ps", "ps"]:
                    errors.append(f"testdata: buttons pass {got}")
                import tempfile
                from PySide6.QtGui import QImage, QColor as _QC
                page.example()
                page._do_refresh()
                tmp = tempfile.mkdtemp()
                img = os.path.join(tmp, "panel_photo.png")
                q = QImage(320, 200, QImage.Format_RGB32); q.fill(_QC("#4f8cff")); q.save(img)
                page.pmedia.add_paths([img])
                page.tw["3pb"]["media"].add_paths([img])
                page.pmedia.list.setCurrentRow(0)
                if page.viewer.stack.currentWidget() is not page.viewer.img:
                    errors.append("testdata: picture not shown in the viewer")
                # video overlay (painted without a player: offscreen has no video backend)
                v = page.viewer
                pn0 = page.cur()
                fake = os.path.join(tmp, "run.mp4"); open(fake, "wb").write(b"0")
                mv = _tp_new = __import__("compstudio.testpanels", fromlist=["x"]).new_media(fake)
                v.m, v.ctx = mv, dict(curves={k: pn0["tests"][k]["curve"] for k in ("3pb", "ps")}, default_test="3pb", on_change=lambda: None)
                v._load_sync(); v.sy_t.set(5.0); v._fake_pos = 3000; v.sync_here()
                v.stack.setCurrentWidget(v.gview); v._fit(); v.grab()
                if v.overlay_curve() is None or abs(mv["sync"]["offset"] - (3.0 - 5.0)) > 1e-9:
                    errors.append("testdata: video sync / overlay")
                # picture overlay + curve box drawn onto a frame exactly where the fractions say (shared with the export)
                from PySide6.QtGui import QImage as _QI, QColor as _QC2
                pn0["media"].append(__import__("compstudio.testpanels", fromlist=["x"]).new_media(img))
                v.ctx["images"] = [pn0["media"][-1]]
                mv["overlays"] = [dict(media=pn0["media"][-1]["id"], x=0.5, y=0.1, w=0.2, opacity=1.0, show=True)]
                v.sync["box"] = dict(x=0.05, y=0.5, w=0.3)
                frame = _QI(640, 360, _QI.Format_RGB32); frame.fill(_QC2("#000000"))
                v.compose(frame, 3.0)
                px = frame.pixelColor(int(0.6 * 640), int(0.1 * 360 + 10))
                box = frame.pixelColor(int(0.05 * 640 + 5), int(0.5 * 360 + 60))
                if (px.red(), px.green(), px.blue()) != (0x4f, 0x8c, 0xff) or box.red() + box.green() + box.blue() == 0:
                    errors.append(f"testdata: overlays on exported frame ({px.name()}, {box.name()})")
                v.sync.pop("box", None); mv["overlays"] = []
                # pick a force data point by clicking the picker plot, then sync the frame to it
                v.sync_box.show(); v.picker.resize(900, 210)
                X, Y = v.picker._map(); cc = v.overlay_curve(); k = len(cc["t"]) // 2
                QTest.mouseClick(v.picker, Qt.LeftButton, Qt.NoModifier, __import__("PySide6.QtCore", fromlist=["QPoint"]).QPoint(round(X(cc["t"][k])), round(Y(cc["P"][k]))))
                v.sync_here(); v.picker.grab()
                if v.picker.sel != k or abs(mv["sync"]["offset"] - (3.0 - cc["t"][k])) > 1e-9:
                    errors.append(f"testdata: data point picker (sel {v.picker.sel}, expected {k})")
                page.new_panel(); page._do_refresh()
                page.list.setCurrentRow(0)
                a = page.cur()
                b = page.panels()[-1]
                from compstudio import testpanels as _tp
                _tp.combine_panels(page.store.p, a["id"], b["id"]); page._fill(a["id"]); page._do_refresh()
                if page.error.isVisible():
                    errors.append(f"testdata: {page.error.text()}")
                if len(page.ov_rows) != len(page.panels()):
                    errors.append("testdata: overview rows")
                # correlation with theory (embedded at the bottom of Test data): panels of a second layup, fit types, untick, apply
                cp = page.corr
                page.filter.set(page.store.p["sandwiches"][1]["id"]); page.example(); page.filter.set("*"); page._do_refresh()
                for kind in ("mean", "power", "linear"):
                    cp.fit.set(kind); cp._save_fit(kind); page._do_refresh()
                    if page.error.isVisible():
                        errors.append(f"testdata/corr/{kind}: {page.error.text()}")
                if not cp.rows or any("error" in r for r in cp.rows):
                    errors.append(f"testdata/corr: rows {[r.get('error') for r in cp.rows]}")
                cp.table.item(0, 0).setCheckState(Qt.Unchecked)
                if not tp_mod.is_excluded(page.store.p, tp_mod.find_panel(page.store.p, cp.rows[0]["panel"]), cp.rows[0]["test"]):
                    errors.append("testdata/corr: untick did not exclude")
                cp.su["3pb"]["kMethod"].set("fit"); cp._save_setup("3pb"); page._do_refresh()
                cp.apply_kd()
                if "Applied" not in cp.kd_note.text():
                    errors.append(f"testdata/corr: apply ({cp.kd_note.text()})")
                cp.table.selectRow(0); cp._open_panel(0)
                if page.error.isVisible():
                    errors.append(f"testdata/corr: {page.error.text()}")
            if key == "fs_zones":
                page.zt.selectRow(2)
                page.add_layup()
                page._do_refresh()
                page.del_layup()
            if key == "fs_opt":
                page.run()
                if page.error.isVisible():
                    errors.append(f"fs_opt: {page.error.text()}")
            pump(2.5 if out_dir else 0.6)
            if page.error.isVisible():
                errors.append(f"{key} (after actions): {page.error.text()}")
            if out_dir:
                os.makedirs(out_dir, exist_ok=True)
                w.grab().save(os.path.join(out_dir, f"{key}.png"))
            print(f"ok   {key}")
        except Exception:
            errors.append(f"{key}: {traceback.format_exc()}")
            print(f"FAIL {key}")

w.store.dirty = False
w.close()
print("\n".join(errors) if errors else "ALL PAGES OK")
sys.exit(1 if errors else 0)
