#!/bin/bash
# Spec 202612240818TW. Tests proposals/<plan ID>/ as applied. In a throwaway clone it copies
# the proposal into place, commits it, and runs the Stop hook's checks, the governance check
# and the activation check. It prints every weakening since main, for the owner to accept.
set -euo pipefail
id=${1:-}
cd "$(dirname "$0")/.."
[[ -n $id && -d proposals/$id ]] || {
  echo 'usage: scripts/check_proposal.sh <plan ID>, with a folder in proposals/' >&2
  exit 2
}
[[ -z $(git status --porcelain) ]] || {
  echo 'check_proposal: commit your changes first. The clone holds only what is committed.' >&2
  exit 2
}
# macOS ignores TMPDIR without a template, and a session can write only there.
tmp=$(mktemp -d "${TMPDIR:-/tmp}/check-proposal.XXXXXX")
trap 'rm -rf "$tmp"' EXIT
git clone -q . "$tmp/repo"
git show main:governance/rules.yaml >"$tmp/main-rules.yaml"
git -C "$tmp/repo" update-ref refs/heads/main "$(git rev-parse main)"
ln -s "$PWD/.venv" "$tmp/repo/.venv"
cd "$tmp/repo"
cp -R "proposals/$id/." .
rm -rf "proposals/$id"
git add -A
git commit -q -m "Apply proposal $id"

failed=0
fail() {
  printf '%s:\n%s\n\n' "$1" "$2" >&2
  failed=1
}
echo '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh >"$tmp/checks" 2>&1 &
checks=$!
# It exits 1 on any finding, so its output is judged below instead.
.venv/bin/python -m scripts.check_governance --since main >"$tmp/governance" 2>&1 || true
wait "$checks" || fail 'The checks fail with the proposal applied' "$(<"$tmp/checks")"
out=$(.venv/bin/python scripts/check_activation.py --since "$tmp/main-rules.yaml" 2>&1) ||
  fail 'The activation check fails' "$out"

grep -q '^Governance check\.' "$tmp/governance" ||
  fail 'The governance check did not run' "$(<"$tmp/governance")"
# core.hooksPath is set per clone, and only the owner sets it (GOV-004), so this clone lacks it.
found=$(grep -E '^FAIL [a-z]+ .*\[[a-z]+\]: ' "$tmp/governance" |
  grep -vF 'core.hooksPath is not .githooks in this clone' || true)
other=$(grep -vF '[weakened]: ' <<<"$found" || true)
[[ -z $other ]] || fail 'The governance check finds more than weakenings' "$other"
echo 'Weakenings since main, for the owner to accept:'
grep -F '[weakened]: ' <<<"$found" || echo 'none'
exit "$failed"
