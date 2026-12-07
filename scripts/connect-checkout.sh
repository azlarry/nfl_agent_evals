#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REMOTE="https://github.com/azlarry/nfl_agent_evals.git"
if [ "${1:-}" != "--apply" ]; then
  echo "Dry run: connect this folder to GitHub without replacing work files."
  echo "Use --apply to create local Git metadata and set a private identity."
  exit 0
fi
MARKER="$ROOT/.git/nfl-bootstrap"
if [ -e "$ROOT/.git" ] && [ ! -f "$MARKER" ]; then
  echo "Git metadata already exists; leaving it untouched."
  exit 0
fi
command -v git >/dev/null || { echo "Git is required" >&2; exit 1; }
if [ ! -e "$ROOT/.git" ]; then
  git init -b main "$ROOT"
  touch "$MARKER"
fi
git -C "$ROOT" config user.name larry.stallman
git -C "$ROOT" config user.email 62353121+azlarry@users.noreply.github.com
if ! git -C "$ROOT" remote get-url origin >/dev/null 2>&1; then
  git -C "$ROOT" remote add origin "$REMOTE"
fi
if [ "$(git -C "$ROOT" remote get-url origin)" != "$REMOTE" ]; then
  echo "Unexpected origin; refusing to change it." >&2
  exit 1
fi
git -C "$ROOT" fetch origin main
git -C "$ROOT" reset --mixed origin/main
git -C "$ROOT" branch --set-upstream-to=origin/main main
rm "$MARKER"
if git -C "$ROOT" diff --quiet; then
  echo "Verified: tracked work files match GitHub."
else
  echo "Connected. Local work-file differences were preserved."
fi
