#!/usr/bin/env bash
# Runs every documented snippet against a live instance and checks its exit code and output.
#
#   docs/dev/snippets/check.sh <base-url>
#
# Each `step` line names a snippet file, the exit code it must return and, optionally, regexes its output must match:
#   step api/health.sh 0 '"status": *"ok"'
# Snippets receive BASE_URL (and anything you export below) in their environment. Create the test data they need in
# `setup` and remove it in `teardown`; never point this at a shared or production environment.
set -uo pipefail
cd "$(dirname "$0")"
BASE_URL=${1:?usage: check.sh <base-url>}
export BASE_URL
fails=0 runs=0

setup() { :; }      # e.g. create a throwaway account or tenant and export its id
teardown() { :; }   # e.g. delete it
trap teardown EXIT

step() {
  local file=$1 want=$2; shift 2
  runs=$((runs + 1))
  local out code
  out=$(bash "$file" 2>&1); code=$?
  if [ "$code" != "$want" ]; then
    echo "FAIL $file: exit $code, expected $want"; echo "$out" | sed 's/^/    /' | head -20; fails=$((fails + 1)); return
  fi
  for rx in "$@"; do
    if ! grep -Eq -- "$rx" <<<"$out"; then
      echo "FAIL $file: output does not match /$rx/"; echo "$out" | sed 's/^/    /' | head -20; fails=$((fails + 1)); return
    fi
  done
  echo "ok   $file"
}

setup
# One line per snippet:
step examples/hello.sh 0 'hello'

echo "$((runs - fails))/$runs snippet(s) passed"
[ "$fails" = 0 ]
