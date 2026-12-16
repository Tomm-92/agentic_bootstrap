# Intent 202612152020TW: governance-check-reviewed-baseline

Author: Tom Wilkinson
Status: accepted
Accepted by: Tom Wilkinson, 2026-12-15

## Problem

`scripts/check_governance.py` compares the working tree with a baseline commit. By
default the baseline is the arming commit, `286c30a` on `chore/main-backup` (spec
202612042225TW, requirement 9). The script reports every weakening since then.

The owner has reviewed and accepted the weakenings found so far:

- **2026-12-08:** 11 findings, in decision 15 of plan 202612042225TW. These are the
  EVID-001 sprint review removed, `retention_days` going from 90 to 30, the 4 dice-roller
  tools, the `coding-agent` use for `claude-haiku-5-5`, and the 4 settings entries for
  the old doc paths. That same decision kept the arming baseline, with no default
  `--since`.
- **2026-12-15:** the 3 `deployed_sinks` entries in
  `governance/allowlists/services.yaml`: the ADOT sidecar, the `postgres_rw` session
  store and CloudWatch Logs. Plan 202612061123TM added them, through PR #20 (squash
  commit `859aaee`). Before the first deployment, `docs/records/security.md` must cover
  these three destinations, including a decision on
  `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS`.

On `main` a plain run still reports all 14 findings and exits 1. The owner finds this
noisy: each run raises accepted findings again, and a new weakening is hard to spot
among them. `--since <ref>` suppresses them, but only if the owner remembers the right
ref each time. The skill's report marks accepted findings as defensible, but only after
judging each one again, and the script's own output marks none.

Nothing in the repo records the 2026-12-15 acceptance or its condition. `security.md`
still covers only running locally. Its checklist names `.sessions/` and Tempo, and none
of the three deployed destinations.

## Proposed outcome

- **The baseline is a recorded owner decision.** The repo holds the last commit the
  owner reviewed, together with each accepted batch and its reason. A plain run of the
  script and of `/governance-check` compares against that commit. With the baseline at
  `e71b3eb`, today's `main` reports no weakening findings. A new weakening added after
  that commit is still reported.
- **Only the owner can move it.** A coding agent can't change the stored baseline,
  directly or through a script, because moving it accepts weakenings (GOV-002).
- **The history is still traceable.** Each accepted batch stays traceable to the plan
  and pull request behind it, so the reasons survive after the findings stop appearing.
- **`--since` still works** as a one-off override.
- **`security.md` records the condition.** It has unchecked items for the three
  deployed destinations: what each receives, and the decision on prompt and response
  capture in spans. The DATA-001 sign-off can't be completed without them.

## Affected users and systems

- **The owner:** runs the check, and moves the baseline when accepting findings.
- **`scripts/check_governance.py`:** how it chooses the default baseline, and its tests
  in `tests/governance/test_check_governance.py`.
- **`.claude/skills/governance-check/SKILL.md`:** its description of the baseline, and of
  how an accepted weakening is recorded.
- **Wherever the baseline record lives:** likely `governance/`, which changes the
  governance hash (GOV-005, GOV-006).
- **`docs/records/security.md`:** the new checklist items.
- **Spec 202612042225TW:** this change supersedes requirement 9's default baseline and
  decision 15's "no default `--since`".
- **No product-agent runtime behaviour changes.**

## Constraints

- **Protected record (GOV-002):** if the record goes in `governance/` or another protected
  path, the agent writes it to `proposals/<plan ID>/` and the owner applies it. If it
  changes the governance hash, the plan needs its `## Next session` section committed
  before handover (GOV-006).
- **Script stays read-only and free:** it makes no network calls and no paid-model calls
  (COST-001).
- **The check is not weakened:** a finding can stop appearing only because the owner
  accepted it, never because the script stopped detecting it. Each detector's tests keep
  passing unchanged.
- **Small and in style:** the smallest change that does the job, following `AGENTS.md`
  code style.
- **Before deployment:** the `security.md` items must exist before the first deployment
  of the dice roller.

## Open questions

1. **Where does the baseline record live?** Recommendation: a new file in `governance/`,
   for example `governance/reviewed_baseline.yaml`. That path is already protected by the
   deny rules, the sandbox, CODEOWNERS and the CI branch check, so nothing new needs
   protecting. Its cost is a hash change, and a new session, each time the owner moves
   the baseline. That fits an act which accepts weakenings. The alternative is
   `docs/records/` plus new protected-path entries in `AGENTS.md`, `.claude/settings.json`,
   `.githooks/check_branch.sh`, `.github/CODEOWNERS` and the governance workflow. That's
   more protected files to change, for the same effect.
2. **What does each entry hold?** Recommendation: the commit, the date, and a list of
   accepted findings with the plan or decision that justifies each. Then the report can
   cite the reason without judging again.
3. **Should the script still show accepted findings at all?** Recommendation: no. The
   record and `git log` keep them. Showing them again recreates the noise.
4. **What should `--history` default to?** `main`'s history before `f6ecfe4` is one
   squashed commit, so findings from before then need `chore/main-backup`. With a
   baseline after the squash, `main` covers everything new. Recommendation: default
   `--history` to `main` once the baseline is past `f6ecfe4`, and keep the option.
5. **Squash merges show as "committed directly on main":** `859aaee` came through PR #20,
   but the script can't see a merge commit. Should the history read the `(#NN)` suffix
   as the pull request? Recommendation: yes, if it stays a small change. Otherwise, a
   tech-debt row.
6. **Is the `security.md` change a separate small change?** It's a doc correction that
   needs no intent. Recommendation: keep it in this plan, because it records the
   condition of the same owner decision, and the plan's `scope_paths` lists it.
