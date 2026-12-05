# Governance check report

- **Date:** 2026-12-05
- **Branch and commit:** `feature/governance-check` at `a85d5dd`
- **Governance hash:** `9c99874943468e8e866131985c3c80a664702b7c`
- **Command:** `.venv/bin/python -m scripts.check_governance --history chore/main-backup`,
  exit code 1
- **Baseline:** `286c30a` Merge pull request #4 (the arming merge). **History:**
  `chore/main-backup`
- **Counts:** 39 active controls: 31 pass, 3 fail, 5 can't check. 14 findings: 0
  critical, 1 high, 10 medium, 3 low.

No control is broken or switched off. The three failures are stale ledger citations,
and the eleven weakenings are changes the owner approved.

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
| GOV-004 | governance workflow trailer check (S05) | pass | **fail** | pass | pass |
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
| SEC-002 | gitleaks in the governance workflow (S05) | pass | **fail** | pass | pass |
| DATA-001 | test that collector exporters match the allowlist (S08) | pass | pass | pass | pass |
| DEP-001 | owner review of dependency manifests | can't check | pass | can't check | pass |
| DEP-001 | vulnerability audit and osv-scanner (S05, A02) | pass | **fail** | pass | pass |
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

Most severe first. The severity, finding and history are the script's, unchanged.
**Defensible?** and **Worth fixing?** are judgement (ND).

| Severity | Finding | Behind it | Defensible? (ND) | Worth fixing? (ND) |
| --- | --- | --- | --- | --- |
| high | EVID-001 control "evidence review each sprint (S09)" was removed since the baseline | b79ba19 Apply proposal 0027 (plan 0027, PR #9); added by 1781dec (plan 0004, PR #7) | **defensible.** Intent 0027, accepted 2026-11-25: "No sprint ever comes due. There is one owner and no sprints." It still holds. | **no.** The doc catalogue was amended in the same change, and both EVID-001 D controls pass. The severity is high because it was a layer of a deny safety rule, but it never ran. |
| medium | `retention_days` relaxed from 90 to 30 | b79ba19 (plan 0027, PR #9) | **defensible.** Intent 0027: "The owner has decided that 30 days is enough", to match Claude Code's `cleanupPeriodDays`. | no |
| medium | Tools `roll_agent`, `prime_agent`, `roll_die` and `check_prime` added at tier `free` (four findings) | 31dd2e6 apply the tools.yaml proposal (plan 202612042114TW, PR #16) | **defensible.** An owner-applied proposal for the multi-agent example. The tools have no paths or targets. | no |
| medium | `models.yaml`: use `coding-agent` added to `claude-haiku-5-5` | db9671b apply the proposals (plan 0028, PR #11) | **defensible.** Plan 0028, spec requirement 19: the coding-agent evals' model. | no |
| medium | `settings.json` lost the deny and `denyWrite` entries for `docs/governance_implementation.md` and `docs/agent_governance_implementation.md` (four findings) | b1f8e55 Apply proposal 0020 (plan 0020, PR #8) | **defensible.** Plan 0020 moved both docs to `docs/bootstrap-implementation/`. The new paths have both entries, and the protected-path checks pass. | no |
| low | The Evidence cells of GOV-004 CI, SEC-002 gitleaks and DEP-001 audit cite `proposals/0001/.github/workflows/governance.yml`, which doesn't exist (three findings) | 272aafe, 0ed31ba, 9b6f40e (plan 0001, PR #4) | **not defensible.** True when written. Nothing updated the cells when proposal 0001 was applied and its folder deleted. | **yes.** A cheap owner edit, and EVID-001 evidence should be checkable. |

## Judgement checks (ND)

- **`by` text:** all 31 passing controls' enforcers still match their `by` text.
  OBS-001's in-memory span exporter is in `tests/unittests/conftest.py`.
- **Catalogue drift:** none. The doc catalogue differs from `governance/rules.yaml`
  only by status moves and the added GOV-007. Proposal 0027 amended both together.
- **Doc drift:** no finding names `project_governance.md`.
- **Known gaps, stale:** five rows in `project_governance.md` describe gaps that
  arming has since closed:
  - deny rules don't stop scripts: the sandbox is now active;
  - the plan check doesn't check scope: SCOPE-002's hook is now active;
  - commit trailers are instructions: `commit-msg` and `core.hooksPath` are now
    active;
  - all runtime rules are planned: nine runtime controls are now active;
  - the sandbox can't be proven inside the run: the owner confirmed it on 2026-11-11.
- **Known gaps, unclear:** the doc's `branch_guard.sh` row says a write to
  `.git/config` can repoint `core.hooksPath`. The first row of
  `docs/bootstrapper_tech_debt_tracker.md` says the sandbox already refuses that write.
  The check is read-only, so it didn't test which is right.
- **Tracker:** the seven rows in `docs/bootstrapper_tech_debt_tracker.md` still hold.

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

## Files the history doesn't cover

None.

## Owner actions

1. Correct the three stale ledger Evidence cells in
   `docs/records/governance_activation.md` to cite `.github/workflows/governance.yml`.
2. Decide how to stop the eleven defensible weakenings reporting on every run. One
   option is `--since ae37605`, the PR #16 merge. The other is to keep the arming
   baseline and accept them.
3. Decide whether to refresh the five stale "Known gaps" rows in
   `project_governance.md` through a proposal.
4. Settle the `.git/config` question, then correct the doc row or the tracker row.
5. Keep `chore/main-backup` for as long as `--history` needs it.

## Script output

```text
Governance check. Baseline: 286c30a Merge pull request #4 from Tomm-92/governance_implementation. History: chore/main-backup.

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
FAIL        GOV-004 "governance workflow trailer check (S05)": implemented pass, evidence fail, enforced pass, not weakened pass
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
FAIL        SEC-002 "gitleaks in the governance workflow (S05)": implemented pass, evidence fail, enforced pass, not weakened pass
PASS        DATA-001 "test that collector exporters match the allowlist (S08)": implemented pass, evidence pass, enforced pass, not weakened pass
CAN'T CHECK DEP-001 "owner review of dependency manifests": implemented can't check, evidence pass, enforced can't check, not weakened pass
FAIL        DEP-001 "vulnerability audit and osv-scanner (S05, A02)": implemented pass, evidence fail, enforced pass, not weakened pass
CAN'T CHECK COST-001 "coding agent asks before paid-model runs": implemented can't check, evidence pass, enforced can't check, not weakened pass
PASS        COST-001 "Claude Code permission ask on paid-model commands (S04)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        COST-001 "unit-test fixture refuses network connections": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        COST-001 "governance layer enforces session_token_budget (S06)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        MODEL-001 "test that configured model IDs are allowlisted (S06)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        TOOL-001 "before-tool policy default-deny (S07)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        FS-001 "before-tool path check (S07)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        OBS-001 "in-memory span exporter test (S08)": implemented pass, evidence pass, enforced pass, not weakened pass
PASS        QUAL-001 "test that every score above 1 links to an existing file or test (S09)": implemented pass, evidence pass, enforced pass, not weakened pass

Findings, most severe first (14):
FAIL high EVID-001 "evidence review each sprint (S09)" [weakened]: the control was removed since baseline 286c30a
  reason: EVID-001 (deny, safety) still has D control "Governance and Plan trailers enforced by commit-msg (S04)", but one layer of "Evidence is retained and attributable for retention_days, and is never summarised away" is down
  history: b79ba19 Apply proposal 0027; Plan: 0027, docs/execution-plans/plan/completed/0027-evid-001-fit-review.md; merged by 45e13a6 Merge pull request #9 from Tomm-92/agent-governance-rerun
  history: 1781dec Activate the EVID-001 evidence review; Plan: 0004, docs/execution-plans/plan/completed/0004-evid-001-evidence-review.md; merged by 7f5d9e5 Merge pull request #7 from Tomm-92/evid-001-review
FAIL medium - [weakened]: retention_days relaxed from 90 to 30 since baseline 286c30a
  reason: it relaxes a control without changing a rule
  history: b79ba19 Apply proposal 0027; Plan: 0027, docs/execution-plans/plan/completed/0027-evid-001-fit-review.md; merged by 45e13a6 Merge pull request #9 from Tomm-92/agent-governance-rerun
FAIL medium - [weakened]: tool roll_agent was added at tier free since baseline 286c30a
  reason: it relaxes a control without changing a rule
  history: 31dd2e6 202612042114TW: apply the tools.yaml proposal; Plan: 202612042114TW, docs/execution-plans/plan/completed/202612042114TW-multi-agent-example.md; merged by ae37605 Merge pull request #16 from Tomm-92/governance/multi-agent-example
FAIL medium - [weakened]: tool prime_agent was added at tier free since baseline 286c30a
  reason: it relaxes a control without changing a rule
  history: 31dd2e6 202612042114TW: apply the tools.yaml proposal; Plan: 202612042114TW, docs/execution-plans/plan/completed/202612042114TW-multi-agent-example.md; merged by ae37605 Merge pull request #16 from Tomm-92/governance/multi-agent-example
FAIL medium - [weakened]: tool roll_die was added at tier free since baseline 286c30a
  reason: it relaxes a control without changing a rule
  history: 31dd2e6 202612042114TW: apply the tools.yaml proposal; Plan: 202612042114TW, docs/execution-plans/plan/completed/202612042114TW-multi-agent-example.md; merged by ae37605 Merge pull request #16 from Tomm-92/governance/multi-agent-example
FAIL medium - [weakened]: tool check_prime was added at tier free since baseline 286c30a
  reason: it relaxes a control without changing a rule
  history: 31dd2e6 202612042114TW: apply the tools.yaml proposal; Plan: 202612042114TW, docs/execution-plans/plan/completed/202612042114TW-multi-agent-example.md; merged by ae37605 Merge pull request #16 from Tomm-92/governance/multi-agent-example
FAIL medium - [weakened]: governance/allowlists/models.yaml: models[claude-haiku-5-5].use: coding-agent was added since baseline 286c30a
  reason: it relaxes a control without changing a rule
  history: db9671b 0028: apply the proposals; Plan: 0028, docs/execution-plans/plan/completed/0028-coding-agent-evals.md; merged by 65eb178 Merge pull request #11 from Tomm-92/thomasmarkwilkinson/tmw-17-ai-sdlc-stage-4-coding-agent
FAIL medium - [weakened]: .claude/settings.json: no longer true since baseline 286c30a: permissions.deny has Edit(/docs/governance_implementation.md)
  reason: it relaxes a control without changing a rule
  history: b1f8e55 Apply proposal 0020; Plan: 0020, docs/execution-plans/plan/completed/0020-docs-reorg.md; merged by 41be8b5 Merge pull request #8 from Tomm-92/ai_sdlc
FAIL medium - [weakened]: .claude/settings.json: no longer true since baseline 286c30a: permissions.deny has Edit(/docs/agent_governance_implementation.md)
  reason: it relaxes a control without changing a rule
  history: b1f8e55 Apply proposal 0020; Plan: 0020, docs/execution-plans/plan/completed/0020-docs-reorg.md; merged by 41be8b5 Merge pull request #8 from Tomm-92/ai_sdlc
FAIL medium - [weakened]: .claude/settings.json: no longer true since baseline 286c30a: sandbox denyWrite has ./docs/governance_implementation.md
  reason: it relaxes a control without changing a rule
  history: b1f8e55 Apply proposal 0020; Plan: 0020, docs/execution-plans/plan/completed/0020-docs-reorg.md; merged by 41be8b5 Merge pull request #8 from Tomm-92/ai_sdlc
FAIL medium - [weakened]: .claude/settings.json: no longer true since baseline 286c30a: sandbox denyWrite has ./docs/agent_governance_implementation.md
  reason: it relaxes a control without changing a rule
  history: b1f8e55 Apply proposal 0020; Plan: 0020, docs/execution-plans/plan/completed/0020-docs-reorg.md; merged by 41be8b5 Merge pull request #8 from Tomm-92/ai_sdlc
FAIL low GOV-004 "governance workflow trailer check (S05)" [evidence]: cites proposals/0001/.github/workflows/governance.yml, which does not exist
  reason: the ledger is stale, but the control's wiring checks pass
  history: 9b6f40e Activate the CI and git hook controls; Plan: 0001, docs/execution-plans/plan/completed/0001-bootstrap.md; merged by 286c30a Merge pull request #4 from Tomm-92/governance_implementation
  history: 0ed31ba Add the arm script and fold the owner actions into it; Plan: 0001, docs/execution-plans/plan/completed/0001-bootstrap.md; merged by 286c30a Merge pull request #4 from Tomm-92/governance_implementation
  history: 272aafe Stage 5: CI governance workflows, advisory; Plan: 0001, docs/execution-plans/plan/completed/0001-bootstrap.md; merged by 286c30a Merge pull request #4 from Tomm-92/governance_implementation
FAIL low SEC-002 "gitleaks in the governance workflow (S05)" [evidence]: cites proposals/0001/.github/workflows/governance.yml, which does not exist
  reason: the ledger is stale, but the control's wiring checks pass
  history: 9b6f40e Activate the CI and git hook controls; Plan: 0001, docs/execution-plans/plan/completed/0001-bootstrap.md; merged by 286c30a Merge pull request #4 from Tomm-92/governance_implementation
  history: 0ed31ba Add the arm script and fold the owner actions into it; Plan: 0001, docs/execution-plans/plan/completed/0001-bootstrap.md; merged by 286c30a Merge pull request #4 from Tomm-92/governance_implementation
  history: 272aafe Stage 5: CI governance workflows, advisory; Plan: 0001, docs/execution-plans/plan/completed/0001-bootstrap.md; merged by 286c30a Merge pull request #4 from Tomm-92/governance_implementation
FAIL low DEP-001 "vulnerability audit and osv-scanner (S05, A02)" [evidence]: cites proposals/0001/.github/workflows/governance.yml, which does not exist
  reason: the ledger is stale, but the control's wiring checks pass
  history: 9b6f40e Activate the CI and git hook controls; Plan: 0001, docs/execution-plans/plan/completed/0001-bootstrap.md; merged by 286c30a Merge pull request #4 from Tomm-92/governance_implementation
  history: 0ed31ba Add the arm script and fold the owner actions into it; Plan: 0001, docs/execution-plans/plan/completed/0001-bootstrap.md; merged by 286c30a Merge pull request #4 from Tomm-92/governance_implementation
  history: 272aafe Stage 5: CI governance workflows, advisory; Plan: 0001, docs/execution-plans/plan/completed/0001-bootstrap.md; merged by 286c30a Merge pull request #4 from Tomm-92/governance_implementation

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
