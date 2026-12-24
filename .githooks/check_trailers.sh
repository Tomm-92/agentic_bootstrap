#!/bin/bash
# GOV-004 and EVID-001. `--message <file>` checks a commit being made, whose parent is
# HEAD. Otherwise the arguments are a rev-list range, and each commit in it is checked
# against its own parent, because the trailer records the rules a commit was made under.
# Its plan is looked for in its own files, so a tag or branch can be pushed from any checkout.
problems=0
# check <label> <message> <parent> <the files that can hold the plan>
check() {
  local label=$1 message=$2 parent=$3 files=$4 trailers want plan
  [[ -n $parent ]] || return 0 # The repo's root commit.
  trailers=$(git interpret-trailers --parse <<<"$message")
  # A parent without governance/ has no hash to record.
  if want=$(git rev-parse -q --verify "$parent:governance"); then
    if [[ $(sed -n 's/^Governance: *//p' <<<"$trailers") != "$want" ]]; then
      echo "$label: needs the trailer 'Governance: $want'" >&2
      problems=1
    fi
  fi
  plan=$(sed -n 's/^Plan: *//p' <<<"$trailers")
  # An intent or spec counts, so each gate can be its own commit before the plan exists.
  if [[ ! $plan =~ ^[[:alnum:]]+$ ]] ||
    ! grep -qE "^docs/execution-plans/(plan/active|plan/completed|intent|spec)/$plan-[^/]*\.md$" <<<"$files"; then
    echo "$label: needs a 'Plan: <ID>' trailer naming a file in docs/execution-plans/plan/active/, plan/completed/, intent/ or spec/" >&2
    problems=1
  fi
}

if [[ $1 == --message ]]; then
  check 'commit message' "$(<"$2")" "$(git rev-parse -q --verify HEAD)" \
    "$(compgen -G 'docs/execution-plans/*/*.md'; compgen -G 'docs/execution-plans/plan/*/*.md')"
else
  for commit in $(git rev-list "$@"); do
    check "$commit" "$(git log -1 --format=%B "$commit")" "$(git rev-parse -q --verify "$commit^1")" \
      "$(git ls-tree -r --name-only "$commit" -- docs/execution-plans)"
  done
fi
exit "$problems"
