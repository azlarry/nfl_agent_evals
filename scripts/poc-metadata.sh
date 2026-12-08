#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO="azlarry/nfl_agent_evals"
OUT="$ROOT/reports/local/poc"
if [ "${1:-}" != "--apply" ]; then
  echo "Dry run: back up repo metadata, add description/topics, verify pin."
  exit 0
fi
command -v gh >/dev/null || { echo "GitHub CLI is required." >&2; exit 1; }
test "$(gh api user --jq .login)" = azlarry
mkdir -p "$OUT"
BEFORE="$(mktemp "$OUT/metadata-before.XXXXXX")"
VIEW=(repo view "$REPO" --json description,repositoryTopics)
gh "${VIEW[@]}" >"$BEFORE"
DESC="$(gh repo view "$REPO" --json description --jq '.description // ""')"
if [ -z "$DESC" ]; then
  DESC="Local NFL analyst agent with MCP tools and reproducible evals"
fi
EDIT=(repo edit "$REPO" --description "$DESC")
EDIT+=(--add-topic ai-agents --add-topic evaluations --add-topic mcp)
EDIT+=(--add-topic ollama --add-topic sqlite)
EDIT+=(--add-topic nfl --add-topic python)
gh "${EDIT[@]}"
gh "${VIEW[@]}" >"$OUT/metadata-after.json"
QUERY='query($owner: String!) {
  user(login: $owner) {
    pinnedItems(first: 6, types: [REPOSITORY]) {
      nodes { ... on Repository { nameWithOwner } }
    }
  }
}'
PINS=(api graphql -F owner=azlarry -f query="$QUERY")
if gh "${PINS[@]}" >"$OUT/profile-pins.json"; then
  echo "Profile pin query completed."
else
  printf '%s\n' '{}' >"$OUT/profile-pins.json"
fi
"$ROOT/.venv/bin/python" - "$OUT" <<'PY'
import json
import pathlib
import sys
out = pathlib.Path(sys.argv[1])
metadata = json.loads((out/'metadata-after.json').read_text())
topics = {t['name'] for t in metadata['repositoryTopics'] or []}
required = {'ai-agents','evaluations','mcp','ollama','sqlite','nfl','python'}
if not metadata['description'] or not required <= topics:
    raise SystemExit('Description/topic verification failed')
profile = json.loads((out/'profile-pins.json').read_text())
user = (profile.get('data') or {}).get('user') or {}
nodes = user.get('pinnedItems',{}).get('nodes',[])
repo = 'azlarry/nfl_agent_evals'
pinned = any(n.get('nameWithOwner') == repo for n in nodes)
state = {'description_verified':True,'required_topics_verified':True,
         'profile_pin_verified':pinned}
target = out/'presentation.json'
if target.exists():
    target.with_suffix('.json.bak').write_bytes(target.read_bytes())
target.write_text(json.dumps(state,indent=2)+'\n')
print('Description verified; topic count:',len(topics))
print('Profile pin verified:',pinned)
if not pinned:
    print('Pending: pin nfl_agent_evals on your GitHub profile.')
PY
