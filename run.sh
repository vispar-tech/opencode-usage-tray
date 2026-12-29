#!/bin/bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")" && pwd)"
cd "$ROOT"
if ! poetry run python -c "import AppKit, WebKit" >/dev/null 2>&1; then
  poetry install --no-interaction
fi
exec poetry run python -m opencode_usage "$@"
