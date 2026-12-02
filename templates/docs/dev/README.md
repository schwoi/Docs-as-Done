# Developer guide

For developers, integrators and operators. Task-based pages; runnable commands and code live in
[snippets/](snippets/) and are embedded in the pages, so the docs and the tested files never differ.

## Pages

| Page | What it covers |
| --- | --- |
| [Contributing and docs](../../CONTRIBUTING.md) | How changes and their docs are made |

## Where new features go

| A change to... | Goes in |
| --- | --- |
| (fill in: an area of the product) | (fill in: the page that describes it) |

## Screenshot to-do

Images in the developer guide that are taken by hand and still need updating:

- (none)

## Docs tooling

| Command | What it does |
| --- | --- |
| `python3 tools/docs/docs_impact.py` | Lists the pages, screenshots and snippets a branch affects and drafts the PR's Docs section |
| `python3 tools/docs/docs_impact.py --verify` | Checks the docs map against the pages, headings and screenshots |
| `python3 tools/docs/check_links.py` | Checks every relative link and image |
| `python3 tools/docs/embed_snippets.py --write` | Copies snippet files into the pages' marked code blocks (`--check` to verify) |
| `PR_BODY="$(cat body.md)" python3 tools/docs/docs_gate.py --base origin/main` | Runs the CI docs gate locally |

On Windows, use `py` in place of `python3` (PowerShell: `$env:PR_BODY = Get-Content body.md -Raw; py tools/docs/docs_gate.py --base origin/main`).
