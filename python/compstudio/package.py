"""Export a project together with its media as one .zip (File → Export project with media).

Zip layout (name = the project's file name without .pfoerd):
    <name>.pfoerd
    <name>_media/<panel>/<3pb | ps | panel>/<file>     every linked picture, video and raw file
    README.txt                                         what is inside, and any linked file that was not found

The project inside the zip is a copy whose media links point into <name>_media/ (relative to the .pfoerd), so unzipping
anywhere and opening the .pfoerd finds every file. The project that is open in the app is not changed.
"""
from __future__ import annotations

import copy
import os
import zipfile
from datetime import datetime
from pathlib import Path

from . import project as prj
from . import testpanels as tp

COMPRESSED_ALREADY = tp.IMAGE_EXT | tp.VIDEO_EXT | {".zip", ".7z", ".pdf"}


def project_name(project_path) -> str:
    if not project_path:
        return "project"
    n = Path(project_path).name
    return n[: -len(prj.EXT)] if n.lower().endswith(prj.EXT) else Path(n).stem


def plan(p: dict, project_path, name: str):
    """Copy of the project with links into <name>_media/, and the list of (source file, path in the zip)."""
    q = copy.deepcopy(p)
    files, missing, used = [], [], set()
    for pn, k, m in tp.all_media(q):
        src = tp.resolve_media(m, project_path)
        if src is None:
            missing.append(f"{pn['name']} / {k or 'panel'}: {m.get('name')} ({m.get('path')})")
            continue
        folder = f"{name}_media/{tp._safe(pn['name'])}/{k or 'panel'}"
        base, ext = os.path.splitext(m.get("name") or os.path.basename(src))
        arc, i = f"{folder}/{base}{ext}", 1
        while arc.lower() in used:  # same name twice in one folder
            arc, i = f"{folder}/{base}_{i}{ext}", i + 1
        used.add(arc.lower())
        files.append((src, arc))
        m["rel"] = arc  # relative to the .pfoerd at the zip root
        m["name"] = os.path.basename(arc)
    return q, files, missing


def export_zip(p: dict, project_path, zip_path, progress=None, should_cancel=None) -> dict:
    """Write the zip. progress(done_bytes, total_bytes, current_name) is called while copying; should_cancel() → True
    stops (the partial zip is removed). Returns dict(path, files, missing, bytes, name)."""
    zip_path = Path(zip_path)
    name = project_name(project_path)
    q, files, missing = plan(p, project_path, name)
    total = sum(os.path.getsize(s) for s, _a in files) or 1
    tmp = zip_path.with_name(zip_path.name + ".part")
    done = 0
    try:
        with zipfile.ZipFile(tmp, "w", compression=zipfile.ZIP_DEFLATED, allowZip64=True) as z:
            z.writestr(f"{name}{prj.EXT}", prj.encode(q), compress_type=zipfile.ZIP_STORED)  # .pfoerd is gzip already
            for src, arc in files:
                if should_cancel and should_cancel():
                    raise InterruptedError("Export cancelled.")
                if progress:
                    progress(done, total, arc)
                ct = zipfile.ZIP_STORED if Path(src).suffix.lower() in COMPRESSED_ALREADY else zipfile.ZIP_DEFLATED
                z.write(src, arc, compress_type=ct)
                done += os.path.getsize(src)
            lines = [f"Composite Studio project with media — exported {datetime.now():%Y-%m-%d %H:%M}", "",
                     f"Open {name}{prj.EXT} in Composite Studio after unzipping; the pictures, videos and raw files are in {name}_media/",
                     "and are found automatically (keep the folder next to the project file).", "",
                     f"{len(files)} media file(s), {done / 1e6:.1f} MB."]
            if missing:
                lines += ["", "Linked files that were NOT found and are not included:"] + [f"  {x}" for x in missing]
            z.writestr("README.txt", "\n".join(lines) + "\n")
        os.replace(tmp, zip_path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise
    if progress:
        progress(total, total, "")
    return dict(path=str(zip_path), files=len(files), missing=missing, bytes=done, name=name)
