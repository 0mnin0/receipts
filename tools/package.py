#!/usr/bin/env python3
"""Build dist/receipts.zip from skills/receipts for the upload in the Claude app.

The zip holds the skill folder as its only top-level entry, as the help page
"How to create custom skills" asks for: receipts/SKILL.md, receipts/scripts/...

  python3 tools/package.py          build the zip
  python3 tools/package.py --check  only compare: does the zip match the skill folder?

Standard library only, Python 3.9+, no network access.
Exit codes: 0 = built or up to date, 1 = zip is out of date, 2 = error.
"""

import argparse
import os
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SKILL = os.path.join(ROOT, "skills", "receipts")
TARGET = os.path.join(ROOT, "dist", "receipts.zip")
NAME = "receipts"
SUFFIXES = (".md", ".py")
FIXED_DATE = (2026, 1, 1, 0, 0, 0)  # same content, same zip


def skill_files():
    """Return {name in the zip: bytes}, sorted, without caches and stray files."""
    entries = {}
    for current, dirs, files in os.walk(SKILL):
        dirs[:] = sorted(d for d in dirs if not d.startswith((".", "__")))
        for name in sorted(files):
            if name.startswith(".") or not name.endswith(SUFFIXES):
                continue
            path = os.path.join(current, name)
            inside = "/".join([NAME] + os.path.relpath(path, SKILL).split(os.sep))
            with open(path, "rb") as handle:
                entries[inside] = handle.read().replace(b"\r\n", b"\n")
    return entries


def build(target=TARGET):
    entries = skill_files()
    if NAME + "/SKILL.md" not in entries:
        raise FileNotFoundError("skills/receipts/SKILL.md is missing")
    os.makedirs(os.path.dirname(target), exist_ok=True)
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in entries.items():
            info = zipfile.ZipInfo(name, FIXED_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            info.external_attr = 0o644 << 16
            archive.writestr(info, data)
    return sorted(entries)


def is_current(target=TARGET):
    try:
        with zipfile.ZipFile(target) as archive:
            packed = {name: archive.read(name) for name in archive.namelist()}
    except (OSError, zipfile.BadZipFile):
        return False
    return packed == skill_files()


def main(argv=None):
    parser = argparse.ArgumentParser(description="Build dist/receipts.zip from skills/receipts.")
    parser.add_argument("--check", action="store_true", help="only check that the zip matches the skill folder")
    parser.add_argument("--output", default=TARGET, help="where to write the zip (default: dist/receipts.zip)")
    args = parser.parse_args(argv)
    if args.check:
        if is_current(args.output):
            print("up to date: %s" % os.path.relpath(args.output))
            return 0
        print("out of date: run python3 tools/package.py", file=sys.stderr)
        return 1
    try:
        names = build(args.output)
    except OSError as error:
        print("error: %s" % error, file=sys.stderr)
        return 2
    print("%s: %d files" % (os.path.relpath(args.output), len(names)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
