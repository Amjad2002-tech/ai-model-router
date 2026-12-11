#!/usr/bin/env python3
"""Rebuild ai-model-router.zip from skills/ai-model-router/.

Run from anywhere:  python scripts/build_zip.py
The zip is what people upload in the Claude app, so rebuild it after
every change to the skill folder. File dates are fixed so the zip only
changes when the skill's content changes.
"""
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SKILL_DIR = ROOT / "skills" / "ai-model-router"
ZIP_PATH = ROOT / "ai-model-router.zip"
FIXED_DATE = (2026, 1, 1, 0, 0, 0)


def add(zf, arcname, data=None):
    info = zipfile.ZipInfo(arcname, date_time=FIXED_DATE)
    if data is None:  # folder entry
        info.external_attr = 0o40755 << 16
        zf.writestr(info, b"")
    else:
        info.external_attr = 0o100644 << 16
        info.compress_type = zipfile.ZIP_DEFLATED
        zf.writestr(info, data)


def main():
    paths = sorted(SKILL_DIR.rglob("*"))
    with zipfile.ZipFile(ZIP_PATH, "w") as zf:
        add(zf, "ai-model-router/")
        for path in paths:
            arc = "ai-model-router/" + path.relative_to(SKILL_DIR).as_posix()
            if path.is_dir():
                add(zf, arc + "/")
            else:
                add(zf, arc, path.read_bytes())
    print(f"Wrote {ZIP_PATH.relative_to(ROOT)} with {sum(p.is_file() for p in paths)} files.")


if __name__ == "__main__":
    main()
