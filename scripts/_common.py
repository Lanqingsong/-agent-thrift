#!/usr/bin/env python3
"""Shared config for agent-thrift scripts (multi-language).

PROJECT_ROOT resolution order:
  1. env THRIFT_PROJECT_ROOT  (or PROJECT_ROOT)
  2. fallback: <root>/<dir>/agent-thrift/scripts/x.py -> parents[3]
"""

import os
from pathlib import Path

# Source extensions: C/C++, Python, JS/TS, Java, Go
SOURCE_EXT = (
    '.c', '.cc', '.cxx', '.cpp',
    '.h', '.hh', '.hpp', '.hxx',
    '.py', '.pyw',
    '.js', '.jsx', '.mjs', '.cjs',
    '.ts', '.tsx',
    '.java',
    '.go',
)

EXCLUDE_DIRS = {
    'Debug', 'Release', 'DebugLog', '_backup', 'msg',
    '.git', '.svn', '.hg', '.workbuddy', 'Config',
    'dll', 'lib', 'bin', 'obj', 'out',
    'node_modules', '__pycache__', '.venv', 'venv', 'env',
    'dist', 'build', '.idea', '.vs', 'vendor', 'target',
    '.mypy_cache', '.pytest_cache', 'coverage',
}

# Encodings tried in order (after BOM sniffing). latin-1 is the last-resort
# fallback: it never fails, so reaching it means detection was UNCERTAIN.
ENCODINGS = ['utf-8', 'gbk', 'gb2312', 'big5', 'latin-1']

# The skill's own folder (.../agent-thrift), excluded from scans
SKILL_DIR = Path(__file__).resolve().parents[1]


def get_project_root(default_levels=3):
    """Project root: env override, else relative-layer fallback."""
    env = os.environ.get('THRIFT_PROJECT_ROOT') or os.environ.get('PROJECT_ROOT')
    if env:
        return Path(env).resolve()
    return Path(__file__).resolve().parents[default_levels]


def find_source_files(root=None, exts=SOURCE_EXT):
    """Yield source files under root, skipping excluded dirs and the skill itself."""
    if root is None:
        root = get_project_root()
    skill = str(SKILL_DIR)
    for dirpath, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in EXCLUDE_DIRS]
        if dirpath == skill or dirpath.startswith(skill + os.sep):
            dirs[:] = []
            continue
        for name in files:
            if name.endswith(exts):
                yield Path(dirpath) / name


def detect_encoding(path):
    """Best-effort encoding, BOM-aware (UTF-8-SIG, UTF-16). latin-1 = last resort."""
    try:
        with open(path, 'rb') as fb:
            head = fb.read(4)
    except OSError:
        return 'utf-8'
    if head.startswith(b'\xef\xbb\xbf'):
        return 'utf-8-sig'
    if head.startswith(b'\xff\xfe') or head.startswith(b'\xfe\xff'):
        return 'utf-16'            # Python auto-handles LE/BE from the BOM
    for enc in ENCODINGS:
        try:
            with open(path, 'r', encoding=enc) as fh:
                fh.read()
            return enc
        except (UnicodeDecodeError, UnicodeError):
            continue
    return 'latin-1'


def read_text_safe(path):
    """Return (text, encoding, lossy). lossy=True => encoding was UNCERTAIN:
    either the latin-1 last-resort was used, or replacement chars appeared.
    Callers should NOT silently trust lossy reads."""
    enc = detect_encoding(path)
    with open(path, 'r', encoding=enc, errors='replace') as fh:
        text = fh.read()
    lossy = (enc == 'latin-1') or ('�' in text)
    return text, enc, lossy


def safe_write(path, content, enc, newline=''):
    """Write content in enc; if not representable, fall back to UTF-8 and warn.
    Returns the encoding actually used."""
    try:
        with open(path, 'w', encoding=enc, newline=newline) as fh:
            fh.write(content)
        return enc
    except (UnicodeEncodeError, LookupError):
        with open(path, 'w', encoding='utf-8', newline=newline) as fh:
            fh.write(content)
        print(f"# WARNING: content not representable in {enc}; wrote UTF-8 instead")
        return 'utf-8'
