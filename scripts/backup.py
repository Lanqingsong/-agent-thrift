#!/usr/bin/env python3
"""Backup file(s) with timestamp suffix before destructive edits.

Usage:
  python scripts/backup.py path/to/file.cpp [path/to/file2.h ...]

Creates: path/to/file.cpp.bak-YYYYMMDD
"""

import shutil, sys, os
from datetime import datetime

def backup(path):
    if not os.path.isfile(path):
        print(f"SKIP (not a file): {path}")
        return False
    stamp = datetime.now().strftime("%Y%m%d")
    dest = f"{path}.bak-{stamp}"
    if os.path.exists(dest):
        print(f"SKIP (exists): {dest}")
        return False
    shutil.copy2(path, dest)
    print(f"OK: {path} -> {dest}")
    return True

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python scripts/backup.py <file> [file2 ...]")
        sys.exit(1)
    for p in sys.argv[1:]:
        backup(p)
