#!/usr/bin/env bash
# Installs the docs-as-done kit into a git repository. Never overwrites an existing file: it skips it and says so.
#
#   ./install.sh <target-repo> [--ci github|gitlab|none] [--agent claude|agents|both|none]
#                              [--screenshots] [--no-snippets] [--dry-run]
#
# Afterwards: edit docs/docs-map.toml (code_paths, docs_paths, base, rules), then run the checks it prints.
set -euo pipefail

KIT=$(cd "$(dirname "$0")" && pwd)
T=$KIT/templates
target='' ci=github agent=claude screenshots=0 snippets=1 dry=0

while [ $# -gt 0 ]; do
  case $1 in
    --ci) ci=$2; shift 2 ;;
    --agent) agent=$2; shift 2 ;;
    --screenshots) screenshots=1; shift ;;
    --no-snippets) snippets=0; shift ;;
    --dry-run) dry=1; shift ;;
    -h|--help) sed -n '2,8p' "$0"; exit 0 ;;
    -*) echo "unknown option $1" >&2; exit 2 ;;
    *) target=$1; shift ;;
  esac
done
[ -n "$target" ] || { echo "usage: install.sh <target-repo> [options]" >&2; exit 2; }
target=$(cd "$target" && pwd)
git -C "$target" rev-parse --git-dir > /dev/null 2>&1 || { echo "$target is not a git repository" >&2; exit 2; }

added=() skipped=() todo=()

put() {  # put <template path> <target path> [mode]
  local src=$T/$1 dst=$target/$2
  if [ -e "$dst" ]; then skipped+=("$2"); return; fi
  added+=("$2")
  [ "$dry" = 1 ] && return
  mkdir -p "$(dirname "$dst")"
  cp "$src" "$dst"
  [ "${3:-}" = x ] && chmod +x "$dst"
  return 0
}

append_section() {  # append_section <template path> <target path> <marker regex>
  local src=$T/$1 dst=$target/$2
  if [ -f "$dst" ] && grep -Eqi "$3" "$dst"; then skipped+=("$2 (section already present)"); return; fi
  added+=("$2 (section appended)")
  [ "$dry" = 1 ] && return
  mkdir -p "$(dirname "$dst")"
  { [ -s "$dst" ] && printf '\n'; cat "$src"; } >> "$dst"
}

# core: scripts, map, guide skeletons
for f in docslib.py docs_gate.py docs_impact.py check_links.py embed_snippets.py; do
  put "tools/docs/$f" "tools/docs/$f" x
done
put docs/docs-map.toml docs/docs-map.toml
put docs/user/README.md docs/user/README.md
put docs/user/01-getting-started.md docs/user/01-getting-started.md
put docs/dev/README.md docs/dev/README.md
append_section CONTRIBUTING.docs.md CONTRIBUTING.md '^#+ *docs are part of done'

if [ "$snippets" = 1 ]; then
  put docs/dev/snippets/check.sh docs/dev/snippets/check.sh x
  put docs/dev/snippets/examples/hello.sh docs/dev/snippets/examples/hello.sh x
fi
if [ "$screenshots" = 1 ]; then
  put docs-screenshots.template.mjs scripts/docs-screenshots.mjs
  [ "$dry" = 1 ] || mkdir -p "$target/docs/user/images"
  todo+=("add Playwright as a dev dependency and set screenshot_command in docs/docs-map.toml")
fi

case $ci in
  github)
    put .github/workflows/docs-check.yml .github/workflows/docs-check.yml
    if [ -e "$target/.github/pull_request_template.md" ]; then
      append_section .github/pull_request_template.md .github/pull_request_template.md '^## *docs'
    else
      put .github/pull_request_template.md .github/pull_request_template.md
    fi
    todo+=("make the 'docs impact, links and snippets' job a required status check on the default branch")
    ;;
  gitlab)
    put ci/gitlab-ci.docs.yml ci/gitlab-ci.docs.yml
    todo+=("include ci/gitlab-ci.docs.yml from .gitlab-ci.yml and add the Docs section to your MR template")
    ;;
  none) put ci/other-ci.md docs/dev/docs-ci.md ;;
  *) echo "unknown --ci $ci" >&2; exit 2 ;;
esac

case $agent in
  claude|agents|both|none) ;;
  *) echo "unknown --agent $agent" >&2; exit 2 ;;
esac
if [ "$agent" != none ]; then put agent/update-docs/SKILL.md .claude/skills/update-docs/SKILL.md; fi
if [ "$agent" = claude ] || [ "$agent" = both ]; then
  append_section agent/AGENTS.docs.md CLAUDE.md '^#+ *docs are part of done'
fi
if [ "$agent" = agents ] || [ "$agent" = both ]; then
  append_section agent/AGENTS.docs.md AGENTS.md '^#+ *docs are part of done'
fi

[ "$dry" = 1 ] && echo "(dry run: nothing written)"
echo "Added:";   for f in "${added[@]}"; do echo "  $f"; done
if [ ${#skipped[@]} -gt 0 ]; then echo "Skipped (already there; merge by hand if needed):"; for f in "${skipped[@]}"; do echo "  $f"; done; fi
echo
echo "Next:"
echo "  1. edit docs/docs-map.toml: base, code_paths, docs_paths, then one rule per product area"
for t in "${todo[@]}"; do echo "  - $t"; done
echo "  then run, from the repository root:"
echo "    python3 tools/docs/docs_gate.py --self-test"
echo "    python3 tools/docs/docs_impact.py --verify"
echo "    python3 tools/docs/check_links.py"
echo "    python3 tools/docs/embed_snippets.py --check"
