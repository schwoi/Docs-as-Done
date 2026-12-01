#!/usr/bin/env python3
"""Which docs a change affects, from the rules in docs/docs-map.toml.

    python3 tools/docs/docs_impact.py                  # committed + uncommitted + untracked changes against settings.base
    python3 tools/docs/docs_impact.py --committed      # only what is committed on the branch
    python3 tools/docs/docs_impact.py --base <ref>     # a different base
    python3 tools/docs/docs_impact.py --pr-section     # only the draft "## Docs" section for the pull request
    python3 tools/docs/docs_impact.py --verify         # check the map itself (CI)

The report lists the pages and screenshots to check (marked [changed] when the branch already touched them), product
code no rule covers, doc lines that mention a name the diff removed, the rules' notes, and a draft PR "Docs" section.
Python 3.11+ standard library only. Exit codes: 0 ok, 1 --verify found problems, 2 usage or git error.
"""
from __future__ import annotations

import argparse
import os
import re
import subprocess
import sys
from collections import defaultdict
from dataclasses import dataclass, field

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import docslib  # noqa: E402

IMAGE_EXTS = (".png", ".jpg", ".jpeg", ".webp", ".gif", ".svg")


@dataclass
class FileChange:
    status: str  # A, M, D, R, C, ? (untracked)
    added: list[str] = field(default_factory=list)
    removed: list[str] = field(default_factory=list)


# ------------------------------------------------------------------------------------------------------------------
# collecting the change


def parse_unified(diff: str, changes: dict[str, FileChange]) -> None:
    current: str | None = None
    for line in diff.split("\n"):
        if line.startswith("+++ "):
            p = line[4:]
            current = None if p == "/dev/null" else p[2:] if p.startswith("b/") else p
        elif line.startswith("--- "):
            p = line[4:]
            if p != "/dev/null":
                current = p[2:] if p.startswith("a/") else p
        elif line.startswith("diff --git"):
            current = None
        elif current and line.startswith("+") and not line.startswith("+++"):
            changes.setdefault(current, FileChange("M")).added.append(line[1:])
        elif current and line.startswith("-") and not line.startswith("---"):
            changes.setdefault(current, FileChange("M")).removed.append(line[1:])


def collect(base: str, committed_only: bool) -> dict[str, FileChange]:
    changes: dict[str, FileChange] = {}
    ranges = [[f"{base}...HEAD"]] if committed_only else [[f"{base}...HEAD"], ["HEAD"]]
    for r in ranges:
        for status, path, old in docslib.parse_name_status_z(docslib.git("diff", "--name-status", "-z", "-M", *r)):
            changes[path] = FileChange(status)
            if old:
                changes[old] = FileChange("D")
        parse_unified(docslib.git("diff", "-U0", "-M", "--no-color", *r), changes)
    if not committed_only:
        for path in docslib.git("ls-files", "--others", "--exclude-standard", "-z").split("\0"):
            if path:
                fc = changes.setdefault(path, FileChange("A"))
                try:
                    fc.added = (docslib.repo_root() / path).read_text(encoding="utf-8").splitlines()
                except (UnicodeDecodeError, OSError):
                    pass
    return changes


# ------------------------------------------------------------------------------------------------------------------
# rules


def rule_fires(rule: docslib.Rule, path: str, fc: FileChange) -> bool:
    if not docslib.matches(path, rule.paths) or docslib.matches(path, rule.except_):
        return False
    if rule.status and fc.status[:1] not in rule.status:
        return False
    if rule.when:
        rx = re.compile(rule.when)
        return any(rx.search(line) for line in fc.added + fc.removed)
    return True


# ------------------------------------------------------------------------------------------------------------------
# names the diff removes


TOKEN = re.compile(r"""(?<![\w])(--[a-z][a-z0-9-]{2,})|"([^"\n]{3,60})"|'([^'\n]{3,60})'""")


def tokens(lines: list[str]) -> set[str]:
    out: set[str] = set()
    for line in lines:
        for m in TOKEN.finditer(line):
            t = next(g for g in m.groups() if g)
            if re.search(r"[A-Za-z]{3}", t) and not re.fullmatch(r"[\w./-]*\.(?:\w{1,4})", t) and "{" not in t:
                out.add(t)
    return out


def removed_names(changes: dict[str, FileChange], cfg: docslib.Config) -> dict[str, list[str]]:
    code = {p: fc for p, fc in changes.items() if docslib.matches(p, cfg.code_paths)}
    gone = tokens([l for fc in code.values() for l in fc.removed]) - tokens([l for fc in changes.values() for l in fc.added])
    if not gone:
        return {}
    specs = [f":(glob){p.rstrip('/') + '/**' if p.endswith('/') else p}" for p in cfg.code_paths]
    gone = {t for t in gone if not _grep_hit(t, specs)}
    hits: dict[str, list[str]] = defaultdict(list)
    for f in docslib.markdown_files(cfg.markdown):
        if docslib.matches(docslib.rel(f), cfg.history):
            continue
        for n, line in enumerate(f.read_text(encoding="utf-8").splitlines(), 1):
            for t in gone:
                if t in line:
                    hits[t].append(f"{docslib.rel(f)}:{n}")
    return dict(hits)


def _grep_hit(token: str, specs: list[str]) -> bool:
    """True when the token still appears in tracked product code."""
    return subprocess.run(["git", "grep", "-F", "-q", "-e", token, "--", *specs],
                          cwd=docslib.repo_root(), capture_output=True).returncode == 0


# ------------------------------------------------------------------------------------------------------------------
# report


def page_file(target: str) -> str:
    return target.split("#", 1)[0]


def report(cfg: docslib.Config, changes: dict[str, FileChange], pr_only: bool) -> None:
    pages: dict[str, dict[str, list[str]]] = {"user": defaultdict(list), "dev": defaultdict(list), "design": defaultdict(list)}
    shots: dict[str, list[str]] = defaultdict(list)
    notes: dict[str, str] = {}
    unmapped: list[str] = []
    for path, fc in sorted(changes.items()):
        if docslib.matches(path, cfg.docs_paths):
            continue
        covered = False
        for rule in cfg.rules:
            if docslib.matches(path, rule.paths) and not docslib.matches(path, rule.except_):
                covered = True
            if rule_fires(rule, path, fc):
                for kind in ("user", "dev", "design"):
                    for t in getattr(rule, kind):
                        if rule.name not in pages[kind][t]:
                            pages[kind][t].append(rule.name)
                for s in rule.screenshots:
                    if rule.name not in shots[s]:
                        shots[s].append(rule.name)
                if rule.note:
                    notes[rule.name] = rule.note
        if not covered and docslib.matches(path, cfg.code_paths):
            unmapped.append(path)

    changed = set(changes)
    stale = removed_names(changes, cfg)

    def mark(t: str) -> str:
        return "[changed]  " if page_file(t) in changed else "[to check] "

    if not pr_only:
        print(f"Docs impact: {len(changes)} changed file(s) against {cfg.base}\n")
        for kind, title in (("user", "User guide pages"), ("dev", "Developer guide pages"), ("design", "Design notes")):
            if pages[kind]:
                print(f"{title}:")
                for t, names in sorted(pages[kind].items()):
                    print(f"  {mark(t)}{t}   <- {', '.join(names)}")
                print()
        if shots:
            print("Screenshots to regenerate:")
            for s, names in sorted(shots.items()):
                print(f"  {s}   <- {', '.join(names)}")
            if cfg.screenshot_command:
                print(f"  run: {cfg.screenshot_command.replace('{names}', ','.join(sorted(shots)))}")
            print()
        if unmapped:
            print("Product code no rule covers (map by hand; add a rule to docs/docs-map.toml if the gap will recur):")
            for p in unmapped[:40]:
                print(f"  {p}")
            if len(unmapped) > 40:
                print(f"  ... and {len(unmapped) - 40} more")
            print()
        if stale:
            print("Docs that mention something this diff removes or renames:")
            for t, where in sorted(stale.items()):
                print(f"  {t!r}: {', '.join(where[:8])}{' ...' if len(where) > 8 else ''}")
            print()
        if notes:
            print("Notes:")
            for name, note in sorted(notes.items()):
                print(f"  {name}: {note}")
            print()
        if not any(pages.values()) and not shots and not unmapped and not stale:
            print("No rule fired and no unmapped product code changed: this is probably a 'No docs impact' change.\n")
        print("Draft PR section (paste under ## Docs and edit until it is true):\n")

    print("## Docs\n")
    all_pages = sorted({t for kind in pages.values() for t in kind})
    if all_pages:
        for t in all_pages:
            print(f"- [{'x' if page_file(t) in changed else ' '}] `{t}`")
    if shots:
        print(f"- [ ] Screenshots regenerated: {', '.join(sorted(shots))}")
    if any(p.startswith(cfg.snippets_dir) for p in changed):
        print("- [ ] Snippets verified with: <command>")
    if unmapped:
        print(f"- [ ] Checked {len(unmapped)} unmapped file(s) by hand")
    if not all_pages and not shots:
        print("- [ ] No docs impact: <reason>")


# ------------------------------------------------------------------------------------------------------------------
# --verify


def verify(cfg: docslib.Config) -> int:
    root = docslib.repo_root()
    problems: list[str] = []
    tracked = [p for p in docslib.git("ls-files", "-z").split("\0") if p]
    mapped_pages: set[str] = set()
    mapped_shots: set[str] = set()
    for rule in cfg.rules:
        if rule.when:
            try:
                re.compile(rule.when)
            except re.error as e:
                problems.append(f"rule {rule.name!r}: bad `when` regex: {e}")
        if not any(docslib.matches(p, rule.paths) for p in tracked):
            problems.append(f"rule {rule.name!r}: no tracked file matches {rule.paths}")
        for t in rule.pages():
            f = page_file(t)
            mapped_pages.add(f)
            if not (root / f).is_file():
                problems.append(f"rule {rule.name!r}: page {f} does not exist")
            elif "#" in t and t.split("#", 1)[1] not in docslib.anchors(root / f):
                problems.append(f"rule {rule.name!r}: heading #{t.split('#', 1)[1]} not found in {f}")
        for s in rule.screenshots:
            mapped_shots.add(s)
            if not any((root / cfg.screenshots_dir / (s + ext)).is_file() for ext in IMAGE_EXTS):
                problems.append(f"rule {rule.name!r}: screenshot {s} not found in {cfg.screenshots_dir}/")
    for d in cfg.require_coverage:
        for f in docslib.markdown_files([d]):
            r = docslib.rel(f)
            if f.name != "README.md" and r not in mapped_pages and not docslib.matches(r, cfg.history):
                problems.append(f"page {r} is not mapped by any rule")
    shots_dir = root / cfg.screenshots_dir
    if shots_dir.is_dir() and cfg.require_coverage:
        for img in sorted(shots_dir.iterdir()):
            if img.suffix.lower() in IMAGE_EXTS and img.stem not in mapped_shots:
                problems.append(f"screenshot {docslib.rel(img)} is not mapped by any rule")
    for p in problems:
        print(f"::error title=Docs map::{p}")
    print(f"docs map: {len(cfg.rules)} rule(s), {len(problems)} problem(s)")
    return 1 if problems else 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--base", help="git ref to compare against (default: settings.base)")
    ap.add_argument("--committed", action="store_true", help="ignore uncommitted and untracked files")
    ap.add_argument("--pr-section", action="store_true", help="print only the draft PR Docs section")
    ap.add_argument("--verify", action="store_true", help="check the map: pages, anchors, screenshots, coverage")
    args = ap.parse_args()
    cfg = docslib.load_config()
    if args.verify:
        return verify(cfg)
    if args.base:
        cfg.base = args.base
    report(cfg, collect(cfg.base, args.committed), args.pr_section)
    return 0


if __name__ == "__main__":
    sys.exit(main())
