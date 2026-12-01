## Docs are part of done

A change is not done until the docs it affects are updated, or the pull request states `No docs impact: <reason>`
with a real reason. Before opening or updating a pull request, follow the update-docs procedure in
`.claude/skills/update-docs/SKILL.md` (it applies to any agent, not only Claude Code). It starts from
`python3 tools/docs/docs_impact.py` and ends with the PR's `## Docs` section
(`python3 tools/docs/docs_impact.py --committed --pr-section`). Run screenshots and snippet checks only against a
throwaway environment, never a shared, demo or production one.
