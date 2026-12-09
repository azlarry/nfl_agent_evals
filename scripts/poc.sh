#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BRANCH="fix/3-poc-acceptance"
URL="https://github.com/azlarry/nfl_agent_evals.git"
if [ "${1:-}" != "--apply" ]; then
  echo "Dry run: clone the committed candidate into reports/local/poc."
  echo "Set up pinned data/dependencies, then test all eight design examples."
  echo "If all pass: run four configs, three repeats, then the local judge."
  echo "Prepare ten independent human reviews and verify repo presentation."
  echo "Hosted models and OpenTelemetry are excluded. Use --apply."
  exit 0
fi
CURRENT="$(git -C "$ROOT" branch --show-current)"
if git -C "$ROOT" diff --quiet && git -C "$ROOT" diff --cached --quiet; then
  :
elif [ "$CURRENT" != "$BRANCH" ]; then
  git -C "$ROOT" rev-parse --verify "$BRANCH" >/dev/null
  git -C "$ROOT" diff --quiet
  git -C "$ROOT" diff --cached --quiet "$BRANCH" --
  git -C "$ROOT" switch "$BRANCH"
fi
if [ -n "$(git -C "$ROOT" status --porcelain)" ]; then
  echo "A clean committed checkout is required; preserve local work." >&2
  exit 1
fi
BRANCH="$(git -C "$ROOT" branch --show-current)"
if [ -z "$BRANCH" ]; then
  echo "Use a named branch so the clean clone can fetch it." >&2
  exit 1
fi
SHA="$(git -C "$ROOT" rev-parse HEAD)"
TREE="$(git -C "$ROOT" rev-parse HEAD^{tree})"
BASE="$ROOT/reports/local/poc"
CHECKOUT="$BASE/checkouts/$SHA"
mkdir -p "$BASE/checkouts"
if [ ! -d "$CHECKOUT" ]; then
  git clone --branch "$BRANCH" "$URL" "$CHECKOUT"
fi
test "$(git -C "$CHECKOUT" remote get-url origin)" = "$URL"
test "$(git -C "$CHECKOUT" rev-parse HEAD)" = "$SHA"
git -C "$CHECKOUT" config --local user.name larry.stallman
EMAIL="62353121+azlarry@users.noreply.github.com"
git -C "$CHECKOUT" config --local user.email "$EMAIL"
NAME="$(git -C "$CHECKOUT" config --local --get user.name)"
ADDRESS="$(git -C "$CHECKOUT" config --local --get user.email)"
if [ "$NAME" != larry.stallman ] || [ "$ADDRESS" != "$EMAIL" ]; then
  echo "Private commit identity verification failed; stopping." >&2
  exit 1
fi
if [ -n "$(git -C "$CHECKOUT" status --porcelain)" ]; then
  echo "Validation clone changed; preserve it before rerunning." >&2
  exit 1
fi
if [ -f "$BASE/checkout.txt" ]; then
  cp -p "$BASE/checkout.txt" "$BASE/checkout.txt.bak"
fi
printf '%s\n' "$CHECKOUT" >"$BASE/checkout.txt"
printf '%s\n' "$TREE" >"$BASE/tested-tree.txt"
test "$(cat "$BASE/checkout.txt")" = "$CHECKOUT"
"$CHECKOUT/scripts/setup.sh" --apply
ENVFILE="$CHECKOUT/reports/local/poc/environment.txt"
mkdir -p "$(dirname "$ENVFILE")"
if [ -f "$ENVFILE" ]; then cp -p "$ENVFILE" "$ENVFILE.bak"; fi
{
  echo "source_sha=$SHA"
  echo "source_tree=$TREE"
  CPU="$(sysctl -n machdep.cpu.brand_string 2>/dev/null || echo unknown)"
  echo "cpu_model=$CPU"
  echo "memory_bytes=$(sysctl -n hw.memsize 2>/dev/null || echo unknown)"
  echo "os_version=$(sw_vers -productVersion 2>/dev/null || echo unknown)"
  if command -v ollama >/dev/null; then ollama --version 2>&1 || true; fi
  echo "Latency is observational; machine load was not controlled."
} >"$ENVFILE"
if "$CHECKOUT/scripts/poc-metadata.sh" --apply; then
  echo "Repository presentation checked."
else
  echo "Repository presentation remains pending; model work continues."
fi
ARGS=(--apply --poc)
if [ "${2:-}" = "--retry" ]; then ARGS+=(--retry); fi
"$CHECKOUT/scripts/experiments.sh" "${ARGS[@]}"
