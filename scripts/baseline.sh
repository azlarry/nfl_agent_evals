#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ "${1:-}" != "--apply" ]; then
  echo "Dry run: run oracle and null three times and write instrument reports."
  echo "Use --apply to write. No model server is needed."
  exit 0
fi
cd "$ROOT"
PY="$ROOT/.venv/bin/python"
CONFIG="$ROOT/configs/small-planning.yaml"
OUT="$ROOT/reports/instrument"
ARGS=(--config "$CONFIG" --repeat 3 --out-dir "$OUT")
"$PY" -m agent_evals.run "${ARGS[@]}" --mode oracle
"$PY" -m agent_evals.run "${ARGS[@]}" --mode null
