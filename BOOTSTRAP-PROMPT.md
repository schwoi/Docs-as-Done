# Set up "docs are part of done" in any project

Open your coding agent (Claude Code, Codex, Cursor, Copilot, ...) in the project and paste this:

```text
Set up "docs are part of done" in this project using the kit at https://github.com/schwoi/Docs-as-Done.
Clone it into a temporary folder outside this project, then follow its skills/docs-bootstrap/SKILL.md.
```

That's all. The agent checks your machine, looks around the project, shows you one plan to approve, then installs,
configures and tests everything. It asks before installing software or changing existing files, and doesn't commit
unless you ask.
