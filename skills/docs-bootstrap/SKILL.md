---
name: docs-bootstrap
description: Set up a "docs are part of done" process in a project - a code-to-docs map and impact report, a CI gate that fails a change with no docs and no "No docs impact" reason, link and snippet checks, guide skeletons, a PR template section and an update-docs skill for coding agents. Use when someone asks to set up, scaffold, adopt or bootstrap a docs process, a docs gate, docs-as-code, or this kit in a project.
---

# Set up "docs are part of done"

The person wants this to be simple: they pasted one prompt and expect a working setup. Make every decision you can
from the project itself, ask once, then finish the job. Don't make them read the kit.

The kit's root is two folders above this file (`skills/docs-bootstrap/` → root). It holds `install.py` and
`templates/`. Below, `python3` means whatever runs Python 3.11+ here: `python3`, `python`, or `py` on Windows.

## 1. Check the machine

You need `git` and Python 3.11+ (`python3 --version`; on Windows `py --version`). If either is missing, tell the
person which, and offer to install it with the platform's package manager:

- Windows: `winget install Git.Git` / `winget install Python.Python.3.12`
- macOS: `brew install git python@3.12`
- Debian/Ubuntu: `sudo apt-get install -y git python3`

Install only after they agree. If they decline, stop and say what is needed.

## 2. Look around (read only)

Work out, without asking:

- **Host and CI:** `git remote -v` (GitHub, GitLab, other); CI files (`.github/workflows/`, `.gitlab-ci.yml`, ...).
- **Base branch:** `git symbolic-ref refs/remotes/origin/HEAD`, else `main` or `master`, whichever exists.
- **Product code paths:** the folders that hold source, UI and configuration. Leave out tests, CI, build output,
  vendored code and docs.
- **Existing docs:** `docs/`, README, CONTRIBUTING, PR template, a docs site config (MkDocs, Docusaurus, ...).
- **Readers:** a UI means a user guide; an API, library, CLI or config format means a developer guide. Often both.
- **Agents:** `CLAUDE.md` or `.claude/` → Claude Code; `AGENTS.md` → other agents; neither → install for both.
- **Runnable samples:** shell commands or API calls in the existing docs.

## 3. Propose one plan and ask once

Send one short message: what you found, what you'll set up, and anything you're unsure about, as a single list
they can answer with "yes" or a few corrections. Use these defaults unless the project says otherwise:

| Choice | Default |
| --- | --- |
| Guides | `docs/user/` if there's a UI, `docs/dev/` if there's an API, CLI or library; existing `docs/` content stays where it is and is mapped |
| Product code | the paths you found in step 2 |
| CI | the project's host: GitHub → `--ci github`, GitLab → `--ci gitlab`, else `--ci none` |
| Gate | blocking (fails the PR) from day one; tell them a required-check setting finishes the job |
| Agents | `--agent` from step 2 |
| Snippets | on (the runner is harmless until samples are added) |
| Screenshots | off; mention it as a later step if there is a UI |
| Map rules | one rule per main product area, pointing at the page that describes it |

List every existing file you'll change (they are only appended to, never overwritten). Wait for their answer.

## 4. Install and configure

1. Create a branch, `docs-as-done-setup`, unless they said otherwise.
2. Run the installer from the kit (it never overwrites, and prints what it skipped):

   ```bash
   python3 <kit>/install.py <project> --ci <github|gitlab|none> --agent <claude|agents|both|none> [--screenshots]
   ```

3. Edit `docs/docs-map.toml`: `base`, `code_paths`, `docs_paths`, `markdown` (add existing docs folders), `history`
   (old plans or decision records, if any). Replace the example rule with the agreed rules, each pointing at a real
   page and, where it helps, a real `#heading`. Create a short page for any area that has none, rather than mapping
   it to an unrelated page.
4. Fill the guide READMEs: list existing pages, and fill "Where new features go" in `docs/dev/README.md` from the
   rules.
5. Merge anything the installer skipped (an existing PR template, workflow or CONTRIBUTING) by hand, keeping what
   was there.
6. If there's a runnable sample in the docs, move one into `docs/dev/snippets/`, embed it with a
   `<!-- snippet: path -->` marker, run `python3 tools/docs/embed_snippets.py --write`, and add its `step` line to
   `check.sh`. Otherwise leave the example.
7. If screenshots were chosen: adapt `scripts/docs-screenshots.mjs` (base URL, sign-in, one chapter per user page),
   add Playwright as a dev dependency, run `npx playwright install chromium` with their agreement, and set
   `screenshot_command` in the map.

## 5. Prove it works

Run these from the project root and fix whatever fails, until all pass:

```bash
python3 tools/docs/docs_gate.py --self-test
python3 tools/docs/docs_impact.py --verify
python3 tools/docs/check_links.py
python3 tools/docs/embed_snippets.py --check
python3 tools/docs/docs_impact.py --base <base>
```

Then show the gate both ways, with a list of changed files instead of a commit:

```bash
printf '%s\n' <a product code file> > "$TMP/changed.txt"
PR_BODY= python3 tools/docs/docs_gate.py --files "$TMP/changed.txt"                                  # must exit 1
PR_BODY='No docs impact: checking the gate accepts a reason' python3 tools/docs/docs_gate.py --files "$TMP/changed.txt"   # must exit 0
```

(PowerShell: `$env:PR_BODY = '...'` before the command.) Delete the kit's temporary clone.

## 6. Hand over

Keep it short:

- **Done:** what was installed and configured, and that every check passes.
- **Your turn** (only what you can't do):
  - commit and open the pull request (offer to do it);
  - make the docs check a required status check on the base branch (offer to do it with `gh` if they're an admin);
  - on Windows, before committing: `git add --chmod=+x tools/docs/*.py docs/dev/snippets/*.sh docs/dev/snippets/examples/*.sh`.
- **Every change from now on:** run `python3 tools/docs/docs_impact.py`, update what it lists, and put a Docs section
  (or `No docs impact: <reason>`) in the PR. Their coding agent does this through the installed `update-docs` skill.
- **Later, if wanted:** scripted screenshots, more map rules, `require_coverage` once every page has a rule.
