#!/usr/bin/env python3
"""Scan source files for common issues. 1 call replaces N grep+read rounds.

Multi-language: C/C++, Python, JS/TS, Java, Go.

Usage:
  python scripts/scan.py                    # full scan (spam + nonascii)
  python scripts/scan.py --spam             # only debug-print spam
  python scripts/scan.py --nonascii         # only non-ASCII chars (alias: --chinese)

PROJECT_ROOT: set env THRIFT_PROJECT_ROOT to override (see _common.py).
"""

import sys, re
from _common import get_project_root, find_source_files, detect_encoding

PROJECT_ROOT = get_project_root()

# Debug-print spam patterns by language family. Line-based count.
SPAM_PATTERNS = [
    (r'std::cout\s*<<', 'std::cout'),
    (r'(?<!std::)\bcout\s*<<.*endl', 'cout'),
    (r'\bprintf\s*\(', 'printf'),
    (r'\bqDebug\s*\(', 'qDebug'),
    (r'\bconsole\.(log|debug|info)\s*\(', 'console.log'),
    (r'(?<![\w.])print\s*\(', 'print()'),
    (r'\bSystem\.(out|err)\.print', 'System.out'),
    (r'\b(fmt|log)\.Print', 'fmt.Print'),
]

SPAM_THRESHOLD = 5  # report only files with > THRESHOLD matching lines


def read_text(path):
    enc = detect_encoding(path)
    try:
        with open(path, 'r', encoding=enc, errors='replace') as fh:
            return fh.read()
    except OSError:
        return None


def scan_nonascii():
    """Find files containing non-ASCII chars (encoding risk for legacy MSVC)."""
    results = []
    for p in find_source_files(PROJECT_ROOT):
        content = read_text(p)
        if content is None:
            continue
        n = sum(1 for ch in content if ord(ch) > 127)
        if n:
            results.append((str(p.relative_to(PROJECT_ROOT)), n))
    return sorted(results, key=lambda x: -x[1])


def scan_spam():
    """Find debug-print spam across languages."""
    compiled = [(re.compile(pat), label) for pat, label in SPAM_PATTERNS]
    results = []
    for p in find_source_files(PROJECT_ROOT):
        content = read_text(p)
        if content is None:
            continue
        lines = content.splitlines()
        for rx, label in compiled:
            count = sum(1 for l in lines if rx.search(l))
            if count > SPAM_THRESHOLD:
                results.append((str(p.relative_to(PROJECT_ROOT)), label, count))
    return sorted(results, key=lambda x: -x[2])


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "all"

    if mode in ("--spam", "all"):
        r = scan_spam()
        if r:
            print(f"## Debug spam ({len(r)} entries):")
            for f, label, n in r[:15]:
                print(f"  {f}: {label} x{n}")
        else:
            print("## Debug spam: clean")

    if mode in ("--nonascii", "--chinese", "all"):
        r = scan_nonascii()
        if r:
            print(f"\n## Non-ASCII chars ({len(r)} files):")
            for f, n in r[:15]:
                print(f"  {f} ({n} chars)")
        else:
            print("\n## Non-ASCII chars: clean")
