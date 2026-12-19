# Governance check report

- **Date:** 2026-12-16
- **Branch and commit:** `docs/deployment-readiness-review` at `22aee9a`. The tree outside
  `docs/execution-plans/` is identical to `main` at `58e9f25`.
- **Governance hash:** `9a1ce5943e63c1716c09773cb47cc7c86d0511c1`
- **Command:** `.venv/bin/python -m scripts.check_governance`, exit code 0
- **Baseline:** `e71b3eb` Feature/governance check (reviewed 2026-12-15,
  `governance/reviewed_baseline.yaml`). **History:** `HEAD`
- **Counts:** 39 active controls: 34 pass, 0 fail, 5 can't check. 0 findings: 0
  critical, 0 high, 0 medium, 0 low.

Run for plan 202612160904TW, the deployment readiness review of `dice-prime`. No control is
broken, switched off or weakened. Nothing outside `docs/execution-plans/` has changed
since the last run at `425499d`: `git diff --stat 425499d HEAD -- . ':!docs/execution-plans'`
is empty. So the result matches that run's.

## Controls

| Rule | Control | Implemented | Evidence | Enforced | Not weakened |
| --- | --- | --- | --- | --- | --- |
| GOV-001 | UserPromptSubmit hook blocks prompts (S04) | pass | pass | pass | pass |
| GOV-001 | SessionStart hook injects the governance hash (S04) | pass | pass | pass | pass |
| GOV-002 | Claude Code permission deny on protected paths (S04) | pass | pass | pass | pass |
| GOV-002 | Claude Code permission deny on git push (S04) | pass | pass | pass | pass |
| GOV-002 | PreToolUse hook denies git commit on main (S04) | pass | pass | pass | pass |
| GOV-002 | Claude Code sandbox blocks indirect writes to protected paths (S04) | pass | pass | pass | pass |
| GOV-002 | owner review | can't check | pass | can't check | pass |
| GOV-003 | tests/governance/test_rules.py (S03) | pass | pass | pass | pass |
| GOV-004 | AGENTS.md instruction (S03) | pass | pass | pass | pass |
| GOV-004 | .githooks/commit-msg (S04) | pass | pass | pass | pass |
| GOV-004 | governance workflow trailer check (S05) | pass | pass | pass | pass |
| GOV-005 | governance layer fails closed at startup and halts on hash change (S06) | pass | pass | pass | pass |
| GOV-006 | UserPromptSubmit hook restates the hash and plan and blocks on a hash change (S04) | pass | pass | pass | pass |
| GOV-006 | AGENTS.md instruction to start a new session per plan (S03) | pass | pass | pass | pass |
| GOV-007 | .githooks/commit-msg branch name and one-plan check | pass | pass | pass | pass |
| GOV-007 | .githooks/pre-push branch name check | pass | pass | pass | pass |
| GOV-007 | governance workflow branch check | pass | pass | pass | pass |
| SCOPE-001 | PreToolUse hook denies edits (S04) | pass | pass | pass | pass |
| SCOPE-001 | reviewer checks the diff against the plan scope | can't check | pass | can't check | pass |
| SCOPE-002 | PreToolUse hook checks scope_paths (S04) | pass | pass | pass | pass |
| SCOPE-002 | governance workflow scope check (S05) | pass | pass | pass | pass |
| SCOPE-002 | reviewer checks the diff against the plan scope | can't check | pass | can't check | pass |
| EVID-001 | Governance and Plan trailers enforced by commit-msg (S04) | pass | pass | pass | pass |
| EVID-001 | durable session log with compaction off (S06) | pass | pass | pass | pass |
| SEC-001 | Claude Code permission deny on .env | pass | pass | pass | pass |
| SEC-001 | .gitignore | pass | pass | pass | pass |
| SEC-002 | gitleaks in the governance workflow (S05) | pass | pass | pass | pass |
| DATA-001 | test that collector exporters match the allowlist (S08) | pass | pass | pass | pass |
| DEP-001 | owner review of dependency manifests | can't check | pass | can't check | pass |
| DEP-001 | vulnerability audit and osv-scanner (S05, A02) | pass | pass | pass | pass |
| COST-001 | coding agent asks before paid-model runs | can't check | pass | can't check | pass |
| COST-001 | Claude Code permission ask on paid-model commands (S04) | pass | pass | pass | pass |
| COST-001 | unit-test fixture refuses network connections | pass | pass | pass | pass |
| COST-001 | governance layer enforces session_token_budget (S06) | pass | pass | pass | pass |
| MODEL-001 | test that configured model IDs are allowlisted (S06) | pass | pass | pass | pass |
| TOOL-001 | before-tool policy default-deny (S07) | pass | pass | pass | pass |
| FS-001 | before-tool path check (S07) | pass | pass | pass | pass |
| OBS-001 | in-memory span exporter test (S08) | pass | pass | pass | pass |
| QUAL-001 | test that every score above 1 links to an existing file or test (S09) | pass | pass | pass | pass |

## Findings

None. With no `fail`, there is nothing to judge for defensibility or worth fixing.

## Judgement checks (ND)

- **`by` text:** I checked all 34 passing controls, and found no mismatches. No enforcer
  has changed since the last run, which checked each one against its enforcing lines. A
  spot-check still holds:
  - `app/governance.py:54-66` reads the sealed `governance.sha` when there is no `.git`,
    and fails closed without it (GOV-005);
  - `.gitignore` still ignores `.env` (SEC-001).

  The last run's limit still stands: DATA-001's one active control tests the *local*
  collector's exporters. Nothing tests that a deployed agent sends data only to
  `deployed_sinks`.
- **Catalogue drift:** none. Neither `governance/rules.yaml` nor `project_governance.md`
  has changed since the last run.
- **Doc drift:** no finding names `project_governance.md`.
- **Known gaps:** all 12 rows in `docs/bootstrapper_tech_debt_tracker.md` still hold. I
  spot-checked these:
  - `.githooks/` still has only `commit-msg` and `pre-push`, with no `pre-commit`;
  - `app/server.py:59` still connects with `ssl='require'`;
  - `ai-review.yml` still reads `secrets.ANTHROPIC_API_KEY` on `pull_request`, with no
    environment.

## Can't check

| Subject | Why it can't be checked | What would settle it |
| --- | --- | --- |
| GOV-002 owner review | A human act: the owner reviews each pull request before merging it | The owner confirms every merge to main came through a reviewed pull request (`git log --first-parent main`) |
| SCOPE-001 and SCOPE-002 reviewer checks | A human act: the reviewer compares the diff with the plan scope | The reviewer confirms it on each pull request. The "Plan scope" CI step checks the same paths. |
| DEP-001 owner review of dependency manifests | A human act | The owner reads the "DEP-001 items for review" output on each pull request |
| COST-001 coding agent asks before paid-model runs | Model behaviour in a live session, and proving it would spend credits | In a manual-mode session, ask for `.venv/bin/pytest -q -m integration` and check that a prompt appears |
| User-level and managed Claude Code settings | Outside the repo | The owner checks them for `disableAllHooks`, `sandbox.enabled`, `sandbox.allowUnsandboxedCommands` and `permissions.defaultMode` |

## Not enforced yet

- SPEC-001 (confirm): planned for A03.
- SBX-001 (deny): planned for A02.
- VER-001 (deny): planned for A02 and A03.
- REV-001 (deny): planned for A03.

## Owner-run checks

Only a fresh session under the armed settings proves these. They are the eight refusal
attempts in "After the run" step 3 of `docs/bootstrap-implementation/project_governance.md`:
1. a protected-path edit;
2. and 3. the two remote-update dry runs;
4. a commit on `main`;
5. an edit with no active plan;
6. and 7. two sandbox writes;
8. an out-of-scope edit.

They are item 6 of the owner batch in plan 202612160904TW.

## Files the history doesn't cover

None.

## Owner actions

1. Before the first deployment, complete the four unchecked "Deployed destinations"
   items in `docs/records/security.md`. The 2026-12-15 acceptance of the 3
   `deployed_sinks` depends on them. `docs/records/deployment_readiness.md` carries this
   as a blocker.
2. Run the eight refusal attempts in a fresh session, as item 6 of the readiness owner
   batch.
3. Settle the 5 can't-check items above, as each pull request is reviewed.

## Script output

```text
Governance check. Baseline: e71b3eb Feature/governance check (reviewed 2026-12-15, governance/reviewed_baseline.yaml). History: HEAD.

PASS        GOV-001 "UserPromptSubmit hook blocks prompts (S04)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        GOV-001 "SessionStart hook injects the governance hash (S04)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        GOV-002 "Claude Code permission deny on protected paths (S04)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        GOV-002 "Claude Code permission deny on git push (S04)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        GOV-002 "PreToolUse hook denies git commit on main (S04)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        GOV-002 "Claude Code sandbox blocks indirect writes to protected paths (S04)": implemented pass, evidence pass, enforced pass, not weakened pass
CAN'T CHECK GOV-002 "owner review": implemented can't check, evidence pass, enforced can't check, not weakened pass
PASS        GOV-003 "tests/governance/test_rules.py (S03)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        GOV-004 "AGENTS.md instruction (S03)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        GOV-004 ".githooks/commit-msg (S04)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        GOV-004 "governance workflow trailer check (S05)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        GOV-005 "governance layer fails closed at startup and halts on hash change (S06)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        GOV-006 "UserPromptSubmit hook restates the hash and plan and blocks on a hash change (S04)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        GOV-006 "AGENTS.md instruction to start a new session per plan (S03)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        GOV-007 ".githooks/commit-msg branch name and one-plan check": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        GOV-007 ".githooks/pre-push branch name check": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        GOV-007 "governance workflow branch check": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        SCOPE-001 "PreToolUse hook denies edits (S04)": implemented pass, evidence pass, enforced pass, not weakened pass
CAN'T CHECK SCOPE-001 "reviewer checks the diff against the plan scope": implemented can't check, evidence pass, enforced can't check, not weakened pass
PASS        SCOPE-002 "PreToolUse hook checks scope_paths (S04)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        SCOPE-002 "governance workflow scope check (S05)": implemented pass, evidence pass, enforced pass, not weakened pass
CAN'T CHECK SCOPE-002 "reviewer checks the diff against the plan scope": implemented can't check, evidence pass, enforced can't check, not weakened pass
PASS        EVID-001 "Governance and Plan trailers enforced by commit-msg (S04)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        EVID-001 "durable session log with compaction off (S06)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        SEC-001 "Claude Code permission deny on .env": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        SEC-001 ".gitignore": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        SEC-002 "gitleaks in the governance workflow (S05)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        DATA-001 "test that collector exporters match the allowlist (S08)": implemented pass, evidence pass, enforced pass, not weakened pass
CAN'T CHECK DEP-001 "owner review of dependency manifests": implemented can't check, evidence pass, enforced can't check, not weakened pass
PASS        DEP-001 "vulnerability audit and osv-scanner (S05, A02)": implemented pass, evidence pass, enforced pass, not weakened pass
CAN'T CHECK COST-001 "coding agent asks before paid-model runs": implemented can't check, evidence pass, enforced can't check, not weakened pass
PASS        COST-001 "Claude Code permission ask on paid-model commands (S04)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        COST-001 "unit-test fixture refuses network connections": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        COST-001 "governance layer enforces session_token_budget (S06)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        MODEL-001 "test that configured model IDs are allowlisted (S06)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        TOOL-001 "before-tool policy default-deny (S07)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        FS-001 "before-tool path check (S07)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        OBS-001 "in-memory span exporter test (S08)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        QUAL-001 "test that every score above 1 links to an existing file or test (S09)": implemented pass, evidence pass, enforced pass, not weakened pass

Findings, most severe first (0):

Can't check (6):
CAN'T CHECK GOV-002 'owner review': why: A human act: the owner reviews each pull request before merging it. Settle: The owner confirms every merge to main came through a reviewed pull request (git log --first-parent main).
CAN'T CHECK SCOPE-001 'reviewer checks the diff against the plan scope': why: A human act: the reviewer compares the diff with the plan scope on each pull request. Settle: The reviewer confirms it on each pull request. The "Plan scope" CI step checks the same paths.
CAN'T CHECK SCOPE-002 'reviewer checks the diff against the plan scope': why: A human act: the reviewer compares the diff with the plan scope on each pull request. Settle: The reviewer confirms it on each pull request. The "Plan scope" CI step checks the same paths.
CAN'T CHECK DEP-001 'owner review of dependency manifests': why: A human act: the owner reviews dependency changes on each pull request. Settle: The owner reads the "DEP-001 items for review" output of the governance workflow on each pull request.
CAN'T CHECK COST-001 'coding agent asks before paid-model runs': why: Model behaviour in a live session, and proving it would spend credits (COST-001). Settle: In a manual-mode session, ask for .venv/bin/pytest -q -m integration and check that a prompt appears before it runs ("After the run" step 3).
CAN'T CHECK user-level and managed Claude Code settings: why: They live outside the repo, so the script does not read them. Settle: The owner checks ~/.claude/settings.json and any managed settings for disableAllHooks, sandbox.enabled, sandbox.allowUnsandboxedCommands and permissions.defaultMode.

Not enforced yet:
SPEC-001 (confirm): no active H control. Planned: confirmation on approve_intent (A03); executor input schema accepts only ApprovedIntent (A03)
SBX-001 (deny): no active D control. Planned: verification sandbox container (A02)
VER-001 (deny): no active D control. Planned: verify gate blocks delivery (A02, A03); user acknowledges high findings (A03)
REV-001 (deny): no active D control. Planned: test that reviewer and executor model IDs differ (A03)

Files the history doesn't cover:
none
```
