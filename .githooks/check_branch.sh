#!/bin/bash
# GOV-007: a branch is named <type>/<slug> and carries commits from one plan. main is
# exempt: GOV-002 governs it.
#   --message <file>       commit-msg: the current branch's name, and the Plan trailer in
#                          <file> against the plans of the commits already on the branch.
#   --name <ref>           pre-push: the name of a remote ref being pushed.
#   --pr <branch> <range>  CI: the name, one plan across <range>, and the branch type
#                          against the protected paths <range> changes.
pattern='^(feature|governance|fix|docs|chore)/[a-z0-9]+(-[a-z0-9]+)*$'
# AGENTS.md's protected paths. tests/governance/test_hooks.py keeps this list in line.
protected=(governance docs/bootstrap-implementation/project_governance.md
  docs/bootstrap-implementation/agent_governance.md docs/bootstrap-implementation/agent_deployment.md
  .claude/settings.json
  .claude/settings.local.json .claude/hooks .claude/skills/agent-builder .github .githooks AGENTS.md CLAUDE.md
  app/AGENTS.md app/CLAUDE.md ruff.toml pytest.ini mypy.ini)
problems=0
fail() {
  echo "GOV-007: $1" >&2
  problems=1
}
check_name() {
  [[ $1 == main || $1 =~ $pattern ]] ||
    fail "branch '$1' needs a name matching $pattern. Rename it: git branch -m <type>/<slug>"
}
# The distinct Plan trailers of the non-merge commits in a rev-list range.
plans() { git log --no-merges --format='%(trailers:key=Plan,valueonly)' "$@" | sed '/^$/d' | sort -u; }

case $1 in
--message)
  branch=$(git branch --show-current)
  # A detached HEAD (a rebase or bisect), main, or a branch with no commits yet.
  [[ -z $branch || $branch == main ]] && exit 0
  check_name "$branch"
  git rev-parse -q --verify HEAD >/dev/null || exit "$problems"
  new=$(git interpret-trailers --parse <"$2" | sed -n 's/^Plan: *//p')
  bases=()
  for ref in main origin/main; do
    git rev-parse -q --verify "$ref" >/dev/null && bases+=("$ref")
  done
  for old in $(plans HEAD --not "${bases[@]}"); do
    [[ $old == "$new" ]] ||
      fail "this commit is for plan '$new', but '$branch' already has commits for plan '$old'. One branch carries one plan, so start a new branch. If those commits came from main, run git fetch and commit again."
  done
  ;;
--name)
  [[ $2 == refs/heads/* ]] && check_name "${2#refs/heads/}"
  ;;
--pr)
  check_name "$2"
  found=$(plans "$3")
  (($(wc -l <<<"$found") > 1)) && fail "the commits name more than one plan: $(tr '\n' ' ' <<<"$found")"
  changed=$(git diff --name-only "${3/../...}" -- "${protected[@]}")
  if [[ $2 == governance/* && -z $changed ]]; then
    fail 'a governance/ branch must change a protected path, and this one changes none. Rename it to another type.'
  elif [[ $2 != governance/* && -n $changed ]]; then
    fail "only a governance/ branch may change protected paths, and this one changes: $(tr '\n' ' ' <<<"$changed")"
  fi
  ;;
esac
exit "$problems"
