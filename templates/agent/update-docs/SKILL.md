---
name: update-docs
description: Keep this repository's user guide and developer guide current with a change. Use whenever an issue is worked, a branch is finished, or a pull request is prepared, opened or updated, and whenever someone asks what docs a change needs, to regenerate screenshots, to verify snippets, or to write the PR's "Docs" section. It runs the docs impact report, updates the pages, snippets and screenshots it lists, runs the checks, and drafts the PR "Docs" section. A change is not done, and a PR is not opened, until this has run.
---

# Update the docs for a change

Docs are part of done in this repository (CONTRIBUTING.md). A change is finished when the docs cover it, including
screenshots and snippets, or the pull request says `No docs impact: <reason>`. CI enforces the short form: the docs
check fails a PR that changes product code without a docs change or that line.

Run this before opening a pull request, and again after review changes that alter behaviour. Settings (product code
paths, docs folders, snippet and screenshot locations, the screenshot command) are in `docs/docs-map.toml`. Work
from the repository root. On Windows, use `py` where this says `python3`, and run `.sh` files with `bash` (Git Bash or
WSL).

## 1. Get the impact report and read the diff

```bash
git fetch origin
python3 tools/docs/docs_impact.py              # committed + uncommitted + untracked, against settings.base
python3 tools/docs/docs_impact.py --committed  # committed only
```

The report lists the pages and screenshots to check (`[changed]` or `[to check]`), product code no rule covers, docs
that mention names the diff removed, the rules' notes, and a draft PR section. Also read the diff itself and the
issue. The map narrows the search; it does not replace reading what changed.

## 2. Decide who sees the change

| Users see it (user guide) | Developers see it (developer guide) |
| --- | --- |
| a screen, button, label, menu or message changes | an API route, parameter, payload or error changes |
| a field appears, moves, is renamed or becomes required | a config key, file format or schema changes |
| a list, filter or sort behaves differently | a CLI command, flag, exit code or output changes |
| what a role may do changes | deployment, environment variables, events, webhooks |

An internal refactor, test or build tweak with no visible effect gets `No docs impact: <reason>` (step 7).

## 3. Update the pages

- Open every page the report lists and check it against the change. For unmapped code, find the page from the guide
  READMEs ("Where new features go"). When the gap will recur, add a rule to `docs/docs-map.toml`.
- User guide: plain language, numbered steps, keep existing headings (other pages and the map link to them).
- Developer guide: task based; runnable code goes in the snippets folder and is embedded (step 5).
- Design notes describe current behaviour: update them. Files under the `history` setting are never rewritten.
- New page: add it to its guide's README index and give it a rule in the map.
- Renamed or removed headings: fix every link (`python3 tools/docs/check_links.py` finds them) and the map's anchors.

## 4. Resolve references to removed or renamed things

For each hit in the report's "mentions something this diff removes" section, update the doc or confirm it refers to
something else. The scan is heuristic; also search for anything you know was renamed:

```bash
grep -rn --include='*.md' -e 'old_name' -e 'Old label' docs README.md
```

The screenshot script drives the app by visible labels: fix it in the same change when a label is renamed.

## 5. Snippets

```bash
python3 tools/docs/embed_snippets.py --write   # copy snippet files into the pages' marked code blocks
python3 tools/docs/embed_snippets.py --check
```

If a snippet or the code it exercises changed, run the snippet check against your own running instance (never a
shared one): `docs/dev/snippets/check.sh <base-url>`.

## 6. Screenshots

Regenerate the images the report lists with the command it prints, against a throwaway environment seeded with demo
data, never a shared, demo or production one. Look at every regenerated image before committing. A change to shared
styling means regenerating all of them. If no environment can run, do not fake pictures: list the ones still to take
in the PR and leave that box unticked. Images that can't be scripted go on the developer guide's Screenshot to-do.

## 7. Checks and the PR section

Run these last, after pages, pictures and snippets are final:

```bash
python3 tools/docs/check_links.py
python3 tools/docs/docs_impact.py --verify
python3 tools/docs/embed_snippets.py --check
```

Commit, then draft the PR's Docs section and edit it until it is true:

```bash
python3 tools/docs/docs_impact.py --committed --pr-section
```

- tick the pages you changed, name the screenshots regenerated and the ones you could not;
- say how snippets were verified;
- when nothing needs to change, give the waiver on a line of its own with a real reason (at least 10 characters, no
  placeholder), for example `No docs impact: internal refactor of the planner, output and config unchanged`.

Check the gate locally: `PR_BODY="$(cat body.md)" python3 tools/docs/docs_gate.py --base origin/main`.

## Done means

- [ ] every page the report lists was checked; affected ones (and indexes) are updated
- [ ] stale references are resolved
- [ ] snippets embedded and verified; screenshots regenerated from a throwaway environment
- [ ] links, map and snippet checks pass
- [ ] the PR description has a true `## Docs` section
