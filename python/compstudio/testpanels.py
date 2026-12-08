"""Physical test panels: one sandwich layup each, with a 3-point bend and a perimeter shear test.

A panel (project["panels"]):
    dict(id, name, sandwich, date, notes, media=[...],
         tests={"3pb": dict(curve=None | dict(d, P, source, synthetic), media=[...], notes=""),
                "ps":  dict(...same...)})

Media (pictures, raw videos, raw data files, other files) are *referenced*, not stored in the .pfoerd file
(videos are far too large for a file that is autosaved every few seconds):
    dict(id, kind="image"|"video"|"raw"|"file", name, path (absolute), rel (relative to the project folder), note)
A file is found again through `rel` (project folder moved together with its media), then `path`, then by name in
the project's `<project>_media` folder. `collect_media` copies everything into that folder for sharing.

Correlation with theory (project["corr"]): one test set-up per test type (fixture, stiffness method), the fit type of
the skin-thickness correlation and the panel tests left out of it:
    dict(setup={"3pb": dict(params, kMethod, nPoints, minDx, gradR2, window, drop), "ps": ...}, fit="linear",
         exclude={"3pb": [panel ids], "ps": [panel ids]})
Older projects stored the set-up in correlation series (project["tests"]); `corr_settings` takes it over once.
"""
from __future__ import annotations

import copy
import os
import shutil

import numpy as np
from pathlib import Path

from .core import materials as M

PANEL_TESTS = {"3pb": "3-point bend", "ps": "Perimeter shear"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp", ".heic"}
VIDEO_EXT = {".mp4", ".mov", ".avi", ".mkv", ".wmv", ".m4v", ".mpg", ".mpeg", ".webm", ".mts", ".m2ts"}
RAW_EXT = {".csv", ".txt", ".tsv", ".dat", ".xlsx", ".xls", ".is_tens", ".raw", ".tdms", ".mat"}
KIND_LABEL = {"image": "picture", "video": "video", "raw": "raw data", "file": "file"}


# ---------------------------------------------------------------- panels
def empty_test():
    return dict(curve=None, media=[], notes="")


def new_panel(name, sandwich, date="", notes="") -> dict:
    return dict(id=M.uid("panel"), name=name, sandwich=sandwich, date=date, notes=notes, media=[],
                tests={k: empty_test() for k in PANEL_TESTS})


def normalise_panel(pn: dict) -> dict:
    pn.setdefault("id", M.uid("panel"))
    pn.setdefault("name", "Panel")
    pn.setdefault("sandwich", "")
    pn.setdefault("date", "")
    pn.setdefault("notes", "")
    pn.setdefault("media", [])
    t = pn.setdefault("tests", {})
    for k in PANEL_TESTS:
        t.setdefault(k, empty_test())
        for key, v in empty_test().items():
            t[k].setdefault(key, v)
    return pn


def find_panel(p: dict, pid):
    return next((x for x in p.get("panels", []) if x["id"] == pid), None)


def unique_name(p: dict, name: str) -> str:
    names = {x["name"] for x in p.get("panels", [])}
    if name not in names:
        return name
    i = 2
    while f"{name} ({i})" in names:
        i += 1
    return f"{name} ({i})"


def has_curve(pn: dict, typ: str) -> bool:
    c = (pn.get("tests", {}).get(typ) or {}).get("curve")
    return bool(c and len(c.get("d", [])) >= 2)


def combine_panels(p: dict, keep_id: str, other_id: str) -> list[str]:
    """Merge panel `other` into `keep`: tests `keep` lacks are taken over, media and notes are added, series that used
    `other` use `keep`. `other` is removed. Returns messages about what could not be merged (both have a curve)."""
    keep, other = find_panel(p, keep_id), find_panel(p, other_id)
    if not keep or not other or keep is other:
        raise ValueError("Pick two different panels.")
    msgs, taken = [], set()
    for k in PANEL_TESTS:
        a, b = keep["tests"][k], other["tests"][k]
        if b.get("curve"):
            if a.get("curve"):
                msgs.append(f"{PANEL_TESTS[k]}: both panels have a curve; kept the one of “{keep['name']}”.")
            else:  # the whole test comes over with its curve (marked peaks, export settings, …); media and notes are joined below
                a.update({x: v for x, v in b.items() if x not in ("media", "notes")})
                taken.add(k)
        a["media"] += b.get("media", [])
        if b.get("notes"):
            a["notes"] = (a.get("notes", "") + "\n" + b["notes"]).strip()
    keep["media"] += other.get("media", [])
    if other.get("notes"):
        keep["notes"] = (keep.get("notes", "") + "\n" + other["notes"]).strip()
    if other.get("sandwich") and other["sandwich"] != keep.get("sandwich"):
        msgs.append(f"The layups differed; “{keep['name']}” keeps its layup.")
    for s in p.get("tests", []):
        for key in ("panels", "exclude"):
            if other_id in s.get(key, []):
                lst = [keep_id if x == other_id else x for x in s[key]]
                s[key] = list(dict.fromkeys(lst))
    ex = corr_settings(p)["exclude"]
    for typ in PANEL_TESTS:  # an exclusion follows the curve: only when the other panel's curve was taken over
        lst = ex.get(typ, [])
        if other_id in lst and typ in taken:
            lst = [keep_id if x == other_id else x for x in lst]
        ex[typ] = list(dict.fromkeys(x for x in lst if x != other_id))
    p["panels"] = [x for x in p["panels"] if x["id"] != other_id]
    return msgs


# ---------------------------------------------------------------- series ↔ panels
def uses_panels(series: dict) -> bool:
    """Old correlation series of a panel test type (3pb / ps); c273 series kept their own specimens."""
    return series.get("type") in PANEL_TESTS


def marked_peaks(pn: dict, typ: str):
    """(1st, 2nd) peak indices marked by hand on a test's stored curve, None where not marked."""
    t = (pn.get("tests") or {}).get(typ) or {}
    pk = t.get("peaks") or {}
    n = len((t.get("curve") or {}).get("P", []))
    ok = lambda i: int(i) if i is not None and 0 <= int(i) < n else None
    return ok(pk.get("p1")), ok(pk.get("p2"))


def migrate_tests(p: dict) -> dict:
    """Move the specimens of 3pb / ps series into panels (one panel per specimen, the series keeps them as members).
    Runs once per series (series that already have a "panels" list are left alone)."""
    panels = p.setdefault("panels", [])
    for pn in panels:
        normalise_panel(pn)
    for s in p.get("tests", []):
        if not uses_panels(s) or "panels" in s:
            continue
        ids, ex = [], []
        for sp in s.get("specimens", []):
            name = sp.get("name") or "Specimen"
            # same name, same layup and the other test type only: the same physical panel
            pn = next((x for x in panels if x["name"] == name and x.get("sandwich") == s.get("sandwich")
                       and not has_curve(x, s["type"]) and x["id"] not in ids), None)
            if pn is None:
                if any(x["name"] == name for x in panels):
                    name = unique_name(p, f"{s.get('name', 'Series')} / {name}")
                pn = new_panel(name, s.get("sandwich", ""))
                panels.append(pn)
            pn["tests"][s["type"]]["curve"] = dict(d=sp.get("d", []), P=sp.get("P", []), source=sp.get("source", ""),
                                                  synthetic=bool(sp.get("synthetic", False)))
            if sp.get("source"):
                pn["tests"][s["type"]]["media"].append(new_media(sp["source"], kind="raw"))
            ids.append(pn["id"])
            if not sp.get("enabled", True):
                ex.append(pn["id"])
        s["panels"], s["exclude"] = ids, ex
        s.pop("specimens", None)
    return p


# ---------------------------------------------------------------- media
def media_kind(path) -> str:
    ext = Path(path).suffix.lower()
    if ext in IMAGE_EXT:
        return "image"
    if ext in VIDEO_EXT:
        return "video"
    if ext in RAW_EXT:
        return "raw"
    return "file"


def new_media(path, kind=None, note="", project_path=None) -> dict:
    path = os.path.abspath(str(path))
    m = dict(id=M.uid("media"), kind=kind or media_kind(path), name=os.path.basename(path), path=path, rel="", note=note)
    _set_rel(m, project_path)
    return m


def _project_dir(project_path):
    return Path(project_path).resolve().parent if project_path else None


def media_dir(project_path) -> Path | None:
    if not project_path:
        return None
    pp = Path(project_path)
    name = pp.name[: -len(".pfoerd")] if pp.name.lower().endswith(".pfoerd") else pp.stem
    return pp.resolve().parent / f"{name}_media"


def _set_rel(m, project_path):
    d = _project_dir(project_path)
    if d is None:
        return
    try:
        m["rel"] = Path(os.path.relpath(m["path"], d)).as_posix()
    except ValueError:  # other drive
        m["rel"] = ""


def all_media(p: dict):
    """Yield (panel, test key or None, media dict) for every media item of every panel."""
    for pn in p.get("panels", []):
        for m in pn.get("media", []):
            yield pn, None, m
        for k, t in pn.get("tests", {}).items():
            for m in t.get("media", []):
                yield pn, k, m


def resolve_media(m: dict, project_path=None) -> str | None:
    """Existing file of a media item, or None if it cannot be found."""
    d = _project_dir(project_path)
    if d is not None and m.get("rel"):
        c = d / m["rel"]
        if c.exists():
            return str(c)
    if m.get("path") and os.path.exists(m["path"]):
        return m["path"]
    md = media_dir(project_path)
    if md is not None and md.is_dir():
        for f in md.rglob(m.get("name", "")):
            if f.is_file():
                return str(f)
    return None


def update_rel(p: dict, project_path):
    """Before saving to project_path: refresh the relative paths (and absolute paths of files that were found)."""
    for _pn, _k, m in all_media(p):
        f = resolve_media(m, project_path) or m.get("path")
        if f:
            m["path"] = os.path.abspath(f)
        _set_rel(m, project_path)


def _safe(name):
    import re
    return re.sub(r"[^\w\-. ]+", "_", name).strip() or "panel"


def collect_media(p: dict, project_path) -> tuple[int, list[str]]:
    """Copy every media file into <project>_media/<panel>/<test or panel>/ and point the items there.
    Returns (files copied, names not found)."""
    md = media_dir(project_path)
    if md is None:
        raise ValueError("Save the project first: the media folder is created next to the project file.")
    n, missing = 0, []
    for pn, k, m in all_media(p):
        src = resolve_media(m, project_path)
        if src is None:
            missing.append(f"{pn['name']}: {m.get('name')}")
            continue
        dst_dir = md / _safe(pn["name"]) / (k or "panel")
        dst = dst_dir / m["name"]
        if Path(src).resolve() == dst.resolve():
            continue
        dst_dir.mkdir(parents=True, exist_ok=True)
        i = 1
        while dst.exists() and os.path.getsize(dst) != os.path.getsize(src):
            dst = dst_dir / f"{Path(m['name']).stem}_{i}{Path(m['name']).suffix}"
            i += 1
        if not dst.exists():
            shutil.copy2(src, dst)
            n += 1
        m["path"] = str(dst)
        m["name"] = dst.name
        _set_rel(m, project_path)
    return n, missing


def media_counts(pn: dict, test=None) -> dict:
    items = pn.get("media", []) if test is None else pn["tests"][test].get("media", [])
    out = {k: 0 for k in KIND_LABEL}
    for m in items:
        out[m.get("kind", "file")] = out.get(m.get("kind", "file"), 0) + 1
    return out


def copy_panel(p: dict, pn: dict) -> dict:
    q = copy.deepcopy(pn)
    q["id"] = M.uid("panel")
    q["name"] = unique_name(p, pn["name"] + " (copy)")
    for _pn, _k, m in all_media({"panels": [q]}):
        m["id"] = M.uid("media")
    return q


# ---------------------------------------------------------------- correlation set-up and results per panel test
CORR_SETUP = {
    "3pb": dict(params=dict(b=275, L=400, pad=25), kMethod="gradient", nPoints=300, minDx=1.0, gradR2=0.995, window=[0.1, 0.4], drop=0.15),
    "ps": dict(params=dict(dPunch=25, dSupport=32), kMethod="fit", nPoints=300, minDx=1.0, gradR2=0.995, window=[0.1, 0.4], drop=0.15),
}
SETUP_KEYS = ("kMethod", "nPoints", "minDx", "gradR2", "window", "drop")


def corr_settings(p: dict) -> dict:
    """project["corr"], created on first use. The set-up and exclusions of the first old correlation series of each test
    type (project["tests"]) are taken over once."""
    c = p.get("corr")
    if not isinstance(c, dict):
        c = p["corr"] = {}
    if "setup" not in c:
        setup, exclude = copy.deepcopy(CORR_SETUP), {t: [] for t in PANEL_TESTS}
        for typ in PANEL_TESTS:
            s = next((s for s in p.get("tests", []) if s.get("type") == typ and s.get("panels")), None)
            if s is None:
                continue
            pr = s.get("params", {})
            setup[typ]["params"] = {k: pr.get(k, v) for k, v in setup[typ]["params"].items()}
            for k in SETUP_KEYS:
                if k in s:
                    setup[typ][k] = s[k]
            setup[typ]["kMethod"] = s.get("kMethod") or ("gradient" if typ == "3pb" else "fit")
            exclude[typ] = list(dict.fromkeys(x for t in p.get("tests", []) if t.get("type") == typ for x in t.get("exclude", [])))
        c["setup"], c["exclude"] = setup, exclude
    for typ in PANEL_TESTS:
        c["setup"].setdefault(typ, copy.deepcopy(CORR_SETUP[typ]))
        c.setdefault("exclude", {}).setdefault(typ, [])
    c.setdefault("fit", "linear")
    return c


def panel_fixture_overrides(pn: dict, typ: str) -> dict:
    """The panel's own fixture sizes for a test type (e.g. its support span), overriding the project's set-up."""
    t = (pn.get("tests") or {}).get(typ) or {}
    fx = t.get("fixture")
    return {k: float(v) for k, v in fx.items() if isinstance(v, (int, float))} if isinstance(fx, dict) else {}


def panel_fixture(p: dict, pn: dict, typ: str) -> dict:
    """Effective fixture sizes of a panel's test: the project's set-up with the panel's own overrides."""
    return {**corr_settings(p)["setup"][typ]["params"], **panel_fixture_overrides(pn, typ)}


def set_panel_fixture(p: dict, pn: dict, typ: str, key: str, value):
    """Set one fixture size of a panel's test; a value equal to the project's set-up (or None) removes the override."""
    t = pn["tests"][typ]
    fx = dict(panel_fixture_overrides(pn, typ))
    default = corr_settings(p)["setup"][typ]["params"].get(key)
    if value is None or (default is not None and abs(float(value) - float(default)) < 1e-9):
        fx.pop(key, None)
    else:
        if float(value) <= 0:
            raise ValueError("Fixture dimensions must be > 0 mm")
        fx[key] = float(value)
    if fx:
        t["fixture"] = fx
    else:
        t.pop("fixture", None)


def setup_for(p: dict, pn: dict, typ: str) -> dict:
    """Test set-up of a panel's test: the project's set-up for that test type with the panel's own layup and its own
    fixture sizes where it has them (e.g. a different support span)."""
    s = copy.deepcopy(corr_settings(p)["setup"][typ])
    s["params"] = panel_fixture(p, pn, typ)
    return dict(s, type=typ, name=f"{PANEL_TESTS[typ]} set-up", sandwich=pn.get("sandwich"))


def is_excluded(p: dict, pn: dict, typ: str) -> bool:
    return pn["id"] in corr_settings(p)["exclude"].get(typ, [])


def set_excluded(p: dict, pid: str, typ: str, on: bool):
    ex = corr_settings(p)["exclude"]
    lst = [x for x in ex.get(typ, []) if x != pid]
    ex[typ] = lst + [pid] if on else lst


def panel_test_result(p: dict, pn: dict, typ: str, get_sandwich) -> dict:
    """Measured vs theoretical stiffness, failure load and energy of one panel test, with the panel's skin thicknesses
    (t_out = top / outer skin, t_in = bottom / inner skin, t_skin = both)."""
    from .core import testdata as td
    s = setup_for(p, pn, typ)
    c = pn["tests"][typ]["curve"]
    th = td.series_theory(s, get_sandwich)
    _s, sp = get_sandwich(pn.get("sandwich"))
    pk = marked_peaks(pn, typ)
    r = td.evaluate_test(s, c["d"], c["P"], th, pk[0], pk[1])
    return dict(r, th=th, series=s["name"], t_out=sp.t1, t_in=sp.t2, t_skin=sp.t1 + sp.t2)


def panel_results(p: dict, pn: dict, get_sandwich) -> dict:
    """{test: result of panel_test_result | dict(error)} for the tests of a panel that have a curve."""
    out = {}
    for typ in PANEL_TESTS:
        if not has_curve(pn, typ):
            continue
        try:
            out[typ] = panel_test_result(p, pn, typ, get_sandwich)
        except Exception as e:
            out[typ] = dict(error=str(e), series=f"{PANEL_TESTS[typ]} set-up")
    return out


def correlation_rows(p: dict, get_sandwich) -> list[dict]:
    """One row per panel test with a curve (all panels, both tests): panel, test, excluded, results or error."""
    rows = []
    for typ in PANEL_TESTS:
        for pn in p.get("panels", []):
            if not has_curve(pn, typ):
                continue
            row = dict(panel=pn["id"], name=pn["name"], layup=pn.get("sandwich"), test=typ, excluded=is_excluded(p, pn, typ),
                       synthetic=bool(pn["tests"][typ]["curve"].get("synthetic")))
            try:
                row.update(panel_test_result(p, pn, typ, get_sandwich))
            except Exception as e:
                row["error"] = str(e)
            rows.append(row)
    return rows


# quantity → (test, ratio key, SES knock-down it sets or None)
CORR_QUANTITIES = [("3pb", "ratio_k", "stiffness"), ("3pb", "ratio_P", "strength"), ("3pb", "ratio_E", None),
                   ("ps", "ratio_k", None), ("ps", "ratio_P", "perimeter"), ("ps", "ratio_E", None)]
QTY_LABEL = {"ratio_k": "Stiffness", "ratio_P": "Failure load", "ratio_E": "Energy absorption"}


def thickness_fits(rows: list[dict], kind: str) -> dict:
    """{(test, ratio key): fit or None} of the used (not excluded, evaluated) panel tests against total skin thickness."""
    from .core import testdata as td
    out = {}
    for typ, key, _kd in CORR_QUANTITIES:
        use = [r for r in rows if r["test"] == typ and not r["excluded"] and key in r]
        out[(typ, key)] = td.fit_thickness([r["t_skin"] for r in use], [r[key] for r in use], kind)
    return out


def layup_knockdowns(p: dict, fits: dict, get_sandwich) -> list[dict]:
    """Knock-downs for every sandwich layup (Sandwich panels page) from the thickness fits at the layup's total skin
    thickness: kd stiffness and kd strength from 3PB, kd perimeter from perimeter shear (clamped to the tested range).
    Only the layups and the test panels are used as input."""
    from .core import testdata as td
    tested = {}
    for pn in p.get("panels", []):
        n = sum(1 for t in PANEL_TESTS if has_curve(pn, t))
        if n:
            tested[pn.get("sandwich")] = tested.get(pn.get("sandwich"), 0) + n
    out = []
    for sw in p.get("sandwiches", []):
        try:
            _s, sp = get_sandwich(sw["id"])
        except Exception:
            continue
        t = sp.t1 + sp.t2
        kd, clamped = {}, []
        for typ, key, name in CORR_QUANTITIES:
            f = fits.get((typ, key))
            if name and f:
                v, cl = td.eval_fit(f, t)
                kd[name] = max(v, 0.0)
                if cl:
                    clamped.append(name)
        out.append(dict(sandwich=sw["id"], name=sw["name"], t_out=sp.t1, t_in=sp.t2, t_skin=t, kd=kd, clamped=clamped, tests=tested.get(sw["id"], 0)))
    return out


def apply_knockdowns(p: dict, rows: list[dict]) -> list[str]:
    """Write the knock-downs of layup_knockdowns rows into the SES zone layups that use those sandwich layups (the SES
    zones are only the target). Returns the names of the zones changed."""
    by = {r["sandwich"]: r["kd"] for r in rows if r["kd"]}
    hit = []
    for z in p["fs"]["zones"]:
        for lay in z.get("layups", []):
            kd = by.get(lay.get("sandwich"))
            if kd:
                lay["kd"] = {**dict(stiffness=1.0, strength=1.0, perimeter=1.0), **(lay.get("kd") or {}), **{k: round(v, 4) for k, v in kd.items()}}
                hit.append(z["name"])
    return list(dict.fromkeys(hit))


def panel_gradient(p: dict, pn: dict, typ: str, get_sandwich) -> dict:
    """The parsed-points / max-gradient processing of one panel test: always the max. two-point gradient method, with
    the point count, minimum spacing, R² limit and failure drop of the test set-up.
    Returns dict(setup, proc, th, method_of_series)."""
    from .core import testdata as td
    s = setup_for(p, pn, typ)
    c = pn["tests"][typ]["curve"]
    try:
        th = td.series_theory(s, get_sandwich)
    except Exception:
        th = None
    pk = marked_peaks(pn, typ)
    proc = td.analyse_curve(c["d"], c["P"], tuple(s.get("window", (0.1, 0.4))), s.get("drop", 0.15), "gradient", int(s.get("nPoints", 300)),
                            float(s.get("minDx", 1.0)), float(s.get("gradR2", 0.995)), pk[0], pk[1])
    return dict(setup=s, proc=proc, th=th, method_of_series=td.stiffness_method(s))


def series_theory_for(p: dict, pn: dict, typ: str, get_sandwich):
    from .core import testdata as td
    return td.series_theory(setup_for(p, pn, typ), get_sandwich)


def peak_info(p: dict, pn: dict, typ: str = "ps") -> dict:
    """Parsed points (peaks always included) and the 1st / 2nd peak (marked by hand, else automatic) of a panel test."""
    from .core import testdata as td
    s = setup_for(p, pn, typ)
    c = pn["tests"][typ]["curve"]
    d, P = np.asarray(c["d"], float), np.asarray(c["P"], float)
    pd_, pP, idx, peaks = td.pick_points_peaks(d, P, int(s.get("nPoints", 300)))
    a1, a2 = td.auto_peaks(P, float(s.get("drop", 0.15)))
    m1, m2 = marked_peaks(pn, typ)
    return dict(name=pn["name"], test=typ, d=d, P=P, pd=pd_, pP=pP, idx=idx, peaks=peaks, auto=(a1, a2), marked=(m1, m2),
                p1=m1 if m1 is not None else a1, p2=m2 if m2 is not None else a2, setup=s.get("name"), n=len(idx),
                source=c.get("source", ""), synthetic=c.get("synthetic", False))


# ---------------------------------------------------------------- video ↔ data synchronisation (set by hand)
# A video is linked to the curve of one test. Its sync settings are stored on the media item:
#   offset  video time (s) at which the data time is 0
#   rate    data seconds per video second (1 = real time; slow motion recorded at 240 fps and played at 30 fps: 0.125)
SYNC_DEFAULT = dict(offset=0.0, rate=1.0, test=None, show=True, corner="tr", size=0.36)


def export_d_zero(pn: dict, typ: str) -> bool:
    """Per test: shift the exported displacement so it starts at 0 (some data sets need it; off = toe-corrected / raw)."""
    return bool(pn["tests"][typ].get("exportD0", False))


def set_export_d_zero(pn: dict, typ: str, on: bool) -> None:
    pn["tests"][typ]["exportD0"] = bool(on)


def video_sync(m: dict, default_test=None) -> dict:
    sy = {**SYNC_DEFAULT, **(m.get("sync") or {})}
    if sy["test"] is None:
        sy["test"] = default_test
    return sy


def has_time(curve) -> bool:
    return bool(curve and curve.get("t") and len(curve["t"]) == len(curve.get("d", [])) and len(curve["t"]) >= 2)


def data_time(video_s: float, sync: dict) -> float:
    return (video_s - float(sync.get("offset", 0.0))) * float(sync.get("rate", 1.0) or 1.0)


def video_time(t_data: float, sync: dict) -> float:
    return t_data / float(sync.get("rate", 1.0) or 1.0) + float(sync.get("offset", 0.0))


def offset_for(video_s: float, t_data: float, rate: float = 1.0) -> float:
    """Offset that puts data time t_data at video time video_s (the current frame)."""
    return video_s - t_data / (rate or 1.0)


def rate_from_two(v1, t1, v2, t2) -> tuple[float, float]:
    """(rate, offset) from two hand-picked frame ↔ data-time pairs."""
    if abs(v2 - v1) < 1e-9:
        raise ValueError("Pick two different video frames.")
    rate = (t2 - t1) / (v2 - v1)
    if rate <= 0:
        raise ValueError("The second sync point must be later in both the video and the data.")
    return rate, offset_for(v1, t1, rate)


def curve_at(curve: dict, t_data: float) -> dict:
    """Point of a time-stamped curve at data time t (linear interpolation). state: before | during | after."""
    import numpy as np
    t = np.asarray(curve["t"], float)
    d = np.asarray(curve["d"], float)
    P = np.asarray(curve["P"], float)
    tm = np.maximum.accumulate(t)  # tolerate small time-stamp jitter
    if t_data < tm[0]:
        return dict(state="before", i=0, t=t_data, d=float(d[0]), P=float(P[0]))
    if t_data > tm[-1]:
        return dict(state="after", i=len(t) - 1, t=t_data, d=float(d[-1]), P=float(P[-1]))
    i = int(np.searchsorted(tm, t_data, side="right") - 1)
    i = min(max(i, 0), len(t) - 2)
    f = 0.0 if tm[i + 1] == tm[i] else (t_data - tm[i]) / (tm[i + 1] - tm[i])
    return dict(state="during", i=i, t=t_data, d=float(d[i] + f * (d[i + 1] - d[i])), P=float(P[i] + f * (P[i + 1] - P[i])))


def peak_time(curve: dict) -> float:
    import numpy as np
    return float(np.asarray(curve["t"], float)[int(np.argmax(curve["P"]))])


# ---------------------------------------------------------------- export
def curve_csv(curve: dict) -> str:
    from .core.testdata import curve_to_csv
    return curve_to_csv(curve["d"], curve["P"], curve.get("t") if has_time(curve) else None)


def export_panel(p: dict, pn: dict, folder, project_path=None, layup_name="", results=None, media=True, progress=None) -> tuple[int, list[str]]:
    """Write a panel to <folder>/<panel>/: info.txt, panel.json (everything, incl. curves and video sync), per test
    curve.csv, and copies of all linked media (raw files, pictures, videos) in panel/, 3pb/, ps/.
    Returns (files written, media not found). progress(name) is called before each media copy."""
    import json
    root = Path(folder) / _safe(pn["name"])
    root.mkdir(parents=True, exist_ok=True)
    n, missing = 0, []
    lines = [f"Panel: {pn['name']}", f"Layup: {layup_name or pn.get('sandwich', '')}", f"Test date: {pn.get('date', '')}", "", "Notes:", pn.get("notes", ""), ""]
    for k, lbl in PANEL_TESTS.items():
        t = pn["tests"][k]
        c = t.get("curve")
        lines.append(f"[{lbl}]")
        if c:
            lines.append(f"  curve: {len(c['d'])} points, max load {max(c['P']):.1f} N" + (", time-stamped" if has_time(c) else "")
                         + (", SYNTHETIC" if c.get("synthetic") else "") + (f", source {c.get('source')}" if c.get("source") else ""))
            (root / k).mkdir(exist_ok=True)
            (root / k / "curve.csv").write_text(curve_csv(c), encoding="utf-8")
            n += 1
        else:
            lines.append("  no curve")
        r = (results or {}).get(k) or {}
        if "k" in r:
            lines.append(f"  k = {r['k']:.1f} N/mm (test/theory {r['ratio_k']:.3f}), P = {r['P']:.1f} N (test/theory {r['ratio_P']:.3f}), set-up: {r['series']}")
        if t.get("notes"):
            lines.append(f"  notes: {t['notes']}")
        for m in t.get("media", []):
            lines.append(f"  {KIND_LABEL.get(m.get('kind'), 'file')}: {m.get('name')}" + (f" — {m['note']}" if m.get("note") else "")
                         + (f" (video sync: offset {m['sync'].get('offset', 0):.3f} s, rate {m['sync'].get('rate', 1):.4g})" if m.get("sync") else ""))
        lines.append("")
    if media:
        for _pn, k, m in all_media({"panels": [pn]}):
            src = resolve_media(m, project_path)
            if src is None:
                missing.append(f"{pn['name']}: {m.get('name')}")
                continue
            dst_dir = root / (k or "panel")
            dst_dir.mkdir(parents=True, exist_ok=True)
            if progress:
                progress(m.get("name"))
            shutil.copy2(src, dst_dir / m["name"])
            n += 1
    if missing:
        lines += ["Not found (not exported):"] + [f"  {x}" for x in missing]
    (root / "info.txt").write_text("\n".join(lines), encoding="utf-8")
    (root / "panel.json").write_text(json.dumps(dict(pn, layupName=layup_name), indent=1, default=float), encoding="utf-8")
    return n + 2, missing
