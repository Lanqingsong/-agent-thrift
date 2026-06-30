# agent-thrift

> Make your AI coding assistant *thrifty* — collapse multi-step file operations into
> single script calls and cut 50–90% of API calls and token usage, **without dumbing the AI down**.

English ｜ [中文](./README.md)

[![License: MIT](https://img.shields.io/badge/License-MIT-green.svg)](./LICENSE)
![Python](https://img.shields.io/badge/Python-3.x-blue.svg)
![Languages](https://img.shields.io/badge/langs-C%2FC%2B%2B%20｜Py%20｜JS%2FTS%20｜Java%20｜Go-orange.svg)

---

## What it is

`agent-thrift` is a Skill for **AI coding assistants**.

When an AI edits code it tends to loop: read file → change one thing → read again →
change again → re-verify. Every step is an API call — slow and token-hungry. This
skill **merges those steps into single Python script calls** and makes the AI answer
with zero fluff, cutting API calls by roughly **50–90%**.

Multi-language: **C / C++ / Python / JavaScript / TypeScript / Java / Go**, plus a
small set of legacy **VS2010 / VC++ 2010** compiler gotchas (encoding, statics, etc.).

## Which AI tools are supported

Any AI coding assistant that can **read local files and run command-line scripts**,
including but not limited to:

- **Claude** (Claude Cowork / Claude Code)
- **Codex** (OpenAI Codex / Codex CLI)
- **workbuddy**
- and any other agent with local file access and a shell

The skill is just "a SKILL.md rule set + a few Python scripts" — vendor-neutral.

## Install

**Easiest: give the repo URL to your AI and let it install itself.**

For Claude / Codex / workbuddy etc., just say:

> Install the skill from https://github.com/Lanqingsong/-agent-thrift

and it will clone it into your skills directory.

Or clone manually (pass a target dir to avoid the leading-dash repo name being
treated as a flag):

```bash
git clone https://github.com/Lanqingsong/-agent-thrift.git agent-thrift
```

Standard library only — **no third-party dependencies**.

## What it does

| Capability | One-liner |
|------------|-----------|
| Batch edit | Backup + N replacements + write-back in one call — no read/write ping-pong |
| Project scan | One pass finds debug-print spam (print/console.log/cout…) and non-ASCII chars |
| Build diagnose | Build, parse errors, suggest fixes — 6 compiler error formats |
| Diff vs backup | `+added/-removed` line summary per file against the latest snapshot |
| Safe I/O | Auto-detects encoding (UTF-8 / GBK / GB2312…) to avoid mojibake |
| Auto backup | Saves a `.bak-DATE` snapshot before any destructive edit |

## How it works: why it saves tokens without making the AI "dumber"

**Where the savings come from**

- The real cost of AI editing is the **tool-call round trip**: each change re-injects
  file contents and tool results into the context, then the model re-emits its
  reasoning. N small edits ≈ N full round trips, each re-ingesting the context.
- This skill merges multiple steps into a single script call (`batch-edit` does
  *backup + read + edit + write* in one pass), turning N round trips into 1.
- The **"no re-read after edit"** rule skips the verification reads (often hundreds of
  lines each) — the script already confirms the edit.
- `scan` / `diagnose` / `diff_bak` collapse "grep five times + read three files" into
  a single **structured digest**, so the model ingests a summary, not raw file dumps.
- **Zero-fluff output**: the model returns tables and numbers instead of narrative
  prose, lowering output tokens too.

**Why it does not reduce quality**

- It **never hides or truncates the code the AI actually needs** — when the AI needs a
  file, it still reads it in full. Only *redundant re-reads* and *narration* are cut,
  not real information.
- The merging is done by **deterministic scripts** (Python does the file shuffling), so
  the model still reasons over **complete, accurate** content — it just offloads the
  mechanical I/O. Judgment stays with the model.
- Terse output constrains *how it reports*, not *how it thinks*; the model reasons in
  full as usual.
- Encoding auto-detection prevents garbled text, so what the model sees is *more*
  accurate.
- A cleaner, lower-noise context even mitigates the "lost in the middle" effect of long
  contexts — so on quality it is **neutral-to-positive**.

**Techniques used**

- Call coalescing / batching (N tool calls → 1 script call)
- Deterministic scripting for mechanical I/O (pure Python stdlib)
- Structured digests instead of raw dumps (scan / diagnose / diff)
- Output-style constraints (zero-fluff, data-first, quantified)
- Encoding auto-detection (UTF-8 / GBK / GB2312 …) for safe I/O
- Snapshot backups + diff summarization (`.bak-DATE` + `difflib`)
- Safe by default: auto-backup before destructive edits

## Encoding & PowerShell robustness

Hardened for the "can't read / writes mojibake" problems common with Chinese text:

- **Auto-detects** UTF-8 / UTF-8-BOM / UTF-16 / GBK / GB2312 / Big5, so most non-ASCII
  files just work.
- **PowerShell pitfall**: Windows PowerShell 5.1's `>` / `Out-File` default to
  **UTF-16LE + BOM**, so a build log captured that way looks garbled to a UTF-8 parser.
  `diagnose.py --log` now auto-detects UTF-16; if it still looks wrong, use
  `cmd /c "build ... > build.log"` or `... | Out-File -Encoding utf8`.
- **Software first, user last** (no extra burden on you): the scripts auto-resolve the
  vast majority - detecting the encoding, and on write falling back to UTF-8 when needed.
  When detection is merely *uncertain* (latin-1), ASCII edits are still byte-exact, so it
  keeps going. **Only in the rare case where continuing would corrupt the file - and a
  retry or two still can't resolve it** - does the AI stop and ask you a one-line question
  (e.g. confirm the encoding, or re-save the log as UTF-8). Anything it can fix itself, it
  fixes without bothering you.

## Quick start

Connect a code folder to your AI and just ask it to edit code; it calls the scripts
in the background. You can also run them directly:

```bash
# Back up before editing
python scripts/backup.py file1.py file2.cpp

# Multiple replacements in one call (auto-backup)
python scripts/file_io.py batch-edit app.py '[["old","new"]]'

# Project health scan (multi-language)
python scripts/scan.py                 # spam + non-ASCII
python scripts/scan.py --spam          # debug-print spam only

# See how much changed vs backup
python scripts/diff_bak.py

# Build and diagnose errors (configurable build command)
THRIFT_BUILD_CMD="go build ./..." python scripts/diagnose.py
python scripts/diagnose.py --log build.log   # parse an existing build log
```

Optional environment variables:

| Variable | Purpose | Default |
|----------|---------|---------|
| `THRIFT_PROJECT_ROOT` | Set the project root explicitly | Inferred from script location |
| `THRIFT_BUILD_CMD` | Custom build command (any language) | MSBuild on `*.vcxproj` |

## Requirements

- **Python 3** (standard library only).
- Build diagnosis needs your project's own toolchain: MSBuild for C++, `go build`
  for Go, `tsc` for TypeScript, etc. (via `THRIFT_BUILD_CMD`). Everything else runs
  on plain Python.

## Layout

```
agent-thrift/
├── SKILL.md          # Skill definition (rules the AI reads)
├── README.md         # Chinese readme
├── README.en.md      # This file
├── LICENSE           # MIT
└── scripts/          # CLI scripts (pure Python stdlib)
    ├── _common.py    # Shared config: extensions / excluded dirs / encoding
    ├── backup.py     # Batch backup
    ├── file_io.py    # Read / search / batch-edit / write
    ├── scan.py       # Project scan
    ├── diff_bak.py   # Diff vs backup
    └── diagnose.py   # Build + error parsing
```

## Author & License

**lanQS** ｜ 874953727@qq.com

Released under the [MIT License](./LICENSE). Issues and suggestions welcome.
