---
name: agent-thrift
description: |
  Thrifty workflow for AI coding agents on multi-language codebases (C/C++, Python,
  JS/TS, Java, Go). Cuts 50-90% of API calls by merging multi-step file ops into
  single Python script calls (batch-edit, diagnose, scan, diff_bak, grep-read) and
  enforcing zero-fluff output. Includes a small set of generic VS2010 / VC++ 2010
  compile gotchas. Trigger: any edit/compile/scan/refactor task in a connected codebase.
agent_created: true
---

# agent-thrift

A thrifty workflow + scripts that make an AI coding agent spend far fewer tool calls
and tokens. Language-agnostic; merges multi-step file ops into single script calls
and enforces compact output.

## MANDATORY Output Rules (all projects, all languages)

| # | Rule | Banned examples |
|---|------|-----------------|
| 0 | **Zero fluff**: no politeness, no transitions, no "let me", no "here is" | "Let me explain...", "Here's what I did:", "I'll help you with that" |
| - | **Data only**: tables over prose, commands over explanations | Output the result directly, never wrap in narrative |
| - | **Minimize tool calls**: use the merged scripts below | Never do Read->Edit->Read->Edit when 1 batch-edit works |
| - | **No verification reads**: trust the edit result, don't re-read unless build fails | After batch-edit, skip the verify Read |
| - | **Quantify, don't narrate**: numbers + facts, no story-telling | BAD "I checked and found..." -> GOOD "3 files changed: a.py(+45/-12)" |

## Generic Code Rules

| # | Rule | Why |
|---|------|-----|
| 1 | **Edit via scripts, not raw Bash** | Encoding safety; file_io.py batch-edit does N edits in 1 call |
| 2 | **Backup before destructive edits**: `python scripts/backup.py <files...>` | Creates .bak-YYYYMMDD (skips if exists); batch-edit/write auto-backup |
| 3 | **Prefer 1 merged call over N tool calls** | See Merge Patterns table |
| 4 | **Keep source ASCII unless the toolchain guarantees UTF-8** | Some legacy compilers (VC++ 2010) choke on non-ASCII; scan.py --nonascii flags it |
| 5 | **On encoding failure, STOP and ask** | Don't loop on garbled reads / PowerShell UTF-16 logs; see the Encoding section |

## Write Integrity (avoid truncated writes -> save tokens)

Large single-shot file writes can land truncated or zero-filled on disk while the
write tool reports success. Discovering this late (during tests) wastes tokens on
rework. After EVERY file create/edit, run ONE cheap on-disk verify before moving on:

```bash
# code: parse it; doc: check size/tail
python -c "import ast,sys; ast.parse(open(sys.argv[1],encoding='utf-8',errors='replace').read()); print('OK')" <file.py>
python -c "print(open('<file>','rb').read().count(bytes([0])))"   # expect 0 (null bytes)
wc -l <file>                                                       # expect full length
```

Rules:
- If verify fails (syntax error / null bytes / short line count): re-write the WHOLE
  file via a bash heredoc (`cat > file <<'EOF' ... EOF`), then re-verify. Heredoc
  writes are reliable; do not retry the same partial-write tool.
- For files > ~120 lines, write via heredoc from the start, or write incrementally
  and verify, rather than one large editor write.
- Never run a script you have not verified on disk this session.

## Encoding & PowerShell - fail loud, STOP early

**Priority order - solve it in software first, bother the user last:**

1. **Auto-resolve (default, silent).** The scripts auto-detect UTF-8 / UTF-8-BOM /
   UTF-16 / GBK / GB2312 / Big5 on read, and on write fall back to UTF-8 when the
   detected encoding can't represent the content. This already handles the large
   majority of Chinese-encoding and PowerShell cases with zero user involvement.
2. **Warn but proceed (when byte-safe).** If detection is only *uncertain* (latin-1
   fallback), edits to ASCII regions are still byte-exact, so keep going - just don't
   blindly trust any non-ASCII text you display.
3. **STOP and ask (rare last resort).** Only when proceeding would corrupt data or the
   result is genuinely ambiguous, AND you have already tried to resolve it yourself.

Do NOT loop or guess - but equally, do NOT escalate to the user for anything the
scripts (or a second attempt) can resolve. Asking should be rare.

Signals that something is wrong (treat as blockers):
- A script prints `# STOP: ...` (it already exited non-zero).
- A script prints `# WARNING: encoding UNCERTAIN ...` (latin-1 fallback / replacement
  chars) or `# WARNING: content not representable ...`.
- A read shows mojibake, or a log/file has NUL bytes between characters (= UTF-16 read
  as 8-bit).

PowerShell pitfalls (very common on Windows):
- Windows PowerShell 5.1 `>` and `Out-File` default to **UTF-16LE + BOM**. A build log
  captured with `build ... > build.log` will look garbled to a UTF-8 parser. Fixes:
  run the script directly; or `cmd /c "build ... > build.log"`; or
  `build ... | Out-File -Encoding utf8 build.log`. (`diagnose.py --log` now auto-detects
  UTF-16, but re-capture as UTF-8 if it still looks wrong.)
- The console code page may be 936 (GBK). If `python` output is garbled, set
  `chcp 65001` or `$env:PYTHONUTF8=1` before running.

STOP-and-ask (last resort, keep it RARE):
- First try to fix it yourself: re-detect, re-capture the log as UTF-8, correct the
  path. Only if that fails after **1-2 attempts** do you stop. Never ask for something
  the scripts already handle.
- Output at most 2 lines: (1) what failed, (2) the single thing you need from the user
  - e.g. "build.log is UTF-16; please re-run the build as UTF-8, or paste the errors",
  or "this .cpp seems GBK with invalid bytes; confirm the intended encoding."
- Prefer asking over guessing whenever a write would change a file's encoding or could
  corrupt non-ASCII text.

## Scripts Quick Reference

All scripts share `scripts/_common.py` (extensions, excluded dirs, project root).
`scan.py`/`diagnose.py`/`diff_bak.py` infer the project root; override with env
`THRIFT_PROJECT_ROOT`. `diagnose.py` build command overridable with `THRIFT_BUILD_CMD`.

```bash
# Backup (auto-skips existing)
python scripts/backup.py file1.py file2.cpp

# File I/O (encoding-safe, multi-language)
python scripts/file_io.py enc <path>                     # detect encoding
python scripts/file_io.py read f1 f2 f3                  # multi-read
python scripts/file_io.py grep-read "<regex>" a.py b.js  # search + auto-read w/ context
python scripts/file_io.py batch-edit f '[["old","new"]]' # N edits, 1 pass (auto-backup)
python scripts/file_io.py write f "<content>"            # overwrite (auto-backup)
#   batch-edit specials: [">>APPEND","txt"]  [">>PREPEND","txt"]

# Scan (C/C++, Python, JS/TS, Java, Go)
python scripts/scan.py                # spam + non-ascii
python scripts/scan.py --spam         # debug-print spam (print/console.log/cout/fmt.Print...)
python scripts/scan.py --nonascii     # non-ASCII chars (alias --chinese)

# Diff vs backup
python scripts/diff_bak.py                 # all changed source files vs .bak
python scripts/diff_bak.py path/to/file    # single file +added/-removed summary

# Build diagnose (configurable build command)
THRIFT_BUILD_CMD="go build ./..." python scripts/diagnose.py   # any language
python scripts/diagnose.py                 # default: MSBuild on *.vcxproj
python scripts/diagnose.py --log build.log # parse saved log (no build)
#   parses MSVC / tsc / gcc / clang / Go / Python error formats
```

## Merge Patterns (1 script call replaces N tools)

| N calls before | 1 call after |
|---|---|
| Grep -> Read A -> Read B | file_io.py grep-read "<patt>" A B |
| Read -> Edit x3 (same file) | file_io.py batch-edit f '[["o1","n1"],...]' |
| Backup -> Read -> Edit -> Verify | batch-edit (backup+read+edit+write in 1 pass) |
| Read X Y Z | file_io.py read X Y Z |
| Build -> Read log -> Diagnose | diagnose.py (build+parse+fix-suggest) |
| Grep x5 -> Read x3 (audit) | scan.py (non-ascii + spam) |
| Diff -> Count -> Summarize | diff_bak.py (+N/-M summary) |

## VS2010 / VC++ 2010 Common Gotchas (optional, legacy MSVC only)

Generic pitfalls of the VS2010 (v100, _MSC_VER=1600) toolchain. Ignore on other
compilers.

| Symptom / Rule | Detail |
|----------------|--------|
| **Non-ASCII in source -> C2062 / C2059 / C1004** | VC++ 2010 mishandles UTF-8; keep comments/strings/log formats ASCII, or save as ANSI. `scan.py --nonascii` flags offenders; `diagnose.py` maps these codes to fixes. |
| **No class-inline `static` with a body** | The VC++ 2010 parser chokes; declare in the header, define in the .cpp. |
| **Prefer function-local `static` over new members** | Avoids header recompiles and MSVC static init-order surprises. |
| **UTF-8 BOM can break parsing** | Re-save as ASCII/ANSI without BOM if you hit stray C2059/C2143 near the file start. |

`diagnose.py` ships a small MSVC error-code -> fix map (C2062/C2059/C1004/C2065/
C2614/C2447/C2143) covering these encoding/static issues.
