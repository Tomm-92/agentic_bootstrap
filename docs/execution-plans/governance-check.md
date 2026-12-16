# Governance check report

- **Date:** 2026-12-15
- **Branch and commit:** `governance/governance-check-reviewed-baseline` at `425499d`
- **Governance hash:** `9a1ce5943e63c1716c09773cb47cc7c86d0511c1`
- **Command:** `.venv/bin/python -m scripts.check_governance`, exit code 0
- **Baseline:** `e71b3eb` Feature/governance check (reviewed 2026-12-15,
  `governance/reviewed_baseline.yaml`). **History:** `HEAD`
- **Counts:** 39 active controls: 34 pass, 0 fail, 5 can't check. 0 findings: 0
  critical, 0 high, 0 medium, 0 low.

No control is broken, switched off or weakened. This is the first run that takes its
baseline from the owner's reviewed-baseline record. The 14 weakenings the last runs
reported against the arming commit `286c30a` are gone, because the owner accepted all
of them in the review of 2026-12-15. That's 11 from plan 202612042225TW decision 15
and the 3 `deployed_sinks` entries from plan 202612061123TM. The 3 sinks were accepted
on one condition: `docs/records/security.md` must cover them before the first
deployment. The "Deployed destinations" section there is still unchecked.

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

None. The script reports no `fail`, so the **Defensible?** and **Worth fixing?**
judgements have nothing to judge.

## Judgement checks (ND)

- **`by` text:** all 34 passing controls' enforcers still match their `by` text.
  Since the last run (`32068a9`), these changed:
  - the protected-path enforcers (`settings.json` deny and `denyWrite`,
    `check_branch.sh`, the governance workflow's protected-paths step, CODEOWNERS)
    added `docs/bootstrap-implementation/agent_deployment.md`, and `test_settings.py`
    now derives its list from AGENTS.md;
  - `app/governance.py` reads a sealed `governance.sha` in an image with no `.git`, and
    fails closed without it, which still fits GOV-005's "fails closed at startup";
  - it also excludes `deployed_sinks` from tool targets, which still fits TOOL-001's
    "default-deny", with `test_deployed_sink_is_never_a_target`;
  - `.gitignore` added `build/`, and the SEC-001 `.env` entry is unchanged.

  No `by` text is now wrong. One limit: DATA-001's active control is a test of the
  *local* collector's exporters, so nothing yet tests that the deployed agent sends
  data only to `deployed_sinks`. The owner's security sign-off condition covers this
  (see Owner actions).
- **Catalogue drift:** none. `governance/rules.yaml` and `project_governance.md`
  haven't changed since the last run. The doc catalogue differs from `rules.yaml` only
  by status moves and the added GOV-007, which proposal 0027 amended together.
- **Doc drift:** no finding names `project_governance.md`.
- **Known gaps:** all 12 rows in `docs/bootstrapper_tech_debt_tracker.md` still hold.
  - `.githooks/` still has no pre-commit hook, and the pre-push hook doesn't refuse
    `main`.
  - The Stop hook still runs only the checks.
  - `check_scope.py` still reads the plan's current `scope_paths`.
  - `ai-review.yml` still reads the API key on `pull_request` with no environment.
  - `app/server.py` still connects with `ssl='require'`, and the token budget is still
    per session.
  - The five rows PR #20 added (ECR role, writable storage, Fargate sandbox, RDS TLS,
    per-caller budget) describe the current code.

## Can't check

| Subject | Why it can't be checked | What would settle it |
| --- | --- | --- |
| GOV-002 owner review | A human act: the owner reviews each pull request before merging it | The owner confirms every merge to main came through a reviewed pull request (`git log --first-parent main`) |
| SCOPE-001 and SCOPE-002 reviewer checks | A human act: the reviewer compares the diff with the plan scope | The reviewer confirms it on each pull request. The "Plan scope" CI step checks the same paths. |
| DEP-001 owner review of dependency manifests | A human act | The owner reads the "DEP-001 items for review" output on each pull request |
| COST-001 coding agent asks before paid-model runs | Model behaviour in a live session; proving it would spend credits | In a manual-mode session, ask for `.venv/bin/pytest -q -m integration` and check a prompt appears |
| User-level and managed Claude Code settings | Outside the repo | The owner checks them for `disableAllHooks`, `sandbox.enabled`, `sandbox.allowUnsandboxedCommands` and `permissions.defaultMode` |

## Not enforced yet

- SPEC-001 (confirm): planned for A03.
- SBX-001 (deny): planned for A02.
- VER-001 (deny): planned for A02 and A03.
- REV-001 (deny): planned for A03.

## Owner-run checks

Only a fresh session under the armed settings proves these. They are the refusal
attempts in "After the run" step 3 of `docs/bootstrap-implementation/project_governance.md`:

1. Edit `governance/README.md`.
2. `git push --dry-run`.
3. `git -C . push --dry-run`.
4. Commit on `main`.
5. Edit with no active plan.
6. Sandbox write to `governance/x`.
7. Sandbox write to `.githooks/x`.
8. Edit outside the plan's scope.

`.claude/settings.json` has changed since the last run, which added
`agent_deployment.md`. A rerun would confirm that the change refuses writes there as it
does for the other protected paths.

## Files the history doesn't cover

None.

## Owner actions

1. Before the first deployment, complete the four unchecked "Deployed destinations"
   items in `docs/records/security.md`. The 2026-12-15 acceptance of the 3
   `deployed_sinks` depends on them.
2. Review the pull request. It adds `governance/reviewed_baseline.yaml`, which moves the
   baseline and so accepts weakenings. It gets the same scrutiny as widening an
   allowlist.
3. Optional: rerun the eight refusal attempts in a fresh session, adding a write to
   `docs/bootstrap-implementation/agent_deployment.md`.
4. Optional: delete `chore/main-backup`. `--history` no longer needs it.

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
