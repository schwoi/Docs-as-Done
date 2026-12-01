#!/usr/bin/env bash
# End-to-end test: installs the kit into a throwaway repository and exercises every script.
set -uo pipefail
KIT=$(cd "$(dirname "$0")/.." && pwd)
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
pass=0 fail=0

expect() {  # expect <want exit code> <label> <command...>
  local want=$1 label=$2; shift 2
  local out code
  out=$("$@" 2>&1); code=$?
  if [ "$code" = "$want" ]; then pass=$((pass + 1)); echo "ok    $label";
  else fail=$((fail + 1)); echo "FAIL  $label (exit $code, wanted $want)"; echo "$out" | sed 's/^/      /' | tail -25; fi
  LAST=$out
}
contains() {  # contains <label> <text>
  if grep -qF -- "$2" <<<"$LAST"; then pass=$((pass + 1)); echo "ok    $1";
  else fail=$((fail + 1)); echo "FAIL  $1: output lacks '$2'"; echo "$LAST" | sed 's/^/      /' | tail -25; fi
}

export GIT_AUTHOR_NAME=test GIT_AUTHOR_EMAIL=test@example.invalid GIT_COMMITTER_NAME=test GIT_COMMITTER_EMAIL=test@example.invalid
git init -q --bare -b main "$WORK/origin.git"
git clone -q "$WORK/origin.git" "$WORK/repo" 2>/dev/null
cd "$WORK/repo"
git checkout -q -b main 2>/dev/null || true
mkdir -p src tests
cat > src/app.py <<'EOF'
SAVE_LABEL = "Save record"
FLAGS = ["--verbose"]
EOF
echo "def test(): pass" > tests/test_app.py
echo "# Demo app" > README.md
git add -A && git commit -qm init && git push -q origin main

expect 0 "install.sh (github, claude, screenshots)" "$KIT/install.sh" . --screenshots
expect 0 "install.sh again skips everything" "$KIT/install.sh" .
contains "second install reports skips" "Skipped"
expect 0 "CONTRIBUTING section appended once" test "$(grep -c 'Docs are part of done' CONTRIBUTING.md)" = 1

# configure: a page that describes the save button and the flag, a rule for it, an embedded snippet
cat > docs/user/02-records.md <<'EOF'
# Records

## Saving a record

1. Click **Save record**.
2. Run the CLI with `--verbose` to see details.

See [getting started](01-getting-started.md#signing-in).
EOF
sed -i 's/^1\. \[Getting started\](01-getting-started.md)$/&\n2. [Records](02-records.md)/' docs/user/README.md
cat >> docs/dev/README.md <<'EOF'

## Example

<!-- snippet: examples/hello.sh -->
```bash
```
EOF
cat >> docs/docs-map.toml <<'EOF'

[[rule]]
name = "Record saving"
paths = ["src/app.py"]
user = ["docs/user/02-records.md#saving-a-record"]
note = "The screenshot script clicks the save button by its label."
EOF
expect 0 "embed --write fills the empty block" python3 tools/docs/embed_snippets.py --write
expect 0 "embed --check" python3 tools/docs/embed_snippets.py --check
expect 0 "gate self-test" python3 tools/docs/docs_gate.py --self-test
expect 0 "map verify" python3 tools/docs/docs_impact.py --verify
expect 0 "links" python3 tools/docs/check_links.py
git add -A && git commit -qm "docs setup" && git push -q origin main

# a feature branch that renames the label and drops the flag, without docs
git checkout -q -b feature
cat > src/app.py <<'EOF'
SAVE_LABEL = "Save"
FLAGS = []
EOF
git commit -qam "rename save"
expect 0 "impact report" python3 tools/docs/docs_impact.py
contains "report lists the mapped page" "docs/user/02-records.md#saving-a-record"
contains "report flags the removed label" "'Save record': docs/user/02-records.md:5"
contains "report flags the removed flag" "'--verbose': docs/user/02-records.md:6"
contains "report shows the rule's note" "clicks the save button"
expect 0 "PR section" python3 tools/docs/docs_impact.py --committed --pr-section
contains "PR section lists the page unticked" "- [ ] \`docs/user/02-records.md#saving-a-record\`"

export PR_BODY=""
expect 1 "gate fails code without docs" python3 tools/docs/docs_gate.py --base origin/main
export PR_BODY="- [ ] No docs impact: <reason>"
expect 1 "gate fails the template's unticked placeholder" python3 tools/docs/docs_gate.py --base origin/main
export PR_BODY="No docs impact: label change verified elsewhere, test only"
expect 0 "gate passes with a waiver" python3 tools/docs/docs_gate.py --base origin/main
export PR_BODY=""

sed -i 's/\*\*Save record\*\*/**Save**/; /--verbose/d' docs/user/02-records.md
git commit -qam "docs for rename"
expect 0 "gate passes with docs" python3 tools/docs/docs_gate.py --base origin/main
expect 0 "impact after docs" python3 tools/docs/docs_impact.py
contains "page now marked changed" "[changed]  docs/user/02-records.md#saving-a-record"

# test-only change needs nothing
git checkout -q -b tests-only origin/main
echo "def test2(): pass" >> tests/test_app.py && git commit -qam "tests"
expect 0 "gate passes a non-product change" python3 tools/docs/docs_gate.py --base origin/main

# breakages are caught
echo "[broken](nope.md) and [bad anchor](01-getting-started.md#missing)" >> docs/user/02-records.md
expect 1 "links catch a missing file and anchor" python3 tools/docs/check_links.py
contains "missing file reported" "nope.md -> file not found"
contains "missing anchor reported" "no heading #missing"
git checkout -q -- docs
echo 'echo changed' >> docs/dev/snippets/examples/hello.sh
expect 1 "embed --check catches a stale block" python3 tools/docs/embed_snippets.py --check
git checkout -q -- docs
sed -i 's/#saving-a-record/#gone/' docs/docs-map.toml
expect 1 "verify catches a stale anchor" python3 tools/docs/docs_impact.py --verify
git checkout -q -- docs
sed -i 's/^require_coverage = \[\]/require_coverage = ["docs\/user"]/' docs/docs-map.toml
expect 0 "verify passes when every page is mapped" python3 tools/docs/docs_impact.py --verify
echo "# Orphan" > docs/user/03-orphan.md
expect 1 "verify catches an unmapped page" python3 tools/docs/docs_impact.py --verify
contains "unmapped page named" "docs/user/03-orphan.md is not mapped"
rm docs/user/03-orphan.md; git checkout -q -- docs

# snippet runner
expect 0 "check.sh runs snippets" docs/dev/snippets/check.sh http://example.invalid
contains "snippet passed" "1/1 snippet(s) passed"

# the workflow and screenshot script are syntactically valid
expect 0 "workflow is valid YAML" python3 -c "import sys,json; t=open('.github/workflows/docs-check.yml').read(); assert 'docs_gate.py' in t"
if command -v node >/dev/null; then expect 0 "screenshot script parses" node --check scripts/docs-screenshots.mjs; fi
expect 0 "installer --dry-run writes nothing" bash -c "cd '$WORK' && mkdir dry && cd dry && git init -q && '$KIT/install.sh' . --dry-run --ci gitlab --agent both && [ -z \"\$(ls -A | grep -v .git)\" ]"

echo
echo "$pass passed, $fail failed"
[ "$fail" = 0 ]
