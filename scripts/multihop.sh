#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BRANCH="fix/1-multihop-schema"
if [ "${1:-}" != "--apply" ]; then
  exec "$ROOT/scripts/experiments.sh" --multi-hop
fi
CURRENT="$(git -C "$ROOT" branch --show-current)"
if git -C "$ROOT" diff --quiet && git -C "$ROOT" diff --cached --quiet; then
  # A clean main checkout remains usable after merge or branch deletion.
  :
elif [ "$CURRENT" != "$BRANCH" ]; then
  # The prepared index must match the fetched branch and work files exactly.
  # This permits the sandbox handoff, but never discards unrelated local work.
  git -C "$ROOT" rev-parse --verify "$BRANCH" >/dev/null
  if ! git -C "$ROOT" diff --quiet; then
    echo "Work files changed; preserve them before switching branches." >&2
    exit 1
  fi
  if ! git -C "$ROOT" diff --cached --quiet "$BRANCH" --; then
    echo "Index differs from the experiment branch; refusing to switch." >&2
    exit 1
  fi
  git -C "$ROOT" switch "$BRANCH"
fi
if [ -n "$(git -C "$ROOT" status --porcelain)" ]; then
  echo "A clean experiment checkout is required; no model run started." >&2
  exit 1
fi
exec "$ROOT/scripts/experiments.sh" --apply --multi-hop
