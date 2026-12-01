#!/usr/bin/env bash
# Runs every local quality gate: backend lint/format/types/tests, frontend lint/format/types/tests/build.
# Usage (from the repository root): bash scripts/check.sh
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"

if [ -x "$ROOT/backend/.venv/Scripts/python" ]; then PY="$ROOT/backend/.venv/Scripts/python"  # Windows venv
else PY="$ROOT/backend/.venv/bin/python"; fi

echo "== backend"
cd "$ROOT/backend"
"$PY" -m ruff check .
"$PY" -m ruff format --check .
"$PY" -m mypy app
"$PY" -m pytest -q

echo "== frontend"
cd "$ROOT/frontend"
npm run lint
npm run format:check
npm test
npm run build

echo "All checks passed."
