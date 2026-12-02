#!/usr/bin/env python3
"""Keep code blocks in the docs identical to runnable files in settings.snippets_dir (docs/docs-map.toml).

Tie a block to a file with a marker on the line before its opening fence:

    <!-- snippet: api/list-records.sh -->        relative to settings.snippets_dir
    <!-- snippet: /config/example.yaml -->       leading slash: relative to the repository root
    ```bash
    ...                                          replaced by the file's contents
    ```

    python3 tools/docs/embed_snippets.py --check   # exit 1 and list every block that differs from its file
    python3 tools/docs/embed_snippets.py --write   # rewrite the blocks from the files
Also reports snippet files that no page embeds. Exit codes: 0 ok, 1 differences or missing files, 2 usage.
"""
from __future__ import annotations

import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import docslib  # noqa: E402

# An empty block (fences back to back) is matched as empty, not as everything up to the next closing fence.
MARKER = re.compile(r"<!-- snippet: (\S+) -->\n(```+|~~~+)([^\n]*)\n(?:\2\n|(.*?)\n\2\n)", re.S)


def main() -> int:
    if len(sys.argv) != 2 or sys.argv[1] not in ("--check", "--write"):
        print("usage: embed_snippets.py --check | --write", file=sys.stderr)
        return 2
    write = sys.argv[1] == "--write"
    cfg = docslib.load_config()
    root = docslib.repo_root()
    snippets = root / cfg.snippets_dir
    problems = blocks = 0
    used: set[str] = set()

    for f in docslib.markdown_files(cfg.embed_in):
        if snippets in f.parents:
            continue
        raw = f.read_bytes().decode("utf-8")
        crlf = "\r\n" in raw  # a Windows checkout (core.autocrlf): match on LF, write back CRLF
        text = raw.replace("\r\n", "\n")

        def replace(m: re.Match[str]) -> str:
            nonlocal problems, blocks
            ref, fence, lang, body = m.group(1), m.group(2), m.group(3), m.group(4) or ""
            blocks += 1
            source = root / ref.lstrip("/") if ref.startswith("/") else snippets / ref
            if not source.is_file():
                print(f"{docslib.rel(f)}: snippet {ref} does not exist")
                problems += 1
                return m.group(0)
            used.add(docslib.rel(source))
            content = source.read_text(encoding="utf-8").replace("\r\n", "\n").rstrip("\n")
            if content == body:
                return m.group(0)
            if not write:
                print(f"{docslib.rel(f)}: block for {ref} differs from the file (run embed_snippets.py --write)")
                problems += 1
                return m.group(0)
            return f"<!-- snippet: {ref} -->\n{fence}{lang}\n{content}\n{fence}\n"

        updated = MARKER.sub(replace, text)
        if write and updated != text:
            f.write_bytes((updated.replace("\n", "\r\n") if crlf else updated).encode("utf-8"))
            print(f"updated {docslib.rel(f)}")

    if snippets.is_dir():
        for s in sorted(snippets.rglob("*")):
            r = docslib.rel(s)
            if s.is_file() and r not in used and s.name not in ("check.sh", "README.md") and not s.name.startswith("."):
                print(f"note: {r} is not embedded in any page")
    print(f"snippets: {blocks} block(s), {problems} problem(s)")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
