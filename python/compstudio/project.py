"""Project data model (plain JSON-able dicts) + helpers used by the UI pages.

Projects are saved as *.pfoerd files (see `save`). Older *.csproj.json files (including those of the earlier
Electron version) still open; they are converted when saved.
"""
from __future__ import annotations

import copy
import gzip
import json
import os
from datetime import datetime, timezone
from pathlib import Path

from .core import materials as mats
from .core.clt import build_laminate, parse_layup, resolve_layers
from .core.fs import DEFAULT_ZONES
from .core.sandwich import SandwichInput, sandwich_props
from . import testpanels

VERSION = 3


def default_project() -> dict:
    lam = lambda id_, name, layers: dict(id=id_, name=name, layers=layers)
    qi = lam("lam-qi", "QI UD [0/±45/90]s", [dict(mat="ply-t700-ud", angle=a) for a in parse_layup("[0/±45/90]s")])
    so = lam("lam-skin-o", "Monocoque skin — woven [0/45/0/45/0]", [dict(mat="ply-t300-twill", angle=a) for a in (0, 45, 0, 45, 0)])
    si = lam("lam-skin-i", "Monocoque inner skin — woven [0/45/0]", [dict(mat="ply-t300-twill", angle=a) for a in (0, 45, 0)])
    sud = lam("lam-skin-ud", "SIS skin — twill + UD [45w/0u/0w/0u/45w]", [
        dict(mat="ply-t300-twill", angle=45), dict(mat="ply-t700-ud", angle=0), dict(mat="ply-t300-twill", angle=0),
        dict(mat="ply-t700-ud", angle=0), dict(mat="ply-t300-twill", angle=45)])
    sw = [
        dict(id="sw-sis", name="SIS panel — UD skins / Al 50 / 25 mm", top="lam-skin-ud", bot="lam-skin-ud", core="core-al-3.1", c=25, ribbon="x", wrinkleQ=0.5, tag="L1"),
        dict(id="sw-fbh", name="FBH panel — woven / Al 98 / 20 mm", top="lam-skin-o", bot="lam-skin-o", core="core-al-6.1", c=20, ribbon="x", wrinkleQ=0.5, tag="L2"),
        dict(id="sw-gen", name="General panel — woven / Nomex 48 / 15 mm", top="lam-skin-o", bot="lam-skin-i", core="core-nomex-48", c=15, ribbon="x", wrinkleQ=0.5, tag="L3"),
    ]
    zsw = dict(fbh="sw-fbh", fbhs="sw-sis", sis="sw-sis", mhbs="sw-gen", floor="sw-gen")
    zones = []
    for z in DEFAULT_ZONES:
        z = copy.deepcopy(z)
        area, h = z.pop("areaM2"), z.pop("heightMm")
        z.update(enabled=True,
                 layups=[new_layup(zsw.get(z["id"], "sw-gen"), area, heights=[h])])
        zones.append(z)
    return dict(
        version=VERSION, name="Untitled project",
        plies=copy.deepcopy(mats.BUILTIN_PLIES), cores=copy.deepcopy(mats.BUILTIN_CORES) + copy.deepcopy(mats.SEED_CORES),
        seeds=[mats.SEED_TAG, mats.BETA_FIX_TAG],
        fibers=copy.deepcopy(mats.BUILTIN_FIBERS), matrices=copy.deepcopy(mats.BUILTIN_MATRICES),
        laminates=[qi, so, si, sud], sandwiches=sw,
        fs=dict(span=400, specimenWidth=275, punch=25, perimeterMode="minSkin", zones=zones,
                rulesNote="Defaults reflect commonly used FSAE/FS SES values. Verify every number against the current season rulebook and the official SES template."),
        tests=[],
        panels=[],
        activeLaminate="lam-qi",
    )


def new_layup(sandwich: str, area: float = 0.0, kd=None, source="manual", heights=None) -> dict:
    """One sandwich panel used in an SES zone.

    heights: panel heights [mm] that replace the baseline tubes (one result row per height).
    testPanels: None = every non-excluded tested panel of this sandwich, [] = theory only, else the ids of the chosen test panels.
    """
    return dict(id=mats.uid("lay"), sandwich=sandwich, heights=[float(h) for h in (heights or [320.0])], areaM2=float(area),
                kd=dict(kd or dict(stiffness=1.0, strength=1.0, perimeter=1.0)), enabled=True, source=source, testPanels=None)


def migrate_zone(z: dict) -> dict:
    if "tube" in z:
        t = z.pop("tube")
        z["od"], z["wall"] = t["od"], t["wall"]
    z.setdefault("enabled", True)
    z.setdefault("energyCheck", True)  # energy criterion: on, compared with the baseline tubes (energyReq 0) as before
    z.setdefault("energyReq", 0.0)
    z.pop("aliases", None)
    for k in ("baseI", "baseA", "minEnergy"):  # rule overrides, no longer used
        z.pop(k, None)
    if not z.get("layups"):
        z["layups"] = [new_layup(z.get("sandwich", "sw-gen"), z.get("areaM2", 0.0), z.get("kd"),
                                 heights=[z["heightMm"]] if z.get("heightMm") else None)]
    for k in ("sandwich", "kd", "areaM2"):
        z.pop(k, None)
    for l in z["layups"]:
        l.setdefault("id", mats.uid("lay"))
        l.setdefault("kd", dict(stiffness=1.0, strength=1.0))
        l.setdefault("enabled", True)
        l.setdefault("source", "manual")
        l.setdefault("areaM2", 0.0)
        if not l.get("heights"):
            l["heights"] = [float(z.get("heightMm", 320.0))]
        l.setdefault("testPanels", None)
    z.pop("heightMm", None)  # the panel height now belongs to each layup
    return z


def migrate(p: dict) -> dict:
    base = default_project()

    def merge(user, builtins):
        ids = {b["id"] for b in builtins}
        return copy.deepcopy(builtins) + [m for m in user if not m.get("builtIn") and m["id"] not in ids]

    out = {**base, **p}
    out["plies"] = merge(p.get("plies", []), mats.BUILTIN_PLIES)
    out["cores"] = merge(p.get("cores", []), mats.BUILTIN_CORES)
    # user-editable seed materials are added once; edits and deletions are kept afterwards
    seeds = list(p.get("seeds", []))
    if mats.SEED_TAG not in seeds:
        have = {c["id"] for c in out["cores"]}
        out["cores"] += [copy.deepcopy(c) for c in mats.SEED_CORES if c["id"] not in have]
        seeds.append(mats.SEED_TAG)
    out["seeds"] = seeds
    out["fibers"] = merge(p.get("fibers", []), mats.BUILTIN_FIBERS)
    out["matrices"] = merge(p.get("matrices", []), mats.BUILTIN_MATRICES)
    # once per project: user copies of plies/resins with the old per-fraction swelling coefficients
    if mats.BETA_FIX_TAG not in seeds:
        for m in out["plies"]:
            if not m.get("builtIn"):
                mats.fix_beta(m, ("b1", "b2"))
        for m in out["matrices"]:
            if not m.get("builtIn"):
                mats.fix_beta(m, ("b",))
        seeds.append(mats.BETA_FIX_TAG)
    fs = {**base["fs"], **p.get("fs", {})}
    for z in fs["zones"]:
        migrate_zone(z)
    out["fs"] = fs
    out.pop("geometry", None)  # CAD import was removed
    for s in out.get("sandwiches", []):
        s.setdefault("tag", "")
    out.pop("monocoque", None)  # the simplified monocoque was removed
    out.setdefault("tests", [])
    out.setdefault("panels", [])
    testpanels.migrate_tests(out)  # 3pb / ps specimens → test panels
    testpanels.corr_settings(out)  # correlation set-up per test type (from the old series once)
    out["version"] = VERSION
    return out


# ---------------- .pfoerd file format ----------------
# A .pfoerd file is
#   1. one ASCII header line:  b"PFOERD/<format version>\n"   (currently PFOERD/1)
#   2. a gzip stream (with its CRC-32 check) of UTF-8 JSON:
#      {"format": "pfoerd", "formatVersion": 1, "app": "Composite Studio", "projectVersion": <VERSION>,
#       "saved": "<UTC ISO 8601>", "project": {...the project dict...}}
EXT = ".pfoerd"
LEGACY_EXT = ".csproj.json"
MAGIC = b"PFOERD/"
FORMAT_VERSION = 1


def autosave_dir() -> Path:
    root = Path(os.environ.get("APPDATA", Path.home())) / "CompositeStudio"
    root.mkdir(parents=True, exist_ok=True)
    return root


def autosave_path() -> Path:
    return autosave_dir() / ("autosave" + EXT)


def legacy_autosave_path() -> Path:
    return autosave_dir() / ("autosave" + LEGACY_EXT)


def with_ext(path) -> Path:
    """The .pfoerd name for a path: x.csproj.json / x.json / x → x.pfoerd."""
    path = Path(path)
    name = path.name
    for old in (LEGACY_EXT, ".json", EXT):
        if name.lower().endswith(old):
            name = name[: -len(old)]
            break
    return path.with_name(name + EXT)


def encode(p: dict, session: dict | None = None) -> bytes:
    doc = dict(format="pfoerd", formatVersion=FORMAT_VERSION, app="Composite Studio", projectVersion=p.get("version", VERSION),
               saved=datetime.now(timezone.utc).isoformat(timespec="seconds"), project=p)
    if session:  # autosave only: the project file being edited and whether it has unsaved changes
        doc["session"] = session
    body = json.dumps(doc, separators=(",", ":"), ensure_ascii=False, default=_json_default).encode("utf-8")
    return MAGIC + str(FORMAT_VERSION).encode() + b"\n" + gzip.compress(body, compresslevel=6, mtime=0)


def decode(data: bytes) -> dict:
    """Raw project dict (not migrated) from .pfoerd bytes, or from an older plain-JSON project."""
    return decode_doc(data)["project"]


def decode_doc(data: bytes) -> dict:
    """The whole document: {"project": raw project, "session": {...} (autosave only), ...}."""
    if data.startswith(MAGIC):
        head, _, body = data.partition(b"\n")
        try:
            ver = int(head[len(MAGIC):])
        except ValueError:
            raise ValueError("Damaged .pfoerd header.") from None
        if ver > FORMAT_VERSION:
            raise ValueError(f"This .pfoerd file uses format version {ver}; this app reads up to version {FORMAT_VERSION}. Update the app.")
        try:
            doc = json.loads(gzip.decompress(body).decode("utf-8"))
        except (OSError, EOFError, ValueError) as e:
            raise ValueError(f"The .pfoerd file is damaged or incomplete ({e}).") from None
        if doc.get("format") != "pfoerd" or "project" not in doc:
            raise ValueError("Not a Composite Studio .pfoerd project.")
        return doc
    text = data.decode("utf-8-sig")
    if not text.lstrip().startswith("{"):
        raise ValueError("Not a Composite Studio project (.pfoerd or older .csproj.json).")
    return dict(project=json.loads(text))


def is_legacy(path) -> bool:
    with open(path, "rb") as fh:
        return not fh.read(len(MAGIC)).startswith(MAGIC)


def save(p: dict, path, session: dict | None = None) -> None:
    """Write a .pfoerd file atomically (a temporary file is renamed over the target)."""
    path = Path(path)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(encode(p, session))
    os.replace(tmp, path)


def load_raw(path) -> dict:
    return decode(Path(path).read_bytes())


def load(path) -> dict:
    return migrate(load_raw(path))


def file_sig(path) -> list | None:
    """Modification time and size of a project file, to notice when it changed outside this app."""
    try:
        st = Path(path).stat()
        return [st.st_mtime_ns, st.st_size]
    except OSError:
        return None


def load_autosave(path) -> dict:
    """The autosave and the session stored with it: dict(project, path (project file or None), unsaved, sig, changed).
    changed = the project file was modified since the autosave last saw it (e.g. replaced by a newer copy)."""
    doc = decode_doc(Path(path).read_bytes())
    s = doc.get("session") or {}
    src = s.get("path")
    if src and not Path(src).exists():
        src = None
    sig = s.get("sig")
    changed = bool(src and sig and file_sig(src) != list(sig))
    return dict(project=migrate(doc["project"]), path=src, unsaved=bool(s.get("unsaved", src is None)), sig=sig, changed=changed)


def _json_default(o):
    try:
        import numpy as np
        if isinstance(o, np.ndarray):
            return o.tolist()
        if isinstance(o, np.generic):
            return o.item()
    except Exception:
        pass
    raise TypeError(type(o))


# ---------------- lookups ----------------
def find(items, id_):
    return next((x for x in items if x["id"] == id_), None)


def laminate_layers(p: dict, lam_id: str):
    d = find(p["laminates"], lam_id)
    if d is None:
        raise ValueError(f"Unknown laminate {lam_id}")
    return resolve_layers(d, p["plies"], p["cores"])


def laminate(p: dict, lam_id: str):
    return build_laminate(laminate_layers(p, lam_id))


def sandwich_input(p: dict, sw_id: str) -> SandwichInput:
    sw = find(p["sandwiches"], sw_id)
    if sw is None:
        raise ValueError(f"Unknown sandwich {sw_id}")
    core = find(p["cores"], sw["core"])
    if core is None:
        raise ValueError("Sandwich references a missing core")
    # Face laminates are defined from the OUTER surface inward, so the bottom face is reversed in the stack.
    return SandwichInput(laminate_layers(p, sw["top"]), laminate_layers(p, sw["bot"])[::-1], core, float(sw["c"]),
                         sw.get("ribbon", "x"), float(sw.get("wrinkleQ", 0.5)))


def sandwich(p: dict, sw_id: str):
    s = sandwich_input(p, sw_id)
    return s, sandwich_props(s)


SECTION_KINDS = [("lam", "Solid laminate"), ("sw", "Sandwich panel — as is (with core)"),
                 ("skins", "Sandwich panel — skins only (core removed, skins bonded)")]


def joint_section(p: dict, kind: str, sec_id: str):
    """Laminate of a joint plate: a laminate; a sandwich panel as is (top face, core, bottom face); or its two skins
    bonded directly together without the core (e.g. where the core is cut out and the skins are laid onto each other)."""
    if kind == "lam":
        return laminate(p, sec_id)
    s = sandwich_input(p, sec_id)
    if kind == "skins":
        return build_laminate(list(s.top) + list(s.bot))
    return sandwich_props(s).full

