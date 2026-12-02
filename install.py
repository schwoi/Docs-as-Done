#!/usr/bin/env python3
"""Install the docs-as-done kit into a git repository. Works on Windows, macOS and Linux (Python 3.11+).

Never overwrites an existing file: it skips it and says so. Sections are appended to CONTRIBUTING.md, CLAUDE.md,
AGENTS.md and an existing PR template only when they are missing.

    python install.py <target-repo> [--ci github|gitlab|none] [--agent claude|agents|both|none]
                                    [--screenshots] [--no-snippets] [--dry-run]

On Windows: `py install.py ...` or `install.cmd ...`. Afterwards edit docs/docs-map.toml (code_paths, docs_paths,
base, rules) and run the checks this prints.
"""
from __future__ import annotations

import argparse
import os
import re
import shutil
import stat
import subprocess
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent
T = KIT / "templates"
WINDOWS = os.name == "nt"
PY = "py" if WINDOWS else "python3"

if sys.version_info < (3, 11):
    sys.exit(f"docs-as-done needs Python 3.11 or newer (this is {sys.version.split()[0]})")
for stream in (sys.stdout, sys.stderr):
    stream.reconfigure(errors="backslashreplace")


class Installer:
    def __init__(self, target: Path, dry: bool) -> None:
        self.target, self.dry = target, dry
        self.added: list[str] = []
        self.skipped: list[str] = []
        self.todo: list[str] = []

    def put(self, src: str, dst: str, executable: bool = False) -> None:
        d = self.target / dst
        if d.exists():
            self.skipped.append(dst)
            return
        self.added.append(dst)
        if self.dry:
            return
        d.parent.mkdir(parents=True, exist_ok=True)
        # Always write LF (a kit checked out with core.autocrlf may hold CRLF copies): git, Python and bash accept LF
        # on every platform, and bash scripts fail with CRLF. The target's .gitattributes keeps them LF from then on.
        d.write_bytes((T / src).read_bytes().replace(b"\r\n", b"\n"))
        if executable and not WINDOWS:
            d.chmod(d.stat().st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)

    def append(self, src: str, dst: str, marker: str) -> None:
        d = self.target / dst
        if d.is_file() and re.search(marker, d.read_text(encoding="utf-8", errors="replace"), re.I | re.M):
            self.skipped.append(f"{dst} (section already present)")
            return
        self.added.append(f"{dst} (section appended)")
        if self.dry:
            return
        d.parent.mkdir(parents=True, exist_ok=True)
        existing = d.read_bytes() if d.is_file() else b""
        eol = b"\r\n" if b"\r\n" in existing else b"\n"  # keep the file's own line endings
        section = (T / src).read_bytes().replace(b"\r\n", b"\n").replace(b"\n", eol)
        if existing and not existing.endswith(eol):
            existing += eol
        d.write_bytes(existing + (eol if existing else b"") + section)


def main() -> int:
    ap = argparse.ArgumentParser(description="Install the docs-as-done kit into a git repository.")
    ap.add_argument("target", help="the repository to install into")
    ap.add_argument("--ci", choices=["github", "gitlab", "none"], default="github")
    ap.add_argument("--agent", choices=["claude", "agents", "both", "none"], default="claude")
    ap.add_argument("--screenshots", action="store_true", help="add the Playwright screenshot script skeleton")
    ap.add_argument("--no-snippets", action="store_true", help="leave out the snippet runner and example")
    ap.add_argument("--dry-run", action="store_true", help="list what would be added; write nothing")
    args = ap.parse_args()

    target = Path(args.target).resolve()
    if not target.is_dir():
        print(f"{target} is not a folder", file=sys.stderr)
        return 2
    if shutil.which("git") is None:
        print("git is not on PATH", file=sys.stderr)
        return 2
    if subprocess.run(["git", "-C", str(target), "rev-parse", "--git-dir"], capture_output=True).returncode != 0:
        print(f"{target} is not a git repository", file=sys.stderr)
        return 2

    i = Installer(target, args.dry_run)
    marker = r"^#+ *docs are part of done"

    for f in ("docslib.py", "docs_gate.py", "docs_impact.py", "check_links.py", "embed_snippets.py"):
        i.put(f"tools/docs/{f}", f"tools/docs/{f}", executable=True)
    i.put("docs/docs-map.toml", "docs/docs-map.toml")
    i.put("docs/user/README.md", "docs/user/README.md")
    i.put("docs/user/01-getting-started.md", "docs/user/01-getting-started.md")
    i.put("docs/dev/README.md", "docs/dev/README.md")
    i.append("CONTRIBUTING.docs.md", "CONTRIBUTING.md", marker)
    i.append("gitattributes.docs", ".gitattributes", r"^# *docs are part of done")

    if not args.no_snippets:
        i.put("docs/dev/snippets/check.sh", "docs/dev/snippets/check.sh", executable=True)
        i.put("docs/dev/snippets/examples/hello.sh", "docs/dev/snippets/examples/hello.sh", executable=True)
        if WINDOWS:
            i.todo.append("the snippet runner is a bash script: run it with Git Bash or WSL (`bash docs/dev/snippets/check.sh <url>`)")
    if args.screenshots:
        i.put("docs-screenshots.template.mjs", "scripts/docs-screenshots.mjs")
        if not args.dry_run:
            (target / "docs/user/images").mkdir(parents=True, exist_ok=True)
        i.todo.append("add Playwright as a dev dependency and set screenshot_command in docs/docs-map.toml")

    if args.ci == "github":
        i.put(".github/workflows/docs-check.yml", ".github/workflows/docs-check.yml")
        if (target / ".github/pull_request_template.md").exists():
            i.append(".github/pull_request_template.md", ".github/pull_request_template.md", r"^## *docs")
        else:
            i.put(".github/pull_request_template.md", ".github/pull_request_template.md")
        i.todo.append("make the 'docs impact, links and snippets' job a required status check on the default branch")
    elif args.ci == "gitlab":
        i.put("ci/gitlab-ci.docs.yml", "ci/gitlab-ci.docs.yml")
        i.todo.append("include ci/gitlab-ci.docs.yml from .gitlab-ci.yml and add the Docs section to your MR template")
    else:
        i.put("ci/other-ci.md", "docs/dev/docs-ci.md")

    if args.agent != "none":
        i.put("agent/update-docs/SKILL.md", ".claude/skills/update-docs/SKILL.md")
    if args.agent in ("claude", "both"):
        i.append("agent/AGENTS.docs.md", "CLAUDE.md", marker)
    if args.agent in ("agents", "both"):
        i.append("agent/AGENTS.docs.md", "AGENTS.md", marker)

    if WINDOWS and not args.dry_run and any(a.endswith((".py", ".sh")) for a in i.added):
        i.todo.append("Windows doesn't keep the executable bit: before committing, run "
                      "`git add --chmod=+x tools/docs/*.py docs/dev/snippets/*.sh docs/dev/snippets/examples/*.sh` "
                      "(CI calls the scripts through python3/bash, so this only matters on macOS and Linux checkouts)")

    if args.dry_run:
        print("(dry run: nothing written)")
    print("Added:")
    for f in i.added:
        print(f"  {f}")
    if i.skipped:
        print("Skipped (already there; merge by hand if needed):")
        for f in i.skipped:
            print(f"  {f}")
    print("\nNext:")
    print("  1. edit docs/docs-map.toml: base, code_paths, docs_paths, then one rule per product area")
    for t in i.todo:
        print(f"  - {t}")
    print("  then run, from the repository root:")
    for c in ("tools/docs/docs_gate.py --self-test", "tools/docs/docs_impact.py --verify",
              "tools/docs/check_links.py", "tools/docs/embed_snippets.py --check"):
        print(f"    {PY} {c}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
