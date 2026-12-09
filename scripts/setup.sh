#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ "${1:-}" != "--apply" ]; then
  echo "Dry run: install locked dependencies, build pinned DB and golden set."
  echo "Use --apply to write. Downloads need internet on the first setup."
  exit 0
fi
command -v uv >/dev/null || { echo "uv is required" >&2; exit 1; }
cd "$ROOT"
export UV_CACHE_DIR="$ROOT/.cache/uv"
uv sync --frozen --python 3.12
"$ROOT/.venv/bin/python" "$ROOT/scripts/build_db.py" --download --apply
"$ROOT/.venv/bin/python" "$ROOT/evals/build_golden.py" --apply
"$ROOT/.venv/bin/python" "$ROOT/evals/build_acceptance.py" --apply
"$ROOT/.venv/bin/python" "$ROOT/scripts/check_instrument.py"
