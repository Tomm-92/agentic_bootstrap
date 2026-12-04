---
id: '202612042227TW'
rules: [SCOPE-001, SCOPE-002, GOV-002, GOV-004, GOV-007]
scope_paths:
  - docs/bootstrapper_tech_debt_tracker.md
---

# Plan 202612042227TW: tech-debt-review

## Goal

Intent: none (doc correction: the tracker no longer matches the repo)

The owner reviewed `docs/bootstrapper_tech_debt_tracker.md` on 2026-12-04 to keep only gaps
that are still open and worth closing. This plan applies the result: 27 rows become 7.
18 rows are removed, rows 6 and 13 merge into one, row 19 merges into row 9, and rows 7
and 8 are rewritten because the gap is wider than they say. Row numbers are the
tracker's order before this change. The reason for each removal is recorded here under
Decisions, as `AGENTS.md` asks, not in the tracker.

## Files that change

- `docs/bootstrapper_tech_debt_tracker.md`: the table is replaced with the rows below. The
  intro paragraph stays as it is.

### The new table

| Gap | Rule | Close by |
| --- | --- | --- |
| Only `branch_guard.sh` stops commits on `main` and pushes. It matches command text with quoted text removed, so `sh -c 'git commit …'`, `sh -c 'git push'`, aliases and `GIT_CONFIG_*` variables get past it. Coding agents other than Claude Code don't run it at all, and nothing pins their governance hash per session. The sandbox already refuses writes to `.git/config`. | GOV-002, GOV-004, GOV-006 | `.githooks` checks that refuse a commit on `main` (pre-commit) and a push to `main` (pre-push), so the rule holds for every agent; then branch protection |
| The edit gate checks scope and acceptance lines only for the Edit, Write and NotebookEdit tools. A shell write (`sed`, a heredoc, a script), which auto mode encourages, can change files outside `scope_paths` or add `Status: accepted` to an intent or spec. CI's scope check reports the first only at the pull request, and is advisory. Nothing can tell who set an acceptance line. | SCOPE-002 | A Stop hook check that fails while the working tree has changes outside the active plan's `scope_paths`, or an added acceptance line in an intent or spec |
| A plan can widen its own scope. The edit gate exempts plan files, and both the gate and CI's scope check read the plan's current `scope_paths`, so a session can widen them without a prompt. CI's scope check also accepts any path that has a file in the plan's proposal folder. `REVIEW.md` asks ai-review to flag a widening, but ai-review is advisory and `ai-review: no` skips it. | SCOPE-002 | A CI step that lists in the pull request summary every `scope_paths` change made after the plan's first commit |
| CODEOWNERS, branch protection and required checks are unavailable on private GitHub Free with one author. A second gap waits on the same trigger: on `pull_request`, GitHub runs `ai-review.yml` as it is in the PR, so a same-repo PR that edits the workflow can reach the API key. Today nobody else can push a branch, and agents can't edit `.github/`. | GOV-002, DEP-001, REV-001, SEC-002 | "When the repo changes" in `docs/bootstrap-implementation/project_governance.md`. Branch protection doesn't cover the key: move it to an environment with required reviewers, or use `pull_request_target` |
| In Claude-only dev mode the reviewer has a different model ID but may be the same family as the planner and executor, so they can share blind spots. | REV-001 | Before production: move the reviewer to a different model family and run the eval suite (MODEL-001) |
| The `governance.session_tokens` gauge is labelled per session, so its cardinality grows with sessions. Fine locally; a shared backend needs a different approach. | COST-001, OBS-001 | Before moving to a shared backend |
| Paid CI checks are switched down: the coding-agent evals run only on request (`agent-evals: yes` or a manual dispatch, with no schedule), and the trailers `ci-triage: no` and `ai-review: no` skip the triage and the review. The owner asked for this, to keep spend low, and it is acceptable while the project is in development. | COST-001, MODEL-001 | Before the product is deployed to production, turn each check back on: evals by default on pull requests that change the agent setup, and on a schedule, and the skip trailers stop working |

The last three rows are unchanged.

## Order of work

- [x] Create branch `docs/tech-debt-review` from `main`.
- [x] Write this plan to `docs/execution-plans/plan/active/202612042227TW-tech-debt-review.md`.
- [x] Replace the tracker's table with the one above.
- [x] ruff, mypy, vulture, and the unit and governance tests pass (verifier).
- [x] Move this plan to `completed/` and commit the plan and the tracker together,
  with the `Governance:` and `Plan: 202612042227TW` trailers. Stage only those two
  paths: the untracked intents and specs for 202612042212TW and 202612042225TW are
  the owner's, and stay out of this commit.

## Risks

- Nothing reads the tracker's rows in code or tests, so no check breaks. A `grep` for
  links to the tracker found only `governance/allowlists/models.yaml`, whose comment points
  to the REV-001 row. That row is kept.
- `project_governance.md` still holds the original seed table under "Known gaps". It is a
  record of how the bootstrap was built and is protected, so it stays as it is.

## Proof

The verifier ran the CI checks with
`echo '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh`:
exit code 0, no output. Nothing in `app/` changed, so no scripted session was needed.
The tracker's table has 7 rows, matching the table above.

## Decisions

Removed because they are closed:

- **1, the bootstrap run isn't gated.** The hooks, deny rules and sandbox are live, and
  the ledger shows the S04 controls active.
- **2, deny rules don't stop scripts.** The sandbox's `denyWrite` covers the protected
  paths; the owner confirmed the refusal on 2026-11-11.
- **3, the plan check doesn't check scope.** `governance_gate.sh` checks `scope_paths`.
- **4, trailers are only instructions.** `commit-msg` and CI check them, and
  `core.hooksPath` is `.githooks`.
- **12, the sandbox can't be proven inside the run.** The owner confirmed it on
  2026-11-11.
- **20, the Haiku run and integration tests never ran.** The ledger records both on
  2026-11-11, confirmed by the owner.

Removed because another record covers them:

- **11, runtime rules are planned.** The A01–A05 controls are `pending` rows in
  `docs/records/governance_activation.md`.
- **16, no expiry and no redaction, and 22, prompts in spans.** Checklist items in
  `docs/records/security.md`, whose sign-off the ledger shows as `deferred`.
- **24, nothing keeps the plan in sync with the diff.** `REVIEW.md` has ai-review flag
  departures from the plan. A hook can't judge that.

Removed because closing them adds no real value now:

- **5, GOV-006 session-length metric.** It points to `docs/execution-plans/handover.md`,
  which doesn't exist, and no late-session drift has been seen. Plan 202612042212TW
  (build telemetry) gives per-session tokens and time; raise it again if that shows
  drift.
- **14, the sandbox blocks Docker.** Decided: `agent_governance.md` says not to loosen
  the sandbox for Docker, because the socket gives host access.
- **15, the user's message has no governance stamp.** Still true in ADK 2.14.0, but the
  session state and the invocation's other events carry the hash, and GOV-005 refuses a
  run whose hash changed. Accepted.
- **17, FS-001 symlink race.** A02's sandbox doesn't cover tool writes, so the planned
  fix was wrong. The path check resolves symlinks when the tool is called, so an escape
  needs another process to swap the path during that call. The example agent has no
  file-writing tools.
- **18, `commit-msg` and `--amend`.** Only an amended governance commit is affected,
  which is rare, and CI catches it.
- **23, `.diff` proposals.** `AGENTS.md` requires proposals as full files.
- **25, the `@claude` fix-on-comment loop.** A feature, not a gap. `/steward` handles PR
  comments locally, inside the session's controls.
- **26, `branch_guard.sh` false positives.** It fails safe, two cases were recorded, and
  the workaround is trivial.

Merged:

- **6 and 13** become one row on commits and pushes to `main`. The `.git/config` part of
  13 is closed: the sandbox refused even opening it for append.
- **19 goes into 9.** The key is exposed only once someone untrusted can push a branch,
  the same trigger as 9.

Other:

- `AGENTS.md` mentions "the handover" twice, but `docs/execution-plans/handover.md`
  doesn't exist. Out of scope here; listed under Owner actions.

## Owner actions

- Review the commit, then push and open a pull request.
- Decide whether to fix the two references to "the handover" in `AGENTS.md` (protected,
  so through a proposal in a later plan).
