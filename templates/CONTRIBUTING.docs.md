## Docs are part of done

A change is not complete, and its issue is not closed, until the docs it affects are updated (pages, screenshots and
code samples), or the pull request says `No docs impact: <reason>` with a real reason. Design notes change with the
behaviour they describe; records under `docs/history/` are never rewritten.

1. Before opening a pull request, run `python3 tools/docs/docs_impact.py`. It lists the pages, screenshots and
   snippets the branch affects (from [docs/docs-map.toml](docs/docs-map.toml)), product code no rule covers, and docs
   that still mention names the change removed.
2. Update those pages. Runnable code goes in `docs/dev/snippets/` and is embedded with
   `python3 tools/docs/embed_snippets.py --write`. Regenerate affected screenshots with the screenshot script, against
   a throwaway environment, never a shared one.
3. Run the checks: `python3 tools/docs/check_links.py`, `python3 tools/docs/embed_snippets.py --check`,
   `python3 tools/docs/docs_impact.py --verify`.
4. Fill in the **Docs** section of the pull request (`python3 tools/docs/docs_impact.py --committed --pr-section`
   drafts it).

On Windows, use `py` in place of `python3`, and run `check.sh` with Git Bash or WSL.

CI enforces this: the docs check fails a pull request that changes product code with nothing under `docs/` and no
waiver line in its description, and checks every link, embedded snippet and the docs map.
