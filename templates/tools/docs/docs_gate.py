#!/usr/bin/env python3
"""Docs are part of done: the pull request gate.

A pull request that changes product code (settings.code_paths in docs/docs-map.toml) passes when it also changes docs
(settings.docs_paths), or when its description has a "No docs impact" line with a real reason. The line must *be* the
waiver: optional indentation, an optional list bullet, an optional ticked box, optional bold/italics around the label,
then `No docs impact`, a `:` or dash, and a reason of at least settings.waiver_min_reason characters. Both count:

    No docs impact: internal refactor of the planner, no change to output or configuration
    - [x] **No docs impact:** CI-only change to the build cache

These do not: an unticked box, a placeholder reason (`<reason>`, `TBD`), a short reason, the words mid-sentence, and
anything inside an HTML comment, a fenced or indented code block, or a blockquote.

    python3 tools/docs/docs_gate.py --base origin/main                  # local, or CI with a full clone
    python3 tools/docs/docs_gate.py --files-json files.json             # `gh api --paginate .../pulls/<n>/files`
    python3 tools/docs/docs_gate.py --files changed.txt                 # one path per line
    python3 tools/docs/docs_gate.py --self-test

The description is read from $PR_BODY (or --body-file), never the command line, so CI can pass it through an env var
instead of interpolating untrusted text into a script. Exit codes: 0 pass, 1 fail, 2 usage or git error.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import docslib  # noqa: E402

_EMPH = r"(?:\*\*|__|\*|_)?"
WAIVER = re.compile(
    r"^[ \t]*"
    r"(?:(?:[-*+]|\d{1,9}[.)])[ \t]+)?"  # a list bullet
    r"(?:\[[xX]\][ \t]+)?"  # a ticked box; [ ] never matches
    + _EMPH + r"[ \t]*no[ \t]+docs[ \t]+impact[ \t]*" + _EMPH + r"[ \t]*"
    r"(?:[:：]|[-–—]+)"
    r"[ \t]*" + _EMPH + r"[ \t]*"
    r"(?P<reason>.*?)[ \t]*$",
    re.IGNORECASE,
)
PLACEHOLDER = re.compile(r"<[^>]*>|\(?reason\)?|tbd|todo|n/?a|none|-+|\.+|\?+", re.IGNORECASE)
FENCE = re.compile(r"^[ \t]*(`{3,}|~{3,})")
BULLET = re.compile(r"^[ \t]*(?:[-*+]|\d{1,9}[.)])(?:[ \t]|$)")


def _indent(line: str) -> int:
    return len(line.expandtabs(4)) - len(line.expandtabs(4).lstrip(" "))


def prose_lines(body: str) -> list[str]:
    """The body's lines outside HTML comments, fenced and indented code blocks and blockquotes."""
    body = re.sub(r"<!--.*?(?:-->|\Z)", "", (body or "").replace("\r\n", "\n").replace("\r", "\n"), flags=re.S)
    out: list[str] = []
    fence: str | None = None
    in_quote = in_list = in_code = False
    prev_blank = True
    for line in body.split("\n"):
        stripped = line.strip()
        if fence is not None:
            m = FENCE.match(line)
            if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not stripped[len(m.group(1)):].strip():
                fence = None
            continue
        m = FENCE.match(line)
        if m:
            fence = m.group(1)
            in_quote = in_code = False
            continue
        if not stripped:
            in_quote = False
            prev_blank = True
            continue
        indented = _indent(line) >= 4
        if in_code and indented:
            continue
        in_code = False
        if stripped.startswith(">"):
            in_quote, prev_blank = True, False
            continue
        if in_quote:
            continue
        if indented and not in_list and prev_blank:
            in_code, prev_blank = True, False
            continue
        if BULLET.match(line):
            in_list = True
        elif not indented and prev_blank:
            in_list = False
        out.append(line)
        prev_blank = False
    return out


def waiver_reason(body: str, min_reason: int = 10) -> str | None:
    """The reason on a valid "No docs impact" line, or None."""
    for line in prose_lines(body):
        m = WAIVER.match(line)
        if not m:
            continue
        reason = m.group("reason").strip().strip("*_` \t").strip()
        if not reason or PLACEHOLDER.fullmatch(reason) or re.match(r"<\s*reason", reason, re.I):
            continue
        if len(reason) >= min_reason:
            return reason
    return None


# ------------------------------------------------------------------------------------------------------------------
# changed files


def read_json_records(path: str) -> list[dict]:
    """Records from `gh api --paginate` output: concatenated JSON arrays, or one array."""
    with open(path, encoding="utf-8") as f:
        text = f.read()
    dec = json.JSONDecoder()
    records: list[dict] = []
    i = 0
    while True:
        while i < len(text) and text[i].isspace():
            i += 1
        if i >= len(text):
            break
        value, i = dec.raw_decode(text, i)
        for v in value if isinstance(value, list) else [value]:
            if not isinstance(v, dict):
                raise ValueError(f"unexpected JSON value {v!r}")
            records.append(v)
    return records


def paths_from_records(records: list[dict]) -> list[str]:
    return [v for r in records for k in ("filename", "previous_filename") if isinstance(v := r.get(k), str) and v]


def changed_files(args: argparse.Namespace) -> list[str]:
    if args.files_json:
        try:
            return sorted(set(paths_from_records(read_json_records(args.files_json))))
        except (OSError, ValueError) as e:
            print(f"docs-gate: cannot read {args.files_json}: {e}", file=sys.stderr)
            sys.exit(2)
    if args.files:
        with open(args.files, encoding="utf-8") as f:
            return sorted({line.strip() for line in f if line.strip()})
    out = docslib.git("diff", "--name-status", "-z", "-M", f"{args.base}...{args.head}")
    paths: set[str] = set()
    for _, path, old in docslib.parse_name_status_z(out):
        paths.add(path)
        if old:
            paths.add(old)
    return sorted(paths)


# ------------------------------------------------------------------------------------------------------------------
# the gate


def summary(text: str) -> None:
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def gate(files: list[str], body: str, cfg: docslib.Config) -> int:
    code = [f for f in files if docslib.matches(f, cfg.code_paths)]
    docs = [f for f in files if docslib.matches(f, cfg.docs_paths)]
    print(f"{len(files)} changed path(s): {len(code)} product code, {len(docs)} docs.")
    if not code:
        print("pass: no product code changed.")
        return 0
    if docs:
        print("pass: the change updates docs:")
        for f in docs[:20]:
            print(f"  {f}")
        summary(f"Docs check passed: {len(docs)} docs file(s) changed.")
        return 0
    reason = waiver_reason(body, cfg.waiver_min_reason)
    if reason:
        print(f"pass: No docs impact: {reason}")
        summary(f"Docs check passed: No docs impact: {reason}")
        return 0
    message = ("This change touches product code but no docs, and its description has no 'No docs impact: <reason>' "
               "line. Docs are part of done: update the pages the change affects (`python3 tools/docs/docs_impact.py` "
               "lists them), or add a line of its own such as 'No docs impact: internal refactor, no behaviour change' "
               "to the description (not in a comment, code block or quote). Editing the description re-runs this check.")
    print(f"::error title=Docs are part of done::{message}")
    print("Product code changed without docs:")
    for f in code[:30]:
        print(f"  {f}")
    if len(code) > 30:
        print(f"  ... and {len(code) - 30} more")
    summary("## Docs check failed\n\n" + message)
    return 1


# ------------------------------------------------------------------------------------------------------------------
# --self-test

CASES: list[tuple[str, str, bool]] = [
    ("plain line", "No docs impact: internal refactor of the planner", True),
    ("ticked box", "- [x] No docs impact: CI-only change to the build cache", True),
    ("capital X", "* [X] No docs impact: CI-only change to the build cache", True),
    ("bold, colon inside", "- [x] **No docs impact:** test-only change, nothing visible", True),
    ("bold, colon outside", "**No docs impact**: test-only change, nothing visible", True),
    ("dash", "No docs impact - test-only change, nothing visible", True),
    ("em dash, lower case", "no docs impact — test-only change, nothing visible", True),
    ("nested list item", "- Docs:\n  - [x] No docs impact: test-only change, nothing visible", True),
    ("numbered item", "1. No docs impact: test-only change, nothing visible", True),
    ("CRLF", "Intro\r\n\r\nNo docs impact: test-only change, nothing visible\r\n", True),
    ("after a closed fence", "```\ncode\n```\nNo docs impact: test-only change, nothing visible", True),
    ("unticked box", "- [ ] No docs impact: internal refactor of the planner", False),
    ("placeholder", "- [x] No docs impact: <reason>", False),
    ("long placeholder", "- [x] No docs impact: <reason, e.g. internal refactor>", False),
    ("short reason", "No docs impact: tests", False),
    ("TBD", "No docs impact: TBD", False),
    ("no separator", "No docs impact because internal refactor only", False),
    ("HTML comment", "<!-- No docs impact: internal refactor only -->", False),
    ("multi-line comment", "<!--\nNo docs impact: internal refactor only\n-->", False),
    ("unclosed comment", "<!--\nNo docs impact: internal refactor only", False),
    ("``` fence", "```\nNo docs impact: internal refactor only\n```", False),
    ("~~~ fence", "~~~md\nNo docs impact: internal refactor only\n~~~", False),
    ("unclosed fence", "```\nNo docs impact: internal refactor only", False),
    ("indented code", "Example:\n\n    No docs impact: internal refactor only", False),
    ("blockquote", "> No docs impact: internal refactor only", False),
    ("quote continuation", "> quoted\nNo docs impact: internal refactor only", False),
    ("mid-sentence", "Do not use No docs impact: visible behaviour changed", False),
    ("inline code", "`No docs impact: internal refactor only`", False),
    ("heading", "## No docs impact: internal refactor only", False),
    ("empty", "", False),
]


def self_test() -> int:
    failures = 0
    for name, body, want in CASES:
        got = waiver_reason(body) is not None
        if got != want:
            failures += 1
            print(f"WRONG  {name}: expected {'pass' if want else 'fail'}")
    for label, ok in (
        ("glob ** crosses folders", docslib.matches("src/a/b/c.py", ["src/**"])),
        ("glob * stays in folder", not docslib.matches("src/a/b.py", ["src/*.py"])),
        ("glob **/ matches zero folders", docslib.matches("src/x.py", ["src/**/x.py"])),
        ("glob trailing slash", docslib.matches("web/src/a.ts", ["web/src/"])),
        ("rename keeps both paths", docslib.parse_name_status_z("R100\0src/a\0lib/a\0M\0x y\0")
         == [("R", "lib/a", "src/a"), ("M", "x y", None)]),
        ("JSON rename", paths_from_records([{"filename": "b", "previous_filename": "a"}]) == ["b", "a"]),
    ):
        if not ok:
            failures += 1
            print(f"WRONG  {label}")
    total = len(CASES) + 6
    print(f"{total - failures}/{total} self-test cases passed")
    return 1 if failures else 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Fail a change that touches code without docs or a 'No docs impact' reason.")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--base", help="git ref to diff against (base...head)")
    src.add_argument("--files-json", help="PR files API records (gh api --paginate output)")
    src.add_argument("--files", help="file with changed paths, one per line")
    src.add_argument("--self-test", action="store_true")
    ap.add_argument("--head", default="HEAD")
    ap.add_argument("--body-file", help="read the PR description from this file instead of $PR_BODY")
    args = ap.parse_args()
    if args.self_test:
        return self_test()
    cfg = docslib.load_config()
    if args.body_file:
        with open(args.body_file, encoding="utf-8") as f:
            body = f.read()
    else:
        body = os.environ.get("PR_BODY", "")
    return gate(changed_files(args), body, cfg)


if __name__ == "__main__":
    sys.exit(main())
