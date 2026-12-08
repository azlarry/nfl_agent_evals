#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
REPO="azlarry/nfl_agent_evals"
TITLE="Complete proof-of-concept acceptance checks and portfolio presentation"
BODY="$ROOT/dev_notes/poc_acceptance_issue.md"
STATE="$ROOT/reports/local/poc/issue-url.txt"
if [ "${1:-}" != "--apply" ]; then
  echo "Dry run: create or reuse the proof-of-concept issue in $REPO."
  echo "Issue text: $BODY"
  exit 0
fi
command -v gh >/dev/null || { echo "GitHub CLI is required." >&2; exit 1; }
LOGIN="$(gh api user --jq .login)"
if [ "$LOGIN" != "azlarry" ]; then
  echo "GitHub CLI must be signed in as azlarry; no issue created." >&2
  exit 1
fi
RESULT="$(mktemp)"
trap 'rm -f "$RESULT"' EXIT
LIST=(issue list --repo "$REPO" --state all --search "$TITLE")
gh "${LIST[@]}" --limit 100 --json title,url >"$RESULT"
URL="$(python3 - "$RESULT" "$TITLE" <<'PY'
import json
import sys
matches = [r['url'] for r in json.load(open(sys.argv[1]))
           if r['title'] == sys.argv[2]]
if len(matches) > 1:
    raise SystemExit('Multiple matching issues; refusing to choose.')
print(matches[0] if matches else '')
PY
)"
if [ -z "$URL" ]; then
  URL="$(gh issue create --repo "$REPO" --title "$TITLE" --body-file "$BODY")"
fi
VERIFIED="$(gh issue view "$URL" --repo "$REPO" --json url --jq .url)"
if [ "$URL" != "$VERIFIED" ]; then
  echo "Issue verification failed; no tracking state written." >&2
  exit 1
fi
mkdir -p "$(dirname "$STATE")"
if [ -f "$STATE" ] && [ "$(cat "$STATE")" != "$URL" ]; then
  cp -p "$STATE" "$STATE.bak"
fi
printf '%s\n' "$URL" >"$STATE"
test "$(cat "$STATE")" = "$VERIFIED"
echo "Verified proof-of-concept issue: $URL"
