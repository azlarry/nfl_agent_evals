#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
if [ "${1:-}" != "--apply" ]; then
  exec "$ROOT/scripts/experiments.sh" --smoke
fi
exec "$ROOT/scripts/experiments.sh" --apply --smoke
