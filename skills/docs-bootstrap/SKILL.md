---
name: docs-bootstrap
description: Set up a "docs are part of done" process in a repository. Interviews the team about their stack, CI, docs and agents, then installs and configures the docs-as-done kit - the docs impact map and report, the CI docs gate with its "No docs impact" waiver, link and snippet checks, guide skeletons, the PR template section, an optional screenshot script, and an update-docs skill for coding agents. Use when someone asks to set up, scaffold, adopt or bootstrap a docs process, a docs gate, docs-as-code, or this kit in a repository.
---

# Bootstrap "docs are part of done" in a repository

You are setting up a process where documentation ships with every change: a map from code to docs, a report that
tells each change which pages to check, a CI gate that fails a change with no docs and no written waiver, checks for
links, snippets and the map, and an agent skill that walks each change through it.

The kit's root is two folders above this file (`skills/docs-bootstrap/` → kit root). It holds `install.sh`,
`templates/` and `README.md`. Read `README.md` once before starting.

Work in four phases. Don't write anything into the target repository until phase 2 is agreed.

## Phase 1: survey, then interview

**Survey first** (read only), so the questions carry sensible defaults instead of blanks:

- `git remote -v`, the default branch (`git symbolic-ref refs/remotes/origin/HEAD`), and the CI folder
  (`.github/workflows/`, `.gitlab-ci.yml`, `azure-pipelines.yml`, `Jenkinsfile`, `bitbucket-pipelines.yml`);
- the top-level layout and where product code lives (source, UI, configuration, schemas);
- existing docs: `docs/`, `README.md`, `CONTRIBUTING.md`, a wiki link, a docs site generator (MkDocs, Docusaurus,
  VitePress, Sphinx...), the PR template, `CLAUDE.md` / `AGENTS.md`;
- whether the product has a UI (and its framework) and whether the docs contain runnable commands or API samples;
- the operating system, and `python3 --version` (Windows: `py --version`); the scripts need 3.11+. On Windows use
  `py` wherever this skill says `python3`, and `bash` (Git Bash or WSL) for `.sh` files.

**Then ask** the questions below, in one or two rounds, offering the surveyed answer as the default. Use a
structured question tool if you have one; otherwise ask in a single message and wait. Skip any question the survey
already settles beyond doubt, and say what you assumed.

1. **Readers.** Who reads the docs: end users, developers or integrators, operators, or several of these? This sets
   which guides to create (`docs/user/`, `docs/dev/`, others).
2. **Existing docs.** Where do docs live today (repo folder, wiki, separate site)? Move them into the repo now, later,
   or keep them where they are and gate only what's in the repo?
3. **Product code paths.** Which paths should need docs or a waiver when they change? (Default: what the survey
   found, excluding tests, CI and build files.)
4. **CI system and base branch.** GitHub Actions, GitLab CI, other? Which branch do PRs target?
5. **How strict, how soon.** Which phases of the adoption path to install now:
   a. rule + PR template section only;
   b. plus the CI gate and link checker (recommended starting point);
   c. plus tested snippets;
   d. plus scripted screenshots;
   e. plus the docs map with rules for the main code areas.
   Should the gate start as a required check, or as a non-blocking check for a few weeks?
6. **Screenshots** (if the product has a UI and they chose d): which browser automation tool do they use, how do
   you start the app and seed demo data, and which environments must the script never touch?
7. **Snippets** (if they chose c): which commands or samples in the docs should be tested, and how does CI start an
   instance to run them against?
8. **AI agents.** Does the team use Claude Code, another coding agent (via `AGENTS.md`), both, or none?
9. **Waiver wording.** Keep `No docs impact: <reason>` with a 10-character minimum reason, or change it?

## Phase 2: plan, and confirm

Write back a short plan: the files to add, the sections to append to existing files, the `docs/docs-map.toml`
settings, the first rules (one per main product area: name, paths, target pages), and anything you will *not* do.
List every existing file you will change. Wait for a yes.

## Phase 3: install and configure

1. Create a branch (`docs-as-done-setup` or the team's naming), unless they said otherwise.
2. Run the installer from the kit root with the agreed options; it never overwrites existing files:

   ```bash
   python3 <kit>/install.py <repo> --ci github|gitlab|none --agent claude|agents|both|none [--screenshots] [--no-snippets]
   ```

   (Windows: `py <kit>\install.py ...` or `<kit>\install.cmd ...`.) On Windows, run the `git add --chmod=+x ...`
   command the installer prints before the files are committed.

   Use `--dry-run` first if the repository already has many of these files.
3. Edit `docs/docs-map.toml`: `base`, `code_paths`, `docs_paths`, `markdown`, `history`, `snippets_dir`,
   `screenshots_dir`, `screenshot_command`. Write the agreed rules, pointing at real pages and headings. Leave
   `require_coverage` empty until every guide page has a rule, and say so in the summary.
4. Merge anything the installer skipped (an existing PR template, CONTRIBUTING, workflow) by hand, keeping the
   team's existing content.
5. Adapt the guide skeletons to the agreed readers. If existing docs move into the repo, move them with `git mv`,
   fix their links, and map them.
6. If they chose screenshots: adapt `scripts/docs-screenshots.mjs` to their app (base URL, sign-in, one chapter per
   user guide page, protected targets) and add its dependency in a dev-only place. If they chose snippets: move one
   real command into `docs/dev/snippets/`, embed it with a marker, add its `step` line to `check.sh`, and fill in
   the CI snippets job (or leave it commented with a note).
7. If the gate starts non-blocking: on GitHub add `continue-on-error: true` to the gate step and note when to remove
   it; elsewhere use the CI system's equivalent.
8. In the installed `update-docs` skill, adjust anything that doesn't match the team (guide names, how to start a
   throwaway environment, the screenshot command).

## Phase 4: verify and hand over

Run, from the repository root, and fix until all pass:

```bash
python3 tools/docs/docs_gate.py --self-test
python3 tools/docs/docs_impact.py --verify
python3 tools/docs/check_links.py
python3 tools/docs/embed_snippets.py --check
python3 tools/docs/docs_impact.py --base <base>     # shows the report for this setup branch
PR_BODY='No docs impact: verifying the gate with a waiver line' python3 tools/docs/docs_gate.py --base <base>
```

Then prove the gate fails when it should: in a scratch commit (or with `--files`), a product-code-only change with
an empty `PR_BODY` must exit 1; undo it afterwards.

Hand over with:

- what was installed and configured, and what was skipped or left for later (with the adoption-path phase it belongs
  to);
- the manual steps only the team can do: make the CI job a required check, set up branch protection, announce the
  rule, review the first rules in the map;
- the commands each developer runs (the four checks and the impact report).

Commit only if asked; open the pull request as a draft if the team uses drafts. The setup PR itself changes docs, so
it passes its own gate.
