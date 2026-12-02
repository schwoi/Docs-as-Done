# Bootstrap prompt

Paste the text below into any coding agent (Claude Code, Codex, Cursor, Copilot agent mode, ...) opened in the
repository you want to set up. Replace `<KIT>` with where the kit lives: a local path, or a git URL the agent can
clone into a temporary folder outside the repository.

In Claude Code you don't need this: install the kit as a plugin and run `/docs-as-done:docs-bootstrap`.

---

```text
Set up a "docs are part of done" process in this repository using the docs-as-done kit at <KIT>.
(If <KIT> is a URL, clone it into a temporary folder outside this repository first.)

Read the kit's README.md, then follow skills/docs-bootstrap/SKILL.md exactly. In short:

1. Survey this repository read-only: remote and default branch, CI system, where product code lives, existing docs
   (folders, wiki, docs site, PR template, CONTRIBUTING, CLAUDE.md/AGENTS.md), whether there is a UI, and the
   Python version (3.11+ needed).
2. Ask me the skill's interview questions (readers, existing docs, product code paths, CI and base branch, which
   adoption phases to install now and whether the gate starts blocking, screenshots, snippets, AI agents, waiver
   wording), with your survey findings as defaults. Wait for my answers.
3. Show me a plan: files to add, existing files to change, docs-map.toml settings and first rules. Wait for my yes.
4. Install with the kit's install.py (install.cmd on Windows) on a new branch, configure docs/docs-map.toml and the rules, merge anything the
   installer skipped, and adapt the templates to this codebase.
5. Run every verification command in the skill until all pass, including proving the gate fails a code-only
   change with no waiver.
6. Hand over: what was installed, what was left for later, and the manual steps only we can do (required check,
   branch protection, announcing the rule). Don't commit or push unless I ask.
```
