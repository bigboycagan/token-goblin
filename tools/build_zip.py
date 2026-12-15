#!/usr/bin/env python3
"""Build dist/token-goblin.zip for uploading the skill to Claude apps.

The archive contains a single top-level folder, token-goblin/, with SKILL.md
inside it, which is the layout Claude's skill upload expects. The build is
deterministic (fixed timestamps, sorted entries) so the committed zip only
changes when the skill changes.

Usage: python3 tools/build_zip.py
"""

import os
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "token-goblin")
OUT = os.path.join(ROOT, "dist", "token-goblin.zip")
FIXED_TIME = (2026, 1, 1, 0, 0, 0)


def main() -> None:
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    entries = []
    for dirpath, dirnames, files in os.walk(SKILL):
        dirnames[:] = sorted(d for d in dirnames if d != "__pycache__")
        for f in sorted(files):
            if f.endswith(".pyc"):
                continue
            full = os.path.join(dirpath, f)
            arc = "token-goblin/" + os.path.relpath(full, SKILL).replace(os.sep, "/")
            entries.append((arc, full))
    with zipfile.ZipFile(OUT, "w", zipfile.ZIP_DEFLATED) as zf:
        for arc, full in sorted(entries):
            info = zipfile.ZipInfo(arc, FIXED_TIME)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = (0o755 if arc.endswith(".py") else 0o644) << 16
            with open(full, "rb") as fh:
                zf.writestr(info, fh.read())
    print("Wrote {} ({} files)".format(os.path.relpath(OUT, ROOT), len(entries)))


if __name__ == "__main__":
    main()
