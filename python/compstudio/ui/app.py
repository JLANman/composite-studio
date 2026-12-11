"""Main window: sidebar navigation, lazily created pages, File menu, autosave."""
from __future__ import annotations

import importlib
import os
import sys
import traceback

from PySide6.QtCore import QTimer, Qt
from PySide6.QtGui import QAction, QKeySequence
from PySide6.QtWidgets import (QApplication, QFileDialog, QLabel, QMainWindow, QMessageBox, QSplitter, QStackedWidget,
                               QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget)

from .. import project as prj
from .common import C, Store, apply_theme

NAV = [
    ("Ply design", [("library", "Material library", "materials:LibraryPage"),
                    ("plycalc", "Ply calculator", "materials:PlyCalcPage"),
                    ("micro", "Micromechanics", "materials:MicroPage")]),
    ("Laminate", [("laminate", "Laminate builder", "laminate:LaminatePage"),
                  ("analysis", "Laminate analysis", "analysis:AnalysisPage"),
                  ("bodies", "3D failure bodies", "bodies:BodiesPage")]),
    ("Structures", [("plate", "Plate (buckling · deflection · vibration)", "structures:PlatePage"),
                    ("beam", "Beam / column", "structures:BeamPage"),
                    ("sandwich", "Sandwich panels", "structures:SandwichPage"),
                    ("tube", "Tube / pressure vessel", "structures:TubePage"),
                    ("shell", "Shell: curved surfaces & meshes (WIP)", "shell:ShellPage")]),
    ("Joints", [("openhole", "Open hole", "joints:OpenHolePage"),
                ("bolted", "Bolted joint", "joints:BoltedPage"),
                ("bonded", "Bonded joint", "joints:BondedPage")]),
    ("Formula Student", [("fs_zones", "SES zones & equivalency", "fs:ZonesPage"),
                         ("testdata", "Test data & correlation", "testdata:TestDataPage"),
                         ("fs_opt", "Layup optimiser (WIP)", "fs:OptimiserPage"),
                         ("fs_inserts", "Inserts & hard-points (WIP)", "fs:InsertsPage"),
                         ("fs_rules", "Assumptions & rules", "fs:RulesPage")]),
    ("Reference", [("wiki", "Wiki", "wiki:WikiPage")]),
]


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("Composite Studio")
        self.resize(1500, 950)
        p = None
        if not prj.autosave_path().exists() and prj.legacy_autosave_path().exists():
            try:  # first start after the switch to .pfoerd: convert the old autosave (it is kept in _old_csproj_json)
                from .. import convert
                convert.convert_file(prj.legacy_autosave_path())
            except Exception:
                traceback.print_exc()
        a = None
        for path in (prj.autosave_path(), prj.legacy_autosave_path()):  # the old .csproj.json autosave is read once
            if path.exists():
                try:
                    a = prj.load_autosave(path)
                    break
                except Exception:
                    traceback.print_exc()
        self._startup_note = None
        if a and a["path"] and a["changed"] and not a["unsaved"]:
            try:  # the project file is newer than the autosave (e.g. replaced by a teammate's copy): open the file
                a.update(project=prj.load(a["path"]), sig=prj.file_sig(a["path"]), changed=False)
            except Exception:
                traceback.print_exc()
        elif a and a["path"] and a["changed"]:
            self._startup_note = (f"{a['path']}\n\nchanged on disk since your last session, and you have unsaved changes to it. "
                                  "The unsaved version is shown; saving overwrites the file. Use Save As to keep both.")
        p = a["project"] if a else prj.default_project()
        self._suggest = None  # file name offered by Save As for a project opened from an old .csproj.json
        self.store = Store(p)
        # the autosave remembers the project file and unsaved changes, so Save, the close prompt and Open keep working after a restart
        self.store.path, self.store.dirty = (a["path"], a["unsaved"]) if a else (None, False)
        self._file_sig = a["sig"] if a and a["path"] else None
        self.store.changed.connect(lambda _s: (self._autosave.start(), self._title()))
        self.store.replaced.connect(self._rebuild_pages)
        self._autosave = QTimer(self, singleShot=True, interval=1500)
        self._autosave.timeout.connect(self._do_autosave)

        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setIndentation(12)
        self.tree.setMinimumWidth(250)
        self.items = {}
        for group, pages in NAV:
            g = QTreeWidgetItem([group.upper()])
            g.setFlags(Qt.ItemIsEnabled)
            g.setForeground(0, Qt.gray)
            self.tree.addTopLevelItem(g)
            for key, label, _cls in pages:
                it = QTreeWidgetItem([label])
                it.setData(0, Qt.UserRole, key)
                g.addChild(it)
                self.items[key] = it
            g.setExpanded(True)
        self.tree.currentItemChanged.connect(lambda it, _p: it and it.data(0, Qt.UserRole) and self.go(it.data(0, Qt.UserRole)))

        side = QWidget()
        sl = QVBoxLayout(side)
        sl.setContentsMargins(0, 0, 0, 0)
        brand = QLabel(f"<b style='font-size:13pt'>Composite Studio</b><br><span style='color:{C['muted']}'>laminates · sandwich · FS monocoque</span>")
        brand.setContentsMargins(14, 12, 10, 8)
        sl.addWidget(brand)
        sl.addWidget(self.tree)
        side.setStyleSheet(f"background:{C['panel']}")

        self.stack = QStackedWidget()
        self.pages = {}
        split = QSplitter()
        split.addWidget(side)
        split.addWidget(self.stack)
        split.setStretchFactor(1, 1)
        split.setSizes([260, 1240])
        self.setCentralWidget(split)
        self._menu()
        self._title()
        self.go("laminate")

    # ------------------------------------------------------------ navigation
    def _cls(self, key):
        for _g, pages in NAV:
            for k, _l, path in pages:
                if k == key:
                    mod, cls = path.split(":")
                    return getattr(importlib.import_module(f"compstudio.ui.pages.{mod}"), cls)
        raise KeyError(key)

    def go(self, key, arg=None):
        if key not in self.pages:
            try:
                self.pages[key] = self._cls(key)(self.store, self.go)
            except Exception:
                traceback.print_exc()
                QMessageBox.critical(self, "Page error", traceback.format_exc())
                return
            self.stack.addWidget(self.pages[key])
        page = self.pages[key]
        if arg is not None and hasattr(page, "open_arg"):
            page.open_arg(arg)
        self.stack.setCurrentWidget(page)
        it = self.items.get(key)
        if it and self.tree.currentItem() is not it:
            self.tree.blockSignals(True)
            self.tree.setCurrentItem(it)
            self.tree.blockSignals(False)

    def _rebuild_pages(self):
        cur = next((k for k, v in self.pages.items() if v is self.stack.currentWidget()), "laminate")
        for v in self.pages.values():
            self.stack.removeWidget(v)
            v.deleteLater()
        self.pages = {}
        self.go(cur)
        self._title()
        self._autosave.start()  # the autosave follows the newly opened project (and its file)

    # ------------------------------------------------------------ files
    def _menu(self):
        m = self.menuBar().addMenu("&File")
        for text, key, fn in [("&New project", QKeySequence.New, self.new), ("&Open…", QKeySequence.Open, self.open),
                              ("&Save", QKeySequence.Save, lambda: self.save(False)), ("Save &as…", QKeySequence.SaveAs, lambda: self.save(True))]:
            a = QAction(text, self)
            a.setShortcut(key)
            a.triggered.connect(fn)
            m.addAction(a)
        m.addSeparator()
        z = QAction("&Export project with media (.zip)…", self)
        z.triggered.connect(lambda: self.export_zip())
        m.addAction(z)
        m.addSeparator()
        q = QAction("E&xit", self)
        q.triggered.connect(self.close)
        m.addAction(q)
        h = self.menuBar().addMenu("&Help")
        a = QAction("Wiki", self)
        a.setShortcut("F1")
        a.triggered.connect(lambda: self.go("wiki"))
        h.addAction(a)

    def _title(self):
        name = self.store.path or "Untitled"
        self.setWindowTitle(f"Composite Studio — {name}{' •' if self.store.dirty else ''}")

    def _confirm_discard(self):
        if not self.store.dirty:
            return True
        return QMessageBox.question(self, "Unsaved changes", "Discard unsaved changes?") == QMessageBox.Yes

    def new(self):
        if self._confirm_discard():
            self._file_sig = None
            self.store.replace(prj.default_project())
            self._suggest = None

    def open(self):
        if not self._confirm_discard():
            return
        path, _ = QFileDialog.getOpenFileName(self, "Open project", "", "Composite Studio project (*.pfoerd);;Older project (*.csproj.json *.json);;All files (*)")
        if path:
            self.open_path(path)

    def open_path(self, path):
        try:
            p = prj.load(path)
        except Exception as e:
            QMessageBox.critical(self, "Open failed", f"Could not read project:\n{e}")
            return
        if prj.is_legacy(path):
            # old format: never overwrite it; Save asks for the new .pfoerd name
            self.store.replace(p, None)
            self._suggest = str(prj.with_ext(path))
            self.store.dirty = True
            self._title()
        else:
            self._file_sig = prj.file_sig(path)
            self.store.replace(p, path)
            self._suggest = None

    def save(self, as_=False):
        path = self.store.path
        if as_ or not path:
            path, _ = QFileDialog.getSaveFileName(self, "Save project", path or self._suggest or "project" + prj.EXT,
                                                  f"Composite Studio project (*{prj.EXT})")
            if not path:
                return
            path = str(prj.with_ext(path))
        import copy
        from .. import testpanels
        before = copy.deepcopy([m for _p, _k, m in testpanels.all_media(self.store.p)])
        try:
            testpanels.update_rel(self.store.p, path)  # media links relative to the new project folder
            prj.save(self.store.p, path)
            self._file_sig = prj.file_sig(path)
            self.store.path, self.store.dirty, self._suggest = path, False, None
            self._title()
            self._do_autosave()  # the autosave now knows the file is saved
        except Exception as e:
            for m, old in zip([m for _p, _k, m in testpanels.all_media(self.store.p)], before):  # the links stay as they were
                m.clear(); m.update(old)
            QMessageBox.critical(self, "Save failed", str(e))

    def export_zip(self):
        """Project file + a media folder with every linked picture, video and raw file, in one .zip."""
        from PySide6.QtWidgets import QProgressDialog
        from .. import package
        name = package.project_name(self.store.path)
        start = os.path.join(os.path.dirname(self.store.path), name + ".zip") if self.store.path else name + ".zip"
        path, _ = QFileDialog.getSaveFileName(self, "Export project with media", start, "Zip archive (*.zip)")
        if not path:
            return
        if not path.lower().endswith(".zip"):
            path += ".zip"
        dlg = QProgressDialog("Collecting the project and its media …", "Cancel", 0, 1000, self)
        dlg.setWindowTitle("Export project with media")
        dlg.setMinimumDuration(300)

        def prog(done, total, cur):
            dlg.setValue(int(1000 * done / total))
            if cur:
                dlg.setLabelText(f"Adding {cur} …  ({done / 1e6:.0f} of {total / 1e6:.0f} MB)")
            QApplication.processEvents()

        try:
            res = package.export_zip(self.store.p, self.store.path, path, progress=prog, should_cancel=dlg.wasCanceled)
        except InterruptedError:
            dlg.close()
            return
        except Exception as e:
            dlg.close()
            QMessageBox.critical(self, "Export failed", str(e))
            return
        dlg.close()
        msg = (f"Saved {res['path']}\n\n{res['name']}{prj.EXT} and {res['files']} media file(s) ({res['bytes'] / 1e6:.1f} MB) in "
               f"{res['name']}_media/. Unzip it and open the .pfoerd — the media are found automatically.")
        if res["missing"]:
            msg += (f"\n\n{len(res['missing'])} linked file(s) were not found and are not included (listed in README.txt):\n"
                    + "\n".join(res["missing"][:8]))
        (QMessageBox.warning if res["missing"] else QMessageBox.information)(self, "Export project with media", msg)

    def _do_autosave(self):
        try:
            prj.save(self.store.p, prj.autosave_path(), session=dict(path=self.store.path, unsaved=self.store.dirty, sig=self._file_sig))
        except Exception:
            traceback.print_exc()

    def closeEvent(self, e):
        self._do_autosave()
        if self.store.dirty and self.store.path:
            r = QMessageBox.question(self, "Unsaved changes", "Save changes before closing?", QMessageBox.Save | QMessageBox.Discard | QMessageBox.Cancel)
            if r == QMessageBox.Cancel:
                e.ignore()
                return
            if r == QMessageBox.Save:
                self.save(False)
            elif r == QMessageBox.Discard:  # the next start opens the saved file, not the discarded changes
                try:
                    prj.save(prj.load(self.store.path), prj.autosave_path(),
                             session=dict(path=self.store.path, unsaved=False, sig=prj.file_sig(self.store.path)))
                except Exception:
                    traceback.print_exc()
        e.accept()


def _install_error_dialog(parent):
    """Uncaught errors in button handlers etc. are shown and logged (with pythonw there is no console, so they would
    otherwise vanish and the button would seem to do nothing)."""
    def hook(etype, value, tb):
        text = "".join(traceback.format_exception(etype, value, tb))
        try:
            with open(prj.autosave_dir() / "error.log", "a", encoding="utf-8") as fh:
                fh.write(text + "\n")
        except Exception:
            pass
        if sys.__stderr__:
            sys.__stderr__.write(text)
        QMessageBox.critical(parent, "Unexpected error",
                             f"{value}\n\nDetails were written to {prj.autosave_dir() / 'error.log'}.\n\n{text[-1500:]}")
    sys.excepthook = hook


def main():
    QApplication.setAttribute(Qt.AA_ShareOpenGLContexts)
    app = QApplication(sys.argv)
    app.setApplicationName("Composite Studio")
    apply_theme(app)
    w = MainWindow()
    w.show()
    _install_error_dialog(w)
    if w._startup_note:
        QMessageBox.warning(w, "Project file changed", w._startup_note)
    files = [a for a in sys.argv[1:] if not a.startswith("--") and os.path.isfile(a)]
    if files and "--screenshot" not in sys.argv:  # e.g. "Open with" / double-click on a .pfoerd file
        w.open_path(os.path.abspath(files[0]))
    if "--screenshot" in sys.argv:  # used for automated smoke tests
        i = sys.argv.index("--screenshot")
        page, out = sys.argv[i + 1], sys.argv[i + 2]
        w.go(page)
        QTimer.singleShot(int(sys.argv[i + 3]) if len(sys.argv) > i + 3 else 4000, lambda: (w.grab().save(out), app.quit()))
    sys.exit(app.exec())
