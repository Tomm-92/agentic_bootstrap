# Intent 202612042225TW: governance-check

Author: Tom Wilkinson
Status: accepted
Accepted by: Tom Wilkinson, 2026-12-04

## Problem

The bootstrap run (plan 0001) built the controls in
`docs/bootstrap-implementation/project_governance.md`, and the owner activated them one
by one through `docs/records/governance_activation.md`. Nothing checks them as a whole
after that, so a control can stop working without anyone noticing.

Each check that exists today covers one piece:

- `tests/governance/` tests each hook, setting and script in isolation.
- `scripts/check_activation.py` catches a control moving from `active` back to `planned`.
  It runs only on pull requests that change `rules.yaml`.
- `tests/governance/test_rules.py` checks the shape of the catalogue, not whether
  anything enforces it.

These gaps stay open:

- **Wiring.** A hook file can exist and pass its tests while
  `.claude/settings.json` no longer registers it. Likewise `core.hooksPath` can be
  unset in a clone, or a workflow step can be dropped.
- **Evidence.** A ledger row can cite a test that was renamed or deleted, so a
  control stays `active` with no working evidence behind it.
- **Weakening outside `rules.yaml`.** Each of these weakens a control without changing
  a rule, so `check_activation.py` never sees it:
  - a deny rule or a sandbox path is removed;
  - `allowUnsandboxedCommands` is flipped;
  - a threshold is relaxed;
  - an allowlist is widened;
  - a check is made non-blocking.
- **Drift from the instructions.** The catalogue, the reference scripts and "Known
  gaps" in `project_governance.md` can diverge from what is installed. Nothing reports
  where they differ.

This repo has one author, and the owner's review is the only merge control, so any of
these gaps can merge unnoticed. Today the only way to find them is to read the whole
`project_governance.md` and the repo by hand.

## Proposed outcome

The owner can run one skill at any time and get a per-control report on the controls
in `project_governance.md`. For each control in `governance/rules.yaml`, the report
says whether the control is:

- **Implemented:** the thing named in its `by` field exists, and the rule matches the
  catalogue in `project_governance.md`, or the difference is an owner-applied change.
- **Still valid:** every piece of evidence its ledger row cites exists and still passes.
- **Still enforced:** it is wired in. Settings register the hooks, the deny rules and
  sandbox cover every protected path listed in `AGENTS.md`, `core.hooksPath` points at
  `.githooks`, and the workflow steps exist.
- **Not weakened:** compared with when it was activated, no tier was lowered, no
  control was removed, no allowlist was widened, no threshold was relaxed and no
  check was made advisory without saying so.
- **Not overlooked:** every `deny` rule still has an active D control. The report
  names each `planned` control with the stage that builds it, and flags any "Known
  gaps" entry that is no longer accurate.

Each result is `pass`, `fail` or `can't check`, and cites the file, line or command
behind it. The skill reports and never fixes. A fix to a protected path goes through
`proposals/<plan ID>/` as usual.

## Affected users and systems

- The owner, who runs the skill and acts on its findings.
- Coding agents, which can run it before handing over a governance change.
- `.claude/skills/` gains a skill, which `tests/governance/test_skills.py` covers.
- Possibly `scripts/` and `tests/governance/`, depending on open question 1.
- It reads `governance/`, `.claude/settings.json`, `.claude/hooks/`, `.githooks/`,
  `.github/workflows/`, `AGENTS.md`, the ledger and `project_governance.md`. It
  writes none of them.

## Constraints

- **Read-only.** The skill never writes to a protected path (GOV-002), changes
  `core.hooksPath` (GOV-004), pushes, or reads `.env` (SEC-001).
- **No paid calls.** It runs no integration tests and no `--real` sessions (COST-001).
  When a check needs one, it reports `can't check` with the command for the owner.
- **Deterministic where possible.** Principles 5 and 11 apply. A check that can be a
  script or test must not rely on model judgement. Judgement is only for what can't be
  scripted, such as whether a control's `by` text still describes the code.
- **Cheap.** It works in the session and starts no subagents, like `spec-security`
  and `adk-review`. It reads only what each check needs.
- **No new dependencies** (DEP-001).
- **No false "active".** A check that can't run never reports `pass`. This follows
  "A run that reports what it couldn't do has succeeded".

## Open questions

1. **Skill only, or a skill plus a script?** Recommendation: a deterministic
   `scripts/check_governance.py`, with tests in `tests/governance/`, for the mechanical
   checks (wiring, evidence, weakening). A thin skill runs it and adds the judgement
   checks (`by` text against the code, "Known gaps" and catalogue drift). This keeps
   hard checks deterministic, and the script can later run in CI unchanged.
2. **What counts as the baseline for "weakened"?** Recommendation: compare with the
   catalogue in `project_governance.md`, and with each file as it stood at the commit
   that activated the control, found through the ledger and git history. This adds
   no stored snapshot that could itself drift.
3. **Should it run the live refusal attempts from "After the run" step 3?**
   Recommendation: not in this change. They prove something only in a fresh armed
   session, and attempts 6 to 8 write files if the control has failed. The report
   lists them as owner-run checks.
4. **Should it cover `agent_governance.md` controls (A01 to A05)?** Recommendation: not
   yet. Cover `project_governance.md` and its amendments (such as GOV-007). Build it
   so the A0N controls can be added when phase A01 runs.
5. **Should it run in CI?** Recommendation: not in this change. Adding a job means a
   `.github/` proposal. Decide after a few manual runs show how noisy the checks are.
6. **Should it keep a record?** Recommendation: report in the terminal only. If the
   owner wants a dated record of each run, add `docs/records/governance_check.md` later.
