#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ ! -x "$ROOT/.venv/bin/python" ]; then
  echo "Run scripts/setup.sh --apply first." >&2
  exit 1
fi
if [ "${1:-}" != "--apply" ]; then
  exec "$ROOT/.venv/bin/python" "$ROOT/scripts/experiments.py" "$@"
fi
mkdir -p "$ROOT/reports/local"
if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  command -v ollama >/dev/null || { echo "Ollama is required" >&2; exit 1; }
  ollama serve >>"$ROOT/reports/local/ollama.log" 2>&1 &
  SERVER_PID=$!
  trap 'kill "$SERVER_PID" 2>/dev/null || true' EXIT
  READY=0
  for ATTEMPT in {1..20}; do
    if curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
      READY=1
      break
    fi
    if ! kill -0 "$SERVER_PID" 2>/dev/null; then break; fi
    sleep 1
  done
  if [ "$READY" != "1" ]; then
    echo "Ollama did not start; inspect reports/local/ollama.log." >&2
    exit 1
  fi
fi
"$ROOT/.venv/bin/python" "$ROOT/scripts/experiments.py" "$@"
