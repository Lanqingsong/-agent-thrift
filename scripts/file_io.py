#!/usr/bin/env python3
"""Safe file I/O with encoding detection and merged multi-step operations.

Usage:
  python scripts/file_io.py enc <path>                    # detect encoding (+ BOM, reliability)
  python scripts/file_io.py read <path> [path2 ...]       # read 1+ files with encoding
  python scripts/file_io.py grep-read <pattern> [path...] # grep + auto-read matches
  python scripts/file_io.py batch-edit <path> <json>      # backup+N edits in one call
  python scripts/file_io.py write <path> <content>        # overwrite with backup

batch-edit JSON format: [[old1, new1], [old2, new2], ...]
Special old-string values:
  ">>APPEND"   - append new-string to end of file
  ">>PREPEND"  - prepend new-string to beginning

Encoding: detects UTF-8 / UTF-8-BOM / UTF-16 / GBK / GB2312 / Big5. If detection is
uncertain (latin-1 fallback or replacement chars) the tool prints a WARNING; if a
write cannot round-trip it falls back to UTF-8 and warns. On a hard failure it prints
a line starting with '# STOP' and exits non-zero -> the agent should ask the user.
"""

import sys, os, json, shutil, re
from datetime import datetime

try:
    from _common import detect_encoding, read_text_safe, safe_write, ENCODINGS
except ImportError:
    ENCODINGS = ['utf-8', 'gbk', 'gb2312', 'big5', 'latin-1']

    def detect_encoding(path):
        try:
            with open(path, 'rb') as fb:
                head = fb.read(4)
        except OSError:
            return 'utf-8'
        if head.startswith(b'\xef\xbb\xbf'):
            return 'utf-8-sig'
        if head.startswith(b'\xff\xfe') or head.startswith(b'\xfe\xff'):
            return 'utf-16'
        for enc in ENCODINGS:
            try:
                with open(path, 'r', encoding=enc) as fh:
                    fh.read()
                return enc
            except (UnicodeDecodeError, UnicodeError):
                continue
        return 'latin-1'

    def read_text_safe(path):
        enc = detect_encoding(path)
        with open(path, 'r', encoding=enc, errors='replace') as fh:
            text = fh.read()
        return text, enc, (enc == 'latin-1' or '�' in text)

    def safe_write(path, content, enc, newline=''):
        try:
            with open(path, 'w', encoding=enc, newline=newline) as fh:
                fh.write(content)
            return enc
        except (UnicodeEncodeError, LookupError):
            with open(path, 'w', encoding='utf-8', newline=newline) as fh:
                fh.write(content)
            print(f"# WARNING: content not representable in {enc}; wrote UTF-8 instead")
            return 'utf-8'


def stop(msg):
    """Print a STOP line and exit non-zero so the agent halts and asks the user."""
    print(f"# STOP: {msg}")
    sys.exit(2)


def backup(path):
    stamp = datetime.now().strftime("%Y%m%d")
    dest = f"{path}.bak-{stamp}"
    if not os.path.exists(dest):
        shutil.copy2(path, dest)
        print(f"# backup: {dest}")


def read_file(path, show_content=True):
    if not os.path.isfile(path):
        stop(f"not a file: {path} (check the path / ask the user)")
    text, enc, lossy = read_text_safe(path)
    print(f"# {path} -> {enc}, {len(text)} chars, {text.count(chr(10))} lines")
    if lossy:
        print(f"# WARNING: encoding UNCERTAIN for {path} ({enc}); content may be "
              f"garbled. Do not trust blindly - if it looks wrong, ask the user.")
    if show_content:
        print(text)
    return enc, text


def grep_read(pattern, paths, context=0):
    """Search pattern in files, print matching lines + context."""
    matched_files = set()
    compiled = re.compile(pattern)
    for path in paths:
        if not os.path.isfile(path):
            continue
        _, lines_text, _ = read_text_safe(path)
        lines = lines_text.splitlines(keepends=True)
        for i, line in enumerate(lines):
            if compiled.search(line):
                matched_files.add(path)
                start = max(0, i - context)
                end = min(len(lines), i + context + 1)
                for j in range(start, end):
                    marker = ">>>" if j == i else "   "
                    print(f"{path}:{j+1}:{marker} {lines[j].rstrip()}")
    print(f"\n# matched {len(matched_files)} files: {' '.join(sorted(matched_files))}")


def batch_edit(path, edits_json):
    """Apply N edits (backup once, write once). Returns unchanged count."""
    try:
        edits = json.loads(edits_json)
    except json.JSONDecodeError as e:
        print(f"# ERROR: invalid JSON for edits: {e}")
        print('#   expected: [["old1","new1"],["old2","new2"],...]')
        sys.exit(1)
    if not isinstance(edits, list) or any(
        not (isinstance(p, (list, tuple)) and len(p) == 2) for p in edits
    ):
        print('# ERROR: edits must be a list of [old,new] pairs')
        sys.exit(1)
    if not edits:
        print("# no edits to apply")
        return 0

    if not os.path.isfile(path):
        stop(f"not a file: {path} (check the path / ask the user)")
    content, enc, lossy = read_text_safe(path)
    print(f"# {path} -> {enc}, {len(content)} chars")
    if lossy:
        print(f"# WARNING: encoding UNCERTAIN for {path} ({enc}). Edits to ASCII "
              f"regions are byte-safe, but verify non-ASCII text or ask the user.")

    unchanged = 0
    for old, new in edits:
        if old == ">>APPEND":
            content = content.rstrip('\n') + '\n' + new + '\n'
            print(f"# APPEND to {path}")
        elif old == ">>PREPEND":
            content = new + '\n' + content
            print(f"# PREPEND to {path}")
        elif old in content:
            content = content.replace(old, new, 1)
            print(f"# replaced in {path}: {old[:60]}...")
        else:
            unchanged += 1
            print(f"# WARNING: not found in {path}: {old[:60]}...")

    backup(path)
    used = safe_write(path, content, enc)
    print(f"# written ({used}): {path}, {unchanged} unchanged")
    return unchanged


# ============================================================
if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)

    cmd = sys.argv[1]

    if cmd == "enc":
        p = sys.argv[2]
        enc = detect_encoding(p)
        bom = enc in ('utf-8-sig', 'utf-16')
        reliable = enc != 'latin-1'
        print(f"{enc}  (BOM={'yes' if bom else 'no'}, reliable={'yes' if reliable else 'NO - uncertain'})")

    elif cmd == "read":
        for p in sys.argv[2:]:
            read_file(p)

    elif cmd == "grep-read":
        if len(sys.argv) < 3:
            print("Usage: file_io.py grep-read <pattern> [paths...]")
            sys.exit(1)
        grep_read(sys.argv[2], sys.argv[3:], context=2)

    elif cmd == "batch-edit":
        if len(sys.argv) < 4:
            print("Usage: file_io.py batch-edit <path> '<json_array>'")
            print('  json: [["old1","new1"],["old2","new2"],...]')
            sys.exit(1)
        batch_edit(sys.argv[2], sys.argv[3])

    elif cmd == "write":
        if len(sys.argv) < 4:
            print("Usage: file_io.py write <path> <content>")
            sys.exit(1)
        p = sys.argv[2]
        enc = detect_encoding(p) if os.path.isfile(p) else 'utf-8'
        if os.path.isfile(p):
            backup(p)
        used = safe_write(p, sys.argv[3], enc)
        print(f"# written ({used}): {p}")

    else:
        print(f"Unknown: {cmd}")
        sys.exit(1)
