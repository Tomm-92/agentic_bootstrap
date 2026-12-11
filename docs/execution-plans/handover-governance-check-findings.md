# Handover: governance-check findings review (202612042225TW, reopened)

Written 2026-12-08, rewritten 2026-12-11. Update it as the work moves. The plan's last
step deletes it.

## Goal

The first governance check wrote `docs/execution-plans/governance-check.md`: 14
findings and 3 judgement notes. The owner reviewed each one. Plan 202612042225TW,
reopened, applies the result:

- correct three stale ledger Evidence cells;
- stop the skill checking the bootstrap doc's "Known gaps" seed list;
- settle the `.git/config` question and correct the tracker if it's wrong;
- rerun the check and replace the report.

## Where it stands

| Item | State |
| --- | --- |
| Plan | 202612042225TW, reopened: `docs/execution-plans/plan/active/202612042225TW-governance-check.md`. Decisions 15 and 16 hold the owner's review and why it reopened |
| Plan 202612082012TW | Withdrawn, never committed. GOV-007's commit-msg hook refused it on the stacked branch, and the governance-check PR can't merge yet |
| Branch | `feature/governance-check`, the open PR's branch. The owner switches to it from `fix/governance-check-findings` (both at `e8c5784`) and deletes that branch |
| Done | The reopen commit: plan moved to `active/`, scope widened, this handover rewritten |
| Next | A new session: correct the ledger Evidence cells (the plan's next unchecked step) |

The build-telemetry work (plan 202612042212TW) lives on `governance/build-telemetry`.
Don't commit it here.

## Watch out for

- **Switching branches is the owner's job.** The branches differ in `.claude/hooks/`,
  `.claude/settings.json` and `.claude/skills/`. The sandbox denies writes to all of
  them, so an agent's checkout fails partway and leaves files behind.
- **`.claude/skills/` is denied to Bash writes.** Use the Edit tool for `SKILL.md`. It
  may raise a permission prompt. If the edit is refused, stop and ask.
- **The `.git/config` probe** writes one harmless key and removes it straight away.
  Record the sandbox's exact refusal message, or the success, under Proof.
- **Commits carry `Plan: 202612042225TW`.** Any other plan ID on this branch is refused
  until the PR merges.

## Owner actions

- Review the ledger diff: only the three Evidence cells should change.
- If the probe shows the sandbox allows writes to `.git/config`, decide whether to add
  `./.git/config` to `denyWrite`. That needs its own `governance/` plan and a proposal.
- Push `feature/governance-check` when the plan completes.
