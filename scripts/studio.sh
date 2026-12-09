#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP="/Applications/Ollama.app/Contents/Resources"
export PATH="$PATH:/opt/homebrew/bin:/usr/local/bin:$HOME/.local/bin:$APP"
if [ "${1:-}" != --apply ]; then
  echo "Dry run: check macOS/Apple Silicon; install missing uv, gh and Ollama."
  for TOOL in git uv gh ollama brew; do
    if command -v "$TOOL" >/dev/null; then
      echo "$TOOL: found"
    else echo "$TOOL: missing"; fi
  done
  echo "Apply builds locked Python/data, downloads missing models, tests both."
  echo "Models come from configs; NFL evaluations require scripts/poc.sh."
  exit 0
fi
if [ "$(uname -s)" != Darwin ] || [ "$(uname -m)" != arm64 ]; then
  echo "Use a native Apple Silicon macOS Terminal (not Rosetta)." >&2
  exit 1
fi
VERSION="$(sw_vers -productVersion)"
if [ "${VERSION%%.*}" -lt 14 ]; then
  echo "Ollama requires macOS 14 or newer." >&2; exit 1
fi
OUT="$ROOT/reports/local/platform"
mkdir -p "$OUT"
MISSING=()
for TOOL in uv gh ollama; do
  if ! command -v "$TOOL" >/dev/null; then MISSING+=("$TOOL"); fi
done
if [ "${#MISSING[@]}" -gt 0 ]; then
  if ! command -v brew >/dev/null; then
    BASE="https://raw.githubusercontent.com/Homebrew/install/HEAD"
    INSTALLER="$(mktemp "$OUT/homebrew-install.XXXXXX")"
    curl -fsSL "$BASE/install.sh" -o "$INSTALLER"
    /bin/bash "$INSTALLER"
    if ! command -v brew >/dev/null; then
      echo "Homebrew install failed." >&2; exit 1
    fi
  fi
  for TOOL in "${MISSING[@]}"; do
    brew install "$TOOL"
    if ! command -v "$TOOL" >/dev/null; then
      echo "$TOOL install failed." >&2; exit 1
    fi
  done
fi
NAME="$(git -C "$ROOT" config --local --get user.name || true)"
ADDRESS="$(git -C "$ROOT" config --local --get user.email || true)"
EMAIL="62353121+azlarry@users.noreply.github.com"
if [ "$NAME" != larry.stallman ] || [ "$ADDRESS" != "$EMAIL" ]; then
  BACKUP="$(mktemp -d "$OUT/git-identity-before.XXXXXX")"
  chmod 700 "$BACKUP"
  git -C "$ROOT" config --local --get user.name >"$BACKUP/name" || true
  git -C "$ROOT" config --local --get user.email >"$BACKUP/email" || true
  git -C "$ROOT" config --local user.name larry.stallman
  EMAIL="62353121+azlarry@users.noreply.github.com"
  git -C "$ROOT" config --local user.email "$EMAIL"
fi
NAME="$(git -C "$ROOT" config --local --get user.name)"
ADDRESS="$(git -C "$ROOT" config --local --get user.email)"
if [ "$NAME" != larry.stallman ] ||
   [ "$ADDRESS" != 62353121+azlarry@users.noreply.github.com ]; then
  echo "Private commit identity verification failed." >&2; exit 1
fi
echo "Private repository commit identity verified."
"$ROOT/scripts/setup.sh" --apply
"$ROOT/.venv/bin/python" -m pytest -q
if ! curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
  export OLLAMA_HOST=127.0.0.1:11434
  ollama serve >>"$OUT/ollama-startup.log" 2>&1 &
  SERVER_PID=$!
  trap 'kill "$SERVER_PID" 2>/dev/null || true' EXIT
  READY=0
  for ATTEMPT in {1..30}; do
    if curl -fsS http://127.0.0.1:11434/api/tags >/dev/null 2>&1; then
      READY=1; break
    fi
    if ! kill -0 "$SERVER_PID" 2>/dev/null; then break; fi
    sleep 1
  done
  if [ "$READY" != 1 ]; then
    echo "Ollama failed to start; startup log is under reports/local/platform."
    exit 1
  fi
fi
SHA="$(git -C "$ROOT" rev-parse HEAD)"
MEMORY="$(sysctl -n hw.memsize)"
CPU="$(sysctl -n machdep.cpu.brand_string 2>/dev/null || echo unknown)"
ARGS=(-m agent_evals.dev_platform --apply --source-sha "$SHA")
ARGS+=(--memory-bytes "$MEMORY" --cpu-model "$CPU")
"$ROOT/.venv/bin/python" "${ARGS[@]}"
echo "Platform ready. GitHub login is only needed for repo metadata/pinning."
