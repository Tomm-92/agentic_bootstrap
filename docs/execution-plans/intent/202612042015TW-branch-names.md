# Intent 202612042015TW: branch-names

Author: Tom Wilkinson
Status: accepted
Accepted by: Tom Wilkinson, 2026-12-04

<!-- Copy to docs/execution-plans/intent/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts the spec. -->

## Problem

Branch names follow no convention. The repo has `feature/add-infra-pillar`,
`fix-forced-tool-choice`, `governance_bootstrap`, `ai_sdlc` and
`thomasmarkwilkinson/tmw-17-ai-sdlc-stage-4-coding-agent`. A reviewer can't tell from the
name what kind of change a branch carries, or whether it touches governance and needs the
closer review GOV-002 calls for.

Nothing stops one branch from carrying commits from more than one plan. The `Plan:`
trailers (GOV-004) record which plan each commit belongs to, but no check compares them
with each other. A branch reused for a second plan merges as one PR covering two plans,
which weakens the audit trail and the scope check (SCOPE-002).

## Proposed outcome

- Every new branch is named `<type>/<slug>`:
  - `<type>` is one of `feature`, `governance`, `fix`, `docs` or `chore`.
  - `<slug>` is lowercase letters and digits joined by single hyphens, such as
    `governance/branch-names`.
- A branch carries commits from one plan only: every commit on it, since it left `main`,
  has the same `Plan:` trailer.
- A `governance/` branch changes at least one protected path, and other types change none.
- Neither the plan ID nor a Linear issue key is required in the name. Plans in
  `docs/execution-plans/` and the commit trailers already tie the work to its evidence. A
  slug may include a Linear key, such as `feature/tmw-17-coding-agent`.
- An agent learns of a bad branch name or a second plan before it commits. Anyone else
  learns of it at push, and the PR shows it in CI.
- Branches that exist before this change are not renamed or checked.

## Affected users and systems

- Coding agents: Claude Code sessions get a new session-time check on commit.
- The owner and other people pushing: `pre-push` refuses a badly named branch.
- `governance/rules.yaml`: a new rule, or new controls on an existing one, and their
  activation ledger entries.
- `.claude/hooks/branch_guard.sh`, `.githooks/pre-push` and
  `.github/workflows/governance.yml`: the controls.
- `scripts/arm_governance.py`: it hardcodes `governance_bootstrap` and creates its own
  activation branches, so those names must follow the pattern.
- Docs that tell people how to start a change, such as the README and `AGENTS.md`.

## Constraints

- GOV-002: every file that enforces this is a protected path. The agent writes those
  changes to `proposals/<plan ID>/`, and the owner applies them.
- GOV-003: the rule needs a because, a tier, a kind and at least one control.
- Activation: a control becomes `active` only through an owner PR, with proof in the
  ledger.
- The governance workflow is advisory on private GitHub Free (`continue-on-error`). The
  session hook and `pre-push` are the real enforcement, as they are for trailers.
- The plan ID check depends on the timestamp-and-initials ID format from
  `thomasmarkwilkinson/plan-ids`. That branch was not yet on `origin/main` when this was
  written, so it must merge first.
- Changing `governance/` changes the governance hash, so the session that hands the change
  over ends there (GOV-006).

## Open questions

1. **Rule placement.** Should this be a new rule, or controls added to GOV-004, which
   already ties commits to plans? Recommendation: a new rule, such as `GOV-007`. Branch
   names and one plan per branch are their own requirement, with their own because, and
   GOV-004 stays about trailers.
2. **Tier.** Should a bad branch name be denied, or only warned about? Recommendation:
   deny at session and push. The fix is a `git branch -m`, so denying costs little.
3. **Slug equals plan name.** Should the slug have to match the plan's name, so
   `governance/branch-names` goes with `202612042015TW-branch-names.md`? Recommendation:
   suggest it in the docs but don't enforce it. Enforcing it would fix the branch name
   once the plan is named.
4. **Types.** Are `feature`, `governance`, `fix`, `docs` and `chore` enough?
   Recommendation: yes. `test` and `refactor` changes fit under `chore` or `fix`, and
   fewer types keep the choice quick.
5. **Branches with no plan commits yet.** What does the session check compare against on
   the first commit? Recommendation: the active plan's ID. With no commits on the branch,
   any active plan is accepted.
6. **Linear's branch format.** Should Linear's branch name setting change to match the
   new format? Recommendation: yes, to `feature/{issue-identifier}-{issue-title}` or
   similar, so a copied Linear branch name passes. This is a workspace setting the owner
   changes, not a repo change.
