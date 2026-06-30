#!/usr/bin/env python3
"""Build project + parse errors + suggest fixes. Multi-language.

Build command resolution:
  1. env THRIFT_BUILD_CMD   (any language, e.g. "go build ./...", "tsc -p .")
  2. MSBuild on <root>/*.vcxproj  (default for the C++ project)

Usage:
  python scripts/diagnose.py              # build + parse errors
  python scripts/diagnose.py --log <file> # parse from saved build log (no build)

PROJECT_ROOT: set env THRIFT_PROJECT_ROOT to override (see _common.py).
"""

import sys, os, re, subprocess
from pathlib import Path
from _common import get_project_root, detect_encoding

PROJECT_ROOT = get_project_root()

# MSVC error code -> fix hint (from SKILL.md rules table)
FIXES = {
    "C2062": "unexpected type - non-ASCII chars in file; replace comments with ASCII",
    "C2059": "syntax error - likely UTF-8 BOM or non-ASCII in code; strip it",
    "C1004": "unexpected end of file - encoding broken; re-save as ANSI/ASCII",
    "C2065": "undeclared identifier - missing #include or a typo",
    "C2614": "not a base or member - header static/init order; use function-local statics",
    "C2447": "missing function header - braces mismatch from encoding; strip non-ASCII",
    "C2143": "missing ';' - encoding or stray character before brace",
}

# Multi-format error matchers -> (file, line, code, msg)
ERROR_PATTERNS = [
    # MSVC:  file.cpp(42): error C2062: msg   /  file.cpp(42,7): error C2062: msg
    re.compile(r'(?P<file>\S+\.\w+)\((?P<line>\d+)(?:,\d+)?\)\s*:\s*(?:fatal\s+)?error\s+(?P<code>\w+)\s*:\s*(?P<msg>.*)'),
    # gcc/clang:  file.cpp:42:7: error: msg
    re.compile(r'(?P<file>\S+\.\w+):(?P<line>\d+):(?:\d+:)?\s*(?:fatal\s+)?error:\s*(?P<msg>.*)'),
    # Go:  file.go:5:2: undefined: foo  (no 'error:' keyword)
    re.compile(r'(?P<file>\S+\.go):(?P<line>\d+):\d+:\s*(?P<msg>.*)'),
]
PY_FILE = re.compile(r'File "(?P<file>[^"]+)", line (?P<line>\d+)')
PY_ERR = re.compile(r'^(?P<code>\w*(?:Error|Exception)):\s*(?P<msg>.*)')


def resolve_build_cmd():
    env = os.environ.get('THRIFT_BUILD_CMD')
    if env:
        return env, None
    vcprojs = list(PROJECT_ROOT.glob("*.vcxproj"))
    if vcprojs:
        vp = vcprojs[0]
        return (f'msbuild "{vp}" /t:Build /p:Configuration=Debug '
                f'/p:Platform=Win32 /nologo /v:minimal'), vp
    return None, None


def run_build():
    """Return (raw_output, ran_ok). ran_ok=False means build could not start."""
    cmd, _ = resolve_build_cmd()
    if not cmd:
        print("ERROR: no build command. Set THRIFT_BUILD_CMD or add a *.vcxproj.")
        return "", False
    try:
        r = subprocess.run(cmd, shell=True, capture_output=True, text=True,
                           cwd=str(PROJECT_ROOT))
    except OSError as e:
        print(f"ERROR: build command failed to launch: {e}")
        return "", False
    return f"{r.stdout}\n{r.stderr}", True


def parse_errors(raw):
    """Extract + dedupe errors across MSVC / gcc / clang / Python formats."""
    errors = []
    seen = set()
    lines = raw.split('\n')

    for line in lines:
        for rx in ERROR_PATTERNS:
            m = rx.search(line)
            if m:
                d = m.groupdict()
                code = d.get('code', '') or ''
                key = f"{d['file']}:{d['line']}:{code}:{d['msg'][:40]}"
                if key not in seen:
                    seen.add(key)
                    errors.append({"file": d['file'], "line": d['line'],
                                   "code": code, "msg": d['msg'].strip(),
                                   "fix": FIXES.get(code, "")})
                break

    last_file = None
    for line in lines:
        fm = PY_FILE.search(line)
        if fm:
            last_file = (fm.group('file'), fm.group('line'))
        em = PY_ERR.match(line.strip())
        if em and last_file:
            key = f"{last_file[0]}:{last_file[1]}:{em.group('code')}"
            if key not in seen:
                seen.add(key)
                errors.append({"file": last_file[0], "line": last_file[1],
                               "code": em.group('code'),
                               "msg": em.group('msg').strip(), "fix": ""})
            last_file = None
    return errors


def summary(errors, ran_ok):
    if not ran_ok:
        print("BUILD DID NOT RUN - cannot determine errors")
        return
    if not errors:
        print("BUILD OK - 0 errors")
        return
    files = {}
    for e in errors:
        files.setdefault(e["file"], []).append(e)
    print(f"BUILD FAIL: {len(errors)} errors in {len(files)} files\n")
    for fname, errs in sorted(files.items()):
        print(f"## {fname}")
        for e in errs:
            code = f"{e['code']} " if e['code'] else ""
            print(f"  {e['line']}:{code}{e['msg']}")
            if e["fix"]:
                print(f"    -> FIX: {e['fix']}")
        print()


if __name__ == "__main__":
    if "--log" in sys.argv:
        idx = sys.argv.index("--log")
        logpath = sys.argv[idx + 1]
        enc = detect_encoding(logpath)   # PowerShell '>' often makes UTF-16 logs
        with open(logpath, 'r', encoding=enc, errors='replace') as fh:
            raw = fh.read()
        summary(parse_errors(raw), ran_ok=True)
    else:
        raw, ran_ok = run_build()
        summary(parse_errors(raw), ran_ok)
