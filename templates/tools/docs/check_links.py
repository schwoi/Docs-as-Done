#!/usr/bin/env python3
"""Check every relative link and image in the Markdown files listed in settings.markdown (docs/docs-map.toml).

The target file must exist and, for a #fragment into a Markdown file, the heading must exist (GitHub's anchor rules).
External links (http, https, mailto, ...) are not fetched. Code blocks and inline code are ignored.

    python3 tools/docs/check_links.py
Exit codes: 0 ok, 1 broken links.
"""
from __future__ import annotations

import os
import re
import sys
from pathlib import Path
from urllib.parse import unquote

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import docslib  # noqa: E402

LINK = re.compile(r"!?\[(?:[^\]\[]|\[[^\]]*\])*\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)")
REF_DEF = re.compile(r"^\s{0,3}\[[^\]]+\]:\s*<?(\S+?)>?(?:\s+\"[^\"]*\")?\s*$", re.M)
HTML_SRC = re.compile(r"<(?:img|a)\s[^>]*?(?:src|href)=\"([^\"]+)\"", re.I)


def targets(text: str) -> list[str]:
    text = re.sub(r"`[^`\n]*`", "", docslib.strip_fenced(text))
    return [m.group(1) for rx in (LINK, REF_DEF, HTML_SRC) for m in rx.finditer(text)]


def main() -> int:
    cfg = docslib.load_config()
    root = docslib.repo_root()
    problems: list[str] = []
    checked = 0
    for f in docslib.markdown_files(cfg.markdown):
        for raw in targets(f.read_text(encoding="utf-8")):
            if re.match(r"^[a-z][a-z0-9+.-]*:", raw, re.I) or raw.startswith("//"):
                continue  # external
            checked += 1
            path_part, _, frag = unquote(raw).partition("#")
            if path_part.startswith("/"):
                target = root / path_part.lstrip("/")
            elif path_part:
                target = (f.parent / path_part)
            else:
                target = f
            target = Path(os.path.normpath(target))
            if not target.exists():
                problems.append(f"{docslib.rel(f)}: {raw} -> file not found")
                continue
            if frag and target.suffix == ".md" and frag not in docslib.anchors(target):
                problems.append(f"{docslib.rel(f)}: {raw} -> no heading #{frag} in {docslib.rel(target)}")
    for p in problems:
        print(f"::error title=Broken link::{p}")
    print(f"links: {checked} relative link(s) checked, {len(problems)} broken")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
