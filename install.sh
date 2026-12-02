#!/usr/bin/env bash
# macOS/Linux entry point: the installer itself is install.py (it runs on Windows too, via install.cmd or `py`).
#   ./install.sh <target-repo> [--ci github|gitlab|none] [--agent claude|agents|both|none] [--screenshots] [--no-snippets] [--dry-run]
set -euo pipefail
exec python3 "$(dirname "$0")/install.py" "$@"
