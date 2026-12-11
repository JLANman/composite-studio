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
from compstudio.ui.pages import fs as fs_mod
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
                # through-thickness profiles: both axes systems, with and without a thermal load, plus a sandwich section
                from compstudio.core.clt import LoadCase as _LC, solve_response as _sr
                from compstudio.ui.pages.analysis import profile_fig as _pf
                from compstudio import project as _prj
                page.tabs.setCurrentIndex(0)
                for ax in ("xy", "12"):
                    for dT in (0.0, -100.0):
                        page.respAxes.set(ax); page.dT.set(dT)
                        page._do_refresh()
                        if page.error.isVisible():
                            errors.append(f"analysis profiles {ax} dT={dT}: {page.error.text()}")
                page.dT.set(0.0)
                sw = (page.store.p.get("sandwiches") or [None])[0]
                if sw:
                    Ls = _prj.sandwich(page.store.p, sw["id"])[1].full
                    rs = _sr(Ls, _LC(N=(100, 0, 0), M=(10, 0, 0), dT=-80))
                    for kind in ("strain", "stress"):
                        for ax in ("xy", "12"):
                            fig = _pf(Ls, rs, kind, ax, "t")
                            if len(fig["data"]) != 8 or not any("core" in a_["text"] for a_ in fig["layout"]["annotations"]):
                                errors.append(f"sandwich profile {kind}/{ax}: unexpected figure")
                page.tabs.setCurrentIndex(4)
            if key == "bodies":
                page.tabs.setCurrentIndex(1)
                page._do_refresh()
                if page.error.isVisible():
                    errors.append(f"bodies/laminate: {page.error.text()}")
                page.tabs.setCurrentIndex(0)
                page._do_refresh()
            if key == "testdata":
                # support span on the 3PB card = the current panel's own span; the set-up at the bottom is the default
                page.example(); page._do_refresh()
                _pn, _L = page.cur(), page.tw["3pb"]["fix"]["L"]
                _L.set(350); _L.value.emit(350.0); page._do_refresh()
                _su = tp_mod.corr_settings(page.store.p)["setup"]["3pb"]["params"]
                if tp_mod.setup_for(page.store.p, _pn, "3pb")["params"]["L"] != 350 or _su["L"] != 400:
                    errors.append("testdata: per-panel support span not applied")
                page.corr.su["3pb"]["L"].set(420); page.corr.su["3pb"]["L"].value.emit(420.0); page._do_refresh()
                if _L.get() != 350 or "Own values" not in page.tw["3pb"]["fixnote"].text():
                    errors.append("testdata: panel's own span lost when the set-up changes")
                page._reset_fixture("3pb"); page._do_refresh()
                if _L.get() != 420 or "fixture" in _pn["tests"]["3pb"]:
                    errors.append("testdata: 'Use set-up values' did not reset the panel span")
                page.corr.su["3pb"]["L"].set(400); page.corr.su["3pb"]["L"].value.emit(400.0); page._do_refresh()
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
            if key == "laminate":
                # drag ply 1 by its row number onto row 3 (real mouse events on the row header)
                from PySide6.QtTest import QTest
                from PySide6.QtCore import QPoint
                _t = page.layers; _L = page.cur()["layers"]
                _before = [dict(x) for x in _L]
                _t.resize(600, 400); _t.show(); app.processEvents()
                _vh = _t.verticalHeader(); _vp = _vh.viewport()
                _p0 = QPoint(_vh.width() // 2, _vh.sectionViewportPosition(0) + _vh.sectionSize(0) // 2)
                _p2 = QPoint(_vh.width() // 2, _vh.sectionViewportPosition(2) + _vh.sectionSize(2) * 3 // 4)
                QTest.mousePress(_vp, Qt.LeftButton, Qt.NoModifier, _p0)
                for _k in range(1, 11):
                    QTest.mouseMove(_vp, _p0 + (_p2 - _p0) * _k / 10)
                QTest.mouseRelease(_vp, Qt.LeftButton, Qt.NoModifier, _p2)
                app.processEvents()
                if [x["angle"] for x in _L] != [x["angle"] for x in _before[1:3] + _before[:1] + _before[3:]]:
                    errors.append(f"laminate: ply drag gave {[x['angle'] for x in _L]} from {[x['angle'] for x in _before]}")
                _t.move_row(2, 0)
                if [x["angle"] for x in _L] != [x["angle"] for x in _before]:
                    errors.append("laminate: move_row back")
                if [_vh.visualIndex(i) for i in range(_t.rowCount())] != list(range(_t.rowCount())):
                    errors.append("laminate: row header left out of order")
            if key == "bodies":
                _sl = [w for w in page.findChildren(__import__("compstudio.ui.common", fromlist=["ComboSlider"]).ComboSlider)]
                if not _sl or _sl[0].slider.maximum() != page.ply.count() - 1:
                    errors.append("bodies: ply slider missing or wrong range")
                else:
                    _sl[0].slider.setValue(1)
                    if page.ply.currentIndex() != 1:
                        errors.append("bodies: slider did not pick the ply material")
            if key == "tube":
                # every quantity in the 3D and the unfolded view; external pressure and column buckling
                page.p.set(-0.2); page.p.value.emit(-0.2); page._do_refresh()
                for _v in ("3d", "2d"):
                    page.view.set(_v)
                    for _q in [page.qty.itemData(i) for i in range(page.qty.count())]:
                        page.qty.set(_q); page._field_view()
                        if page.error.isVisible():
                            errors.append(f"tube {_v}/{_q}: {page.error.text()}")
                # the ply slider: every per-ply quantity, dragged with the mouse; "All plies" at the top
                from PySide6.QtTest import QTest
                from PySide6.QtCore import QPoint
                _s = page.ply_slider; _sl = _s.slider
                page.view.set("2d"); page.qty.set("SF"); page._field_view()
                _s.resize(58, 400); _s.show(); app.processEvents()
                if not _sl.isEnabled() or _sl.maximum() != page.ply.count() - 1 or page.ply.id() != "all":
                    errors.append(f"tube: ply slider state for SF ({_sl.isEnabled()}, {_sl.maximum()}, {page.ply.id()})")
                _hx = _sl.width() // 2
                QTest.mousePress(_sl, Qt.LeftButton, Qt.NoModifier, QPoint(_hx, 8))
                for _k in range(1, 21):
                    QTest.mouseMove(_sl, QPoint(_hx, 8 + (_sl.height() - 16) * _k // 20))
                QTest.mouseRelease(_sl, Qt.LeftButton, Qt.NoModifier, QPoint(_hx, _sl.height() - 8))
                app.processEvents()
                if page.ply.currentIndex() != page.ply.count() - 1:
                    errors.append(f"tube: dragging the ply slider picked {page.ply.currentIndex()} of {page.ply.count()}")
                for _q in ("SF", "ex", "s1", "t12"):
                    page.qty.set(_q); page._field_view()
                    _v1 = page._field_values(_q).copy(); _sl.setValue(1); _v0 = page._field_values(_q)
                    if not _sl.isEnabled() or _v1.shape != _v0.shape:
                        errors.append(f"tube: ply slider with {_q}")
                _sl.setValue(1)
                page.qty.set("umag"); page._field_view()
                if _sl.isEnabled():
                    errors.append("tube: ply slider enabled for the deflection")
                _sl.setValue(0)
                page.view.set("3d"); page.p.set(0); page.p.value.emit(0.0); page._do_refresh()
            if key in ("openhole", "bolted", "bonded"):
                # every section kind: laminate, sandwich as is, sandwich skins only (and a metal / sandwich plate 2)
                _secs = [page.p1, page.p2] if key == "bolted" else [page.sec]
                for _sec in _secs:
                    for _k in [_sec.kind.itemData(i) for i in range(_sec.kind.count())]:
                        _sec.kind.set(_k); page._do_refresh()
                        if page.error.isVisible():
                            errors.append(f"{key} {_k}: {page.error.text()}")
                        if _k == "sw" and key == "bolted" and not any("t · skins" in page.tiles.g.itemAt(i).widget().findChildren(
                                __import__("PySide6.QtWidgets", fromlist=["QLabel"]).QLabel)[0].text() for i in range(page.tiles.g.count())):
                            errors.append("bolted: no skin thickness tile for a sandwich plate")
                    _sec.kind.set("metal" if _sec is getattr(page, "p2", None) else "lam"); page._do_refresh()
            if key == "shell":
                # every shape and element type, every quantity in 3D and unfolded 2D, a sandwich, an imported mesh
                import tempfile as _tf
                if page.r is None or page.error.isVisible():
                    errors.append(f"shell: first solve {page.error.text()}")
                for _sh in ("flat", "cyl", "cone", "dome"):
                    for _et in ("quad", "tri"):
                        page.shape.set(_sh); page.etype.set(_et)
                        if _sh == "dome":
                            page.Ry.set(-600); page.Ry.value.emit(-600.0)
                        page._do_refresh()  # rebuilds the support rows for this shape's edges; pin the two ends
                        for _nm, _cb in page._sup_rows.items():
                            _cb.set("pinned" if _nm in ("Edge x = 0", "Edge x = L", "End x = 0", "End x = L") else "free")
                        page._do_refresh()
                        if page.error.isVisible() or page.r is None:
                            errors.append(f"shell {_sh}/{_et}: {page.error.text()}")
                page.shape.set("cyl"); page.etype.set("quad"); page._do_refresh()
                for _v in ("3d", "2d"):
                    page.view.set(_v)
                    for _q in [page.qty.itemData(i) for i in range(page.qty.count())]:
                        page.qty.set(_q)
                        for _pi in range(page.ply.count()):
                            page.ply.setCurrentIndex(_pi); page._field_view()
                        if page.error.isVisible():
                            errors.append(f"shell {_v}/{_q}: {page.error.text()}")
                page.view.set("3d"); page.axes.setChecked(True); page.qty.set("SF")
                page.ply_slider.slider.setValue(1)
                if page.ply.currentIndex() != 1 or not page.ply_slider.slider.isEnabled():
                    errors.append("shell: ply slider")
                page.qty.set("umag")
                if page.ply_slider.slider.isEnabled():
                    errors.append("shell: ply slider enabled for the deflection")
                # sandwich panels (default) and solid laminates: core shear SF tile, core plies in the ply list
                def _tile_names():
                    from PySide6.QtWidgets import QLabel as _QL
                    return [page.tiles.g.itemAt(i).widget().findChildren(_QL)[0].text() for i in range(page.tiles.g.count())]
                page.kind.set("sw"); page._do_refresh()
                if page.error.isVisible() or "Core shear SF" not in _tile_names():
                    errors.append(f"shell sandwich: {page.error.text()} {_tile_names()}")
                for _q in ("SF", "SFc", "tau"):
                    page.qty.set(_q); page._field_view()
                    _labels = [page.ply.itemText(i) for i in range(page.ply.count())]
                    if (_q != "SFc") and not any(": core " in t for t in _labels):
                        errors.append(f"shell sandwich: no core in the ply list for {_q}")
                    for _pi in range(page.ply.count()):
                        page.ply.setCurrentIndex(_pi); page._field_view()
                page.qty.set("s1"); page._field_view()
                if any(": core " in page.ply.itemText(i) for i in range(page.ply.count())):
                    errors.append("shell sandwich: core listed for σ1")
                page.kind.set("lam"); page._do_refresh()
                if page.error.isVisible() or "Core shear SF" in _tile_names():
                    errors.append(f"shell laminate: {page.error.text()}")
                page.kind.set("sw"); page._do_refresh()
                # an imported OBJ (quads) clamped along x = 0 by a support region
                from compstudio.core import shell as _S
                _q = _S.surface_mesh("cyl", 300, R=150, arc=90, size=15)
                _d = _tf.mkdtemp(); _f = os.path.join(_d, "panel.obj")
                with open(_f, "w") as _fh:
                    _fh.write("".join(f"v {a} {b} {c}\n" for a, b, c in _q.nodes) + "".join("f " + " ".join(str(i + 1) for i in e) + "\n" for e in _q.elems))
                page._mesh_path = _f; page.source.set("mesh")
                page.boxes[0][0].set("clamped"); page.boxes[0][1].set("X"); page.boxes[0][2].set(0); page.boxes[0][3].set(0)
                page._do_refresh()
                if page.error.isVisible() or page.r is None or "panel.obj" not in page.minfo.text():
                    errors.append(f"shell import: {page.error.text()} {page.minfo.text()}")
                page.subdiv.set("1"); page._do_refresh()
                if page.error.isVisible() or page.r["n_elems"] != 4 * len(_q.elems):
                    errors.append(f"shell subdivide: {page.error.text()}")
                page.view.set("2d"); page._field_view()
                if page.view.id() != "3d":
                    errors.append("shell: unfolded view allowed for an imported mesh")
                page.boxes[0][0].set("off"); page._do_refresh()
                if "not held" not in page.error.text() and "No supports" not in page.error.text():
                    errors.append(f"shell: no error for an unsupported mesh ({page.error.text()})")
                page.subdiv.set("0"); page.source.set("param"); page._do_refresh()
            if key == "fs_zones":
                page.zt.selectRow(2)
                page.add_layup()
                page._do_refresh()
                page.del_layup()
                # panel heights typed as a list, tested-panel picker, theory + test rows
                page.lt.selectRow(0)
                hc = [c[0] for c in page.lt.cols].index("heights")
                page.lt.item(0, hc).setText("275; 320")
                page._do_refresh()
                lay = page._zone()["layups"][0]
                if lay["heights"] != [275.0, 320.0]:
                    errors.append(f"fs_zones heights: {lay['heights']}")
                w.go("testdata"); w.pages["testdata"].example(); w.go("fs_zones")  # synthetic tested panels
                tested = [pn for pn in page.store.p["panels"] if any(tp_mod.has_curve(pn, t) for t in tp_mod.PANEL_TESTS)]
                if not tested:
                    errors.append("fs_zones: example produced no tested panels")
                else:
                    lay["sandwich"] = tested[0]["sandwich"]; lay["testPanels"] = None
                    page._do_refresh(); page.lt.selectRow(0); page._fill_tests()
                    if page.tests_box.count() == 0:
                        errors.append("fs_zones: no tested panels listed")
                    from compstudio.ui.pages.fs import RESULT_HEAD as _RH; _bi = _RH.index("Basis")
                    if not any(r[_bi].startswith("Test: ") for r in page.rows):
                        errors.append("fs_zones: no tested-panel result rows")
                    n_test = sum(r[_bi].startswith("Test: ") for r in page.rows)
                    page._set_tests([]); page._do_refresh()
                    if sum(r[_bi].startswith("Test: ") for r in page.rows) >= n_test:
                        errors.append("fs_zones: 'Theory only' kept the tested rows")
                    page._set_tests(None); page._do_refresh()
                    page.chart_zone.set(page._zone()["id"]); page._zone_chart()
                    if page.error.isVisible():
                        errors.append(f"fs_zones chart: {page.error.text()}")
            if key == "fs_opt":
                page.run()
                if page.error.isVisible():
                    errors.append(f"fs_opt: {page.error.text()}")
                # fixed face / core-side plies, a second material, a custom angle; then adopt the lightest
                page._add_fixed("outer"); page.outer.item(0, 1).setText("45")
                page._add_fixed("inner")
                ud = next(x["id"] for x in page.store.p["plies"] if "ud" in x["id"])
                page._do_refresh()
                box = dict(page.mats.boxes)[ud]
                box.click()  # a real click on an unticked material
                if ud not in page._o()["materials"]:
                    errors.append("fs_opt: clicking a material did not select it")
                page.angs["pm21"].click()
                if "pm21" not in page._o()["angles"] or not any("±21°" in l for l, _d in fs_mod.opt_options(page.store.p, page._o())):
                    errors.append("fs_opt: ±21° pair not offered")
                page.angs["pm21"].click()
                page.custom.setText("15"); page.custom.editingFinished.emit()
                page._o()["nMax"] = 2; page._do_refresh()
                page.run()
                if page.error.isVisible() or not page.passing:
                    errors.append(f"fs_opt (fixed plies): {page.error.text() or 'nothing passes'}")
                else:
                    d = page.describe(page.passing[0])
                    if not (d.startswith("+45°") and d.endswith(page.describe(page.passing[0]).split(" | ")[-1])):
                        errors.append(f"fs_opt describe: {d}")
                    n_lam = len(page.store.p["laminates"]); page.adopt(0)
                    lam = page.store.p["laminates"][-1]
                    if len(page.store.p["laminates"]) != n_lam + 1 or lam["layers"][0]["angle"] != 45.0:
                        errors.append(f"fs_opt adopt: {lam['layers'][:2]}")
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
