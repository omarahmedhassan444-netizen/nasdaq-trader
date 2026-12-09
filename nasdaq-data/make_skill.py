#!/usr/bin/env python3
"""Pack the whole NASDAQ trader into one skill file for the Claude app.

    python3 nasdaq-data/make_skill.py                 # writes nasdaq-trader.skill here
    python3 nasdaq-data/make_skill.py --out DIR       # or into DIR

The Claude app takes one SKILL.md per skill, so the fourteen tools go in as one
skill named nasdaq-trader: nasdaq-data/app-skill.md becomes its SKILL.md, and
each tool's SKILL.md becomes that folder's GUIDE.md, with its commands written
relative to the nasdaq-trader folder. Upload the file in the Claude app under
Settings, Capabilities, Skills. Nothing but the pack's own files goes in: never
trader-us/, tests/ or .git/.
"""

import argparse
import os
import re
import sys
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))   # .../nasdaq-trader
NAME = "nasdaq-trader"
TOP = os.path.join("nasdaq-data", "app-skill.md")
TOP_FILES = ("README.md", "LICENSE")
SKIP_FILES = ("app-skill.md", ".DS_Store")
DIR_LINE = re.compile(r"`\$\{CLAUDE_SKILL_DIR\}` below is this skill's folder \(where this SKILL\.md lives\)\.")


def guide(text, folder):
    """A tool's SKILL.md as a GUIDE.md: its own folder written out, from the nasdaq-trader folder."""
    text = DIR_LINE.sub("Commands below run from ~/nasdaq-trader (see ../SKILL.md).", text)
    return text.replace("${CLAUDE_SKILL_DIR}", folder)


def entries():
    """(path in the skill, bytes) for every file that goes in, sorted."""
    with open(os.path.join(ROOT, TOP), "rb") as fh:
        out = [("SKILL.md", fh.read())]
    for f in TOP_FILES:
        with open(os.path.join(ROOT, f), "rb") as fh:
            out.append((f, fh.read()))
    for folder in sorted(os.listdir(ROOT)):
        base = os.path.join(ROOT, folder)
        if not (folder.startswith("nasdaq-") and os.path.isdir(base)):
            continue
        for d, dirs, files in os.walk(base):
            dirs[:] = sorted(x for x in dirs if x not in ("__pycache__", "trader-us"))
            for f in sorted(files):
                if f in SKIP_FILES or f.endswith(".pyc"):
                    continue
                rel = os.path.relpath(os.path.join(d, f), ROOT).replace(os.sep, "/")
                with open(os.path.join(d, f), "rb") as fh:
                    data = fh.read()
                if f == "SKILL.md":
                    rel = rel[:-len("SKILL.md")] + "GUIDE.md"
                    data = guide(data.decode("utf-8"), folder).encode("utf-8")
                out.append((rel, data))
    return sorted(out)


def build(out_dir):
    path = os.path.join(out_dir, NAME + ".skill")
    items = entries()
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as z:
        for rel, data in items:
            info = zipfile.ZipInfo(NAME + "/" + rel, date_time=(2026, 1, 1, 0, 0, 0))
            info.external_attr = (0o755 if rel.endswith(".py") else 0o644) << 16
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, data)
    return path, items


def main(argv=None):
    ap = argparse.ArgumentParser(description="Pack the NASDAQ trader into one skill file for the Claude app.")
    ap.add_argument("--out", default=".", help="folder for nasdaq-trader.skill (default: here)")
    a = ap.parse_args(argv)
    os.makedirs(a.out, exist_ok=True)
    path, items = build(a.out)
    guides = sum(1 for rel, _ in items if rel.endswith("/GUIDE.md"))
    print("Wrote %s: one skill, %d files, %d tool guides, %d KB." % (
        path, len(items), guides, os.path.getsize(path) // 1024))
    print("Add it in the Claude app: Settings, Capabilities, Skills, upload this file.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
