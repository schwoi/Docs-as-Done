"""Shared helpers for the docs-as-done scripts: config, globs, git, Markdown anchors.

Python 3.11+ standard library only (tomllib). The config lives in docs/docs-map.toml by default; set DOCS_MAP to use
another path. Every script runs from anywhere inside the repository.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
import tomllib
from dataclasses import dataclass, field
from functools import lru_cache
from pathlib import Path

DEFAULT_MAP = "docs/docs-map.toml"

# A Windows console or a redirected stream may not be UTF-8: never crash printing a path or a PR description.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(errors="backslashreplace")


# ------------------------------------------------------------------------------------------------------------------
# repository and config


@lru_cache(maxsize=1)
def repo_root() -> Path:
    res = subprocess.run(["git", "rev-parse", "--show-toplevel"], capture_output=True, text=True)
    if res.returncode != 0:
        sys.exit("docs tools: not inside a git repository")
    # resolve(): git prints C:/... on Windows and the real path behind symlinks (/private/tmp on macOS); every path
    # compared against the root must go through the same normalisation.
    return Path(res.stdout.strip()).resolve()


@dataclass
class Rule:
    name: str
    paths: list[str]
    except_: list[str] = field(default_factory=list)
    when: str | None = None
    status: list[str] = field(default_factory=list)
    user: list[str] = field(default_factory=list)
    dev: list[str] = field(default_factory=list)
    design: list[str] = field(default_factory=list)
    screenshots: list[str] = field(default_factory=list)
    note: str = ""

    def pages(self) -> list[str]:
        return [*self.user, *self.dev, *self.design]


@dataclass
class Config:
    path: Path
    base: str = "origin/main"
    code_paths: list[str] = field(default_factory=lambda: ["src/**"])
    docs_paths: list[str] = field(default_factory=lambda: ["docs/**"])
    waiver_min_reason: int = 10
    markdown: list[str] = field(default_factory=lambda: ["README.md", "CONTRIBUTING.md", "docs"])
    history: list[str] = field(default_factory=list)
    require_coverage: list[str] = field(default_factory=list)
    snippets_dir: str = "docs/dev/snippets"
    embed_in: list[str] = field(default_factory=lambda: ["docs", "README.md"])
    screenshots_dir: str = "docs/user/images"
    screenshot_command: str = ""
    rules: list[Rule] = field(default_factory=list)


def load_config(path: str | None = None) -> Config:
    p = repo_root() / (path or os.environ.get("DOCS_MAP") or DEFAULT_MAP)
    if not p.exists():
        sys.exit(f"docs tools: {p.relative_to(repo_root())} not found (set DOCS_MAP or create it)")
    with p.open("rb") as f:
        try:
            raw = tomllib.load(f)
        except tomllib.TOMLDecodeError as e:
            sys.exit(f"docs tools: {p.name}: {e}")
    s = raw.get("settings", {})
    cfg = Config(path=p)
    for key in ("base", "code_paths", "docs_paths", "waiver_min_reason", "markdown", "history", "require_coverage",
                "snippets_dir", "embed_in", "screenshots_dir", "screenshot_command"):
        if key in s:
            setattr(cfg, key, s[key])
    for i, r in enumerate(raw.get("rule", [])):
        if "name" not in r or "paths" not in r:
            sys.exit(f"docs tools: rule #{i + 1} in {p.name} needs `name` and `paths`")
        unknown = set(r) - {"name", "paths", "except", "when", "status", "user", "dev", "design", "screenshots", "note"}
        if unknown:
            sys.exit(f"docs tools: rule {r['name']!r} has unknown key(s): {', '.join(sorted(unknown))}")
        cfg.rules.append(Rule(name=r["name"], paths=r["paths"], except_=r.get("except", []), when=r.get("when"),
                              status=[x.upper() for x in r.get("status", [])], user=r.get("user", []),
                              dev=r.get("dev", []), design=r.get("design", []),
                              screenshots=r.get("screenshots", []), note=r.get("note", "")))
    return cfg


# ------------------------------------------------------------------------------------------------------------------
# globs: `**` crosses folders, `*` and `?` do not, a trailing `/` means everything below


@lru_cache(maxsize=None)
def _glob_re(pattern: str) -> re.Pattern[str]:
    if pattern.endswith("/"):
        pattern += "**"
    out, i = "", 0
    while i < len(pattern):
        c = pattern[i]
        if pattern.startswith("**/", i):
            out += "(?:.*/)?"
            i += 3
        elif pattern.startswith("**", i):
            out += ".*"
            i += 2
        elif c == "*":
            out += "[^/]*"
            i += 1
        elif c == "?":
            out += "[^/]"
            i += 1
        else:
            out += re.escape(c)
            i += 1
    return re.compile(out + r"\Z")


def matches(path: str, patterns: list[str]) -> bool:
    return any(_glob_re(p).match(path) for p in patterns)


# ------------------------------------------------------------------------------------------------------------------
# git


def git(*args: str, check: bool = True) -> str:
    res = subprocess.run(["git", *args], capture_output=True, cwd=repo_root())
    if check and res.returncode != 0:
        err = " ".join(res.stderr.decode("utf-8", "replace").split())
        sys.exit(f"docs tools: git {' '.join(args)} failed: {err}")
    return res.stdout.decode("utf-8", "surrogateescape")


def parse_name_status_z(out: str) -> list[tuple[str, str, str | None]]:
    """(status letter, path, old path for renames/copies) from `git diff --name-status -z`."""
    fields = out.split("\0")
    if fields and fields[-1] == "":
        fields.pop()
    result: list[tuple[str, str, str | None]] = []
    i = 0
    while i < len(fields):
        status = fields[i]
        if not status:
            i += 1
            continue
        if status[0] in "RC":
            result.append((status[0], fields[i + 2], fields[i + 1]))
            i += 3
        else:
            result.append((status[0], fields[i + 1], None))
            i += 2
    return result


# ------------------------------------------------------------------------------------------------------------------
# Markdown


FENCE_BLOCK = re.compile(r"^(```+|~~~+)[^\n]*\n.*?\n\1[^\n]*$", re.M | re.S)


def strip_fenced(text: str) -> str:
    return FENCE_BLOCK.sub("", text)


def slugify(heading: str) -> str:
    """GitHub's heading anchor."""
    s = re.sub(r"\[([^\]]*)\]\([^)]*\)", r"\1", heading)
    s = re.sub(r"<[^>]+>", "", s).lower()
    s = re.sub(r"[^\w\s-]", "", s, flags=re.UNICODE)
    return s.replace(" ", "-")


@lru_cache(maxsize=None)
def anchors(path: Path) -> frozenset[str]:
    text = strip_fenced(path.read_text(encoding="utf-8"))
    seen: dict[str, int] = {}
    out: set[str] = set()
    for m in re.finditer(r"^#{1,6}\s+(.+?)\s*#*\s*$", text, re.M):
        slug = slugify(m.group(1))
        n = seen.get(slug, 0)
        seen[slug] = n + 1
        out.add(f"{slug}-{n}" if n else slug)
    out.update(re.findall(r"<a\s+(?:name|id)=\"([^\"]+)\"", text))
    return frozenset(out)


def markdown_files(entries: list[str]) -> list[Path]:
    root = repo_root()
    files: list[Path] = []
    for e in entries:
        p = root / e
        if p.is_file() and p.suffix == ".md":
            files.append(p)
        elif p.is_dir():
            files.extend(sorted(x for x in p.rglob("*.md") if "node_modules" not in x.parts))
    return files


def rel(p: Path) -> str:
    return p.resolve().relative_to(repo_root()).as_posix()
