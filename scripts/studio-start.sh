#!/usr/bin/env bash
# Standalone entry point: safe to run from a temporary bootstrap checkout.
set -euo pipefail
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin"
TARGET="$HOME/Code/personal/nfl_agent_evals"
BRANCH="fix/3-poc-acceptance"
URL="https://github.com/azlarry/nfl_agent_evals.git"
APPLY=0
RUN=0
while [ "$#" -gt 0 ]; do
  case "$1" in
    --apply) APPLY=1 ;;
    --run) RUN=1 ;;
    --path)
      shift
      TARGET="${1:?--path requires an absolute checkout path}" ;;
    *) echo "Unknown option: $1" >&2; exit 1 ;;
  esac
  shift
done
case "$TARGET" in
  /*) ;;
  *) echo "Checkout path must be absolute." >&2; exit 1 ;;
esac
if [ "$APPLY" != 1 ]; then
  echo "Dry run: clone/update the issue #3 branch at $TARGET."
  echo "Then install missing tools, set up Python/data and verify both models."
  echo "Use --apply. Add --run only to start acceptance after setup."
  exit 0
fi
if [ "$(uname -s)" != Darwin ]; then
  echo "This bootstrap is for macOS." >&2; exit 1
fi
if ! xcode-select -p >/dev/null 2>&1; then
  xcode-select --install
  echo "Complete Apple's Command Line Tools installer, then rerun this script."
  exit 2
fi
if [ ! -e "$TARGET" ]; then
  mkdir -p "$(dirname "$TARGET")"
  git clone --branch "$BRANCH" "$URL" "$TARGET"
else
  if [ ! -d "$TARGET/.git" ]; then
    echo "Destination exists without a Git checkout; preserving it." >&2
    exit 1
  fi
  ORIGIN="$(git -C "$TARGET" remote get-url origin)"
  case "$ORIGIN" in
    "$URL"|"$URL.git") ;;
    git@github.com:azlarry/nfl_agent_evals.git) ;;
    *) echo "Checkout origin is not the expected repository." >&2; exit 1 ;;
  esac
  if [ -n "$(git -C "$TARGET" status --porcelain)" ]; then
    echo "Existing checkout has changes; preserving all work." >&2; exit 1
  fi
  git -C "$TARGET" fetch origin "$BRANCH"
  git -C "$TARGET" switch "$BRANCH"
  git -C "$TARGET" merge --ff-only "origin/$BRANCH"
fi
LOCAL="$(git -C "$TARGET" rev-parse HEAD)"
REMOTE="$(git -C "$TARGET" rev-parse "origin/$BRANCH")"
if [ "$LOCAL" != "$REMOTE" ]; then
  echo "Local commits are not synced to the candidate branch; preserving them."
  exit 1
fi
"$TARGET/scripts/studio.sh" --apply
echo "Studio checkout: $TARGET"
echo "Continue issue #3 using dev_notes/mac_studio_handoff.md."
if [ "$RUN" = 1 ]; then "$TARGET/scripts/poc.sh" --apply; fi
