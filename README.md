# docs-as-done kit

Tools and templates for making documentation part of "done" in any repository: a change isn't finished until its
docs are updated, or the pull request explains in writing why no docs change is needed. The approach is explained in
the playbook "Docs as Part of Done"; this kit is the working version of it.

## Set it up

Open your coding agent (Claude Code, Codex, Cursor, Copilot, ...) in your project and paste:

```text
Set up "docs are part of done" in this project using the kit at https://github.com/schwoi/Docs-as-Done.
Clone it into a temporary folder outside this project, then follow its skills/docs-bootstrap/SKILL.md.
```

The agent checks your machine (offering to install Git or Python if they're missing), looks around the project,
shows you one plan to approve, then installs, configures and tests everything. It asks before installing software or
changing existing files, and doesn't commit unless you ask.

No agent? Run the installer yourself (below), then edit `docs/docs-map.toml` by hand.

## What it installs

| File | What it is |
| --- | --- |
| `docs/docs-map.toml` | Settings (product code paths, docs paths, base branch, folders) and the rules mapping code to docs pages, headings and screenshots |
| `tools/docs/docs_impact.py` | The per-branch report: pages and screenshots to check, unmapped code, docs that mention removed names, a draft PR Docs section. `--verify` checks the map itself |
| `tools/docs/docs_gate.py` | The CI gate: product code changed with no docs change and no valid `No docs impact: <reason>` line fails. `--self-test` covers 36 cases |
| `tools/docs/check_links.py` | Every relative link, image and `#heading` anchor in the Markdown files |
| `tools/docs/embed_snippets.py` | Keeps code blocks in pages identical to tested files under the snippets folder (`--write` / `--check`) |
| `docs/dev/snippets/check.sh` | Runs each documented snippet against a live instance and checks exit code and output |
| `docs/user/`, `docs/dev/` | Guide skeletons with README indexes |
| `.github/workflows/docs-check.yml` | GitHub Actions job running all checks (skips drafts). GitLab and other CI systems: `templates/ci/` |
| `.github/pull_request_template.md` | The PR Docs section with the waiver line |
| `CONTRIBUTING.md` section | The rule and the per-change steps |
| `.claude/skills/update-docs/SKILL.md` | The per-change procedure for coding agents, plus a pointer in `CLAUDE.md` or `AGENTS.md` |
| `scripts/docs-screenshots.mjs` | Optional Playwright skeleton for regenerating user guide screenshots, refusing protected environments |

The scripts need Python 3.11+ and nothing else. Nothing is overwritten: existing files are skipped and reported, and
sections are appended only when missing.

## The installer

The installer is `install.py` (Python 3.11+), with a wrapper for each platform:

```bash
./install.sh <repo> [options]                  # macOS, Linux
```

```bat
install.cmd C:\src\my-repo [options]            :: Windows, from cmd.exe or PowerShell
```

Or run it directly anywhere: `python3 install.py <repo> [options]` (Windows: `py install.py <repo> [options]`).

Options: `--ci github|gitlab|none`, `--agent claude|agents|both|none`, `--screenshots`, `--no-snippets`, `--dry-run`.
Defaults: `--ci github --agent claude`, with snippets, without screenshots.

## Windows

- **Python:** install 3.11 or newer (`winget install Python.Python.3.12`). Use `py` wherever the docs say `python3`,
  for example `py tools/docs/docs_impact.py`. The CI templates run on Linux runners and keep `python3`.
- **Line endings:** the installer writes LF files and adds a `.gitattributes` section that keeps `*.sh` and the docs
  scripts LF even with `core.autocrlf=true`. The scripts accept CRLF Markdown, and `embed_snippets.py --write` keeps
  a CRLF page CRLF.
- **Executable bit:** Windows doesn't record it. Before committing the installed files, run
  `git add --chmod=+x tools/docs/*.py docs/dev/snippets/*.sh docs/dev/snippets/examples/*.sh` so macOS and Linux
  colleagues can run them directly. CI is unaffected: it calls them through `python3` and `bash`.
- **Snippet runner:** `check.sh` and the snippets are bash. Run them with Git Bash (it comes with Git for Windows) or
  WSL: `bash docs/dev/snippets/check.sh <url>`.
- **Screenshots:** the Playwright script is Node and runs natively on Windows.

## Adoption path

Install all of it, but switch things on in this order: the rule and PR template, then the CI gate and link checker
(the biggest behaviour change for the least work), then tested snippets, scripted screenshots, and the map's rules
for your busiest code areas. Keep `require_coverage` empty until every guide page has a rule.

## Testing the kit

```bash
bash tests/run.sh     # installs into a throwaway repository and exercises every script (Git Bash on Windows)
```

`.github/workflows/test.yml` runs it on Linux, macOS and Windows (with `core.autocrlf=true`) and Python 3.11 and 3.13,
and also checks `install.cmd` from cmd.exe.
