"""Convert older project files (*.csproj.json) to the .pfoerd format.

    python -m compstudio.convert [PATH ...] [--keep] [--force]

PATH may be files or folders (searched recursively, .venv / node_modules skipped). Without a PATH the autosave
folder (%APPDATA%\\CompositeStudio) is converted. For every old file:

1. the project is written unchanged (not migrated, so nothing is lost) to <name>.pfoerd next to it,
2. the new file is read back and compared with the original,
3. only then the old file is moved to an `_old_csproj_json` folder beside it (unless --keep).

An existing .pfoerd is never overwritten unless --force is given.
"""
from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

from . import project as prj

SKIP_DIRS = {".venv", "node_modules", ".git", "__pycache__", "_old_csproj_json"}
BACKUP_DIR = "_old_csproj_json"


def find_legacy(paths) -> list[Path]:
    out = []
    for p in map(Path, paths):
        if p.is_file():
            out.append(p)
        elif p.is_dir():
            for f in p.rglob("*" + prj.LEGACY_EXT):
                if not SKIP_DIRS & set(f.relative_to(p).parts[:-1]):
                    out.append(f)
    return sorted(set(out))


def convert_file(src: Path, keep=False, force=False) -> tuple[str, Path | None]:
    """Returns (status, new path). Status: converted | exists | not-legacy | failed: <reason>."""
    src = Path(src)
    if not prj.is_legacy(src):
        return "not-legacy", None
    dst = prj.with_ext(src)
    if dst.exists() and not force:
        return "exists", dst
    try:
        raw = json.loads(src.read_text(encoding="utf-8-sig"))
        prj.save(raw, dst)
        back = prj.load_raw(dst)
        if json.loads(json.dumps(back, sort_keys=True)) != json.loads(json.dumps(raw, sort_keys=True)):
            dst.unlink(missing_ok=True)
            return "failed: read-back differs from the original", None
        prj.load(dst)  # must also open in the app (migration runs)
    except Exception as e:  # leave the original untouched
        return f"failed: {e}", None
    if not keep:
        bdir = src.parent / BACKUP_DIR
        bdir.mkdir(exist_ok=True)
        target = bdir / src.name
        n = 1
        while target.exists():
            target = bdir / f"{src.name}.{n}"
            n += 1
        shutil.move(str(src), str(target))
    return "converted", dst


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    keep, force = "--keep" in argv, "--force" in argv
    paths = [a for a in argv if not a.startswith("--")] or [str(prj.autosave_dir())]
    files = find_legacy(paths)
    if not files:
        print("No *.csproj.json files found.")
        return 0
    bad = 0
    for f in files:
        status, dst = convert_file(f, keep, force)
        bad += status.startswith("failed")
        print(f"{status:12s} {f}" + (f"  ->  {dst}" if dst else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
