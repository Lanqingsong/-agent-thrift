#!/usr/bin/env python3
"""Diff current files vs latest .bak backup. Summarize, don't dump raw diff.

Multi-language: scans all supported source extensions.

Usage:
  python scripts/diff_bak.py                     # all backed-up source files
  python scripts/diff_bak.py path/to/file        # specific file (relative or absolute)

PROJECT_ROOT: set env THRIFT_PROJECT_ROOT to override (see _common.py).
"""

import sys, os, difflib
from pathlib import Path
from _common import get_project_root, SOURCE_EXT, detect_encoding

PROJECT_ROOT = get_project_root()


def find_bak(path):
    """Find latest .bak-* backup for a given file."""
    p = Path(path)
    if not p.is_absolute():
        p = PROJECT_ROOT / p
    candidates = sorted(
        p.parent.glob(f"{p.name}.bak-*"),
        key=lambda x: os.path.getmtime(x), reverse=True
    )
    return candidates[0] if candidates else None


def summarize(orig, bak):
    """Return '+N/-M' added/removed line counts, or 'unchanged'."""
    try:
        with open(bak, 'r', encoding=detect_encoding(bak), errors='replace') as fh:
            old_lines = fh.readlines()
        with open(orig, 'r', encoding=detect_encoding(orig), errors='replace') as fh:
            new_lines = fh.readlines()
    except OSError:
        return f"??? cannot read {Path(orig).name}"

    diff = list(difflib.unified_diff(old_lines, new_lines, lineterm=''))
    added = sum(1 for l in diff if l.startswith('+') and not l.startswith('+++'))
    removed = sum(1 for l in diff if l.startswith('-') and not l.startswith('---'))
    return f"+{added}/-{removed}" if (added + removed) else "unchanged"


def iter_source_files():
    """Top-level source files in PROJECT_ROOT matching supported exts."""
    for f in sorted(PROJECT_ROOT.glob("*")):
        if f.is_file() and f.suffix in SOURCE_EXT:
            yield f


if __name__ == "__main__":
    if len(sys.argv) > 1:
        target = sys.argv[1]
        bak = find_bak(target)
        if bak:
            print(f"{target}: {summarize(target, bak)} (vs {bak.name})")
        else:
            print(f"{target}: no backup found")
    else:
        total = 0
        for f in iter_source_files():
            bak = find_bak(f)
            if bak:
                s = summarize(f, bak)
                if s != "unchanged":
                    print(f"  {f.name}: {s}")
                    total += 1
        if total == 0:
            print("No changes vs backup")
