---
id: '202612042225TW'
rules: [GOV-002, GOV-004, GOV-007, SCOPE-001, SCOPE-002, EVID-001, COST-001]
scope_paths:
  - scripts/check_governance.py
  - scripts/check_activation.py
  - tests/governance/test_check_governance.py
  - .claude/skills/governance-check/SKILL.md
  - README.md
  - docs/execution-plans/**
---

# Plan 202612042225TW: governance-check

## Goal

Intent: [202612042225TW-governance-check](../../intent/202612042225TW-governance-check.md)
Spec: [202612042225TW-governance-check](../../spec/202612042225TW-governance-check.md)

Nothing checks the controls in `project_governance.md` as a whole after activation, so
one can stop working unnoticed. This plan builds:

- `scripts/check_governance.py`, which deterministically reports `pass`, `fail` or
  `can't check` for each active control. Each `fail` carries a severity, a reason
  and its git history. Each `can't check` says why it can't be checked and what would
  settle it.
- `/governance-check`, a thin skill that runs the script and adds the judgement checks
  (spec requirement 11).

The first run uses `--history chore/main-backup`, because `main`'s history is
squashed.

## Files that change

- `scripts/check_activation.py`: rename `_proven` to `proven`, so the new script can
  reuse it with `read_ledger`. No behaviour change.
- `scripts/check_governance.py` (new). It holds:
  - **Parsing:**
    - `rules.yaml`, the ledger (reusing `read_ledger` and `proven`) and Evidence
      cells;
    - the doc sections, found by heading and file name: the "Rule catalogue" YAML,
      the "What the settings hold" bullets, the Stage 4 Build 8 sandbox JSON, the
      "Reference scripts" bash blocks and the `thresholds.yaml` block;
    - `AGENTS.md`'s "Protected paths" bullets.
  - **Check kinds:** `exists`, `executable`, `hook`, `deny`, `ask`, `sandbox`,
    `workflow_step`, `hooks_path`, `text`, `protected_deny`, `protected_sandbox` and
    `manual`. Each `manual` entry carries its reason and how to settle it.
  - **The registry:** a dict literal keyed by `(rule ID, by)` for all 39 active
    controls.
  - **Evidence:** ledger row, cited paths and cited tests.
  - **Local-settings checks:** only the four keys requirement 7 names.
  - **Weakening comparisons** against the baseline commit, and against the doc. The
    threshold direction table covers all nine current keys.
  - **Baseline and history:** `--since` and `--history`; `git log -S`; the `Plan:`
    trailer, plan file and merge commit; and the "history doesn't cover this file"
    listing.
  - **Severity table and report:** most severe first; exit 1 on any `fail`.
- `tests/governance/test_check_governance.py` (new). It covers everything in spec
  requirement 14, using temporary files and temporary git repos built with
  `subprocess` git, as `test_hooks.py` does. It makes no network calls.
- `.claude/skills/governance-check/SKILL.md` (new). It follows `spec-security`'s
  shape: front matter with `name` and `description`, cheap, no subagents, never
  edits. It runs the script, pastes the output unchanged, then adds the requirement
  11 judgement checks and the requirement 12 report.
- `README.md`: one paragraph under "Governance", after **Runtime.**, naming
  `/governance-check`, its `--history` and `--since` options, and that it only
  reports.

## Order of work

- [ ] Create branch `feature/governance-check` from `main`. Commit the intent, spec,
      this plan and `handover-project-gov-skill.md`, with the `Governance:` and
      `Plan: 202612042225TW` trailers. Leave the build-telemetry intent and spec and
      `handover-agent-gov.md` untracked.
- [ ] Rename `_proven` to `proven` in `check_activation.py`, and commit.
- [ ] Script, part 1: parsers, check kinds, evidence and local settings, each with
      tests.
- [ ] Script, part 2: the weakening comparisons (baseline and doc) and the threshold
      directions, with tests.
- [ ] Script, part 3: baseline lookup, `--history`, finding history, severity and
      report, with temporary-git-repo tests.
- [ ] Registry for all 39 active controls, with the coverage test against the real
      `rules.yaml`. Then commit the script and tests.
- [ ] Skill, then the README paragraph. Commit.
- [ ] Run `.venv/bin/python -m scripts.check_governance --history chore/main-backup`.
      Then follow the skill's steps on that output, because the new skill may not
      load until a new session. Record the findings, verdicts and `can't check`
      list under Proof. Add the stale ledger rows to Owner actions.
- [ ] ruff, mypy, vulture, and the unit and governance tests pass (verifier
      subagent). Paste the output.
- [ ] Move this plan to `completed/`, delete `handover-project-gov-skill.md`, and
      commit.

## Risks

- **Writing to `.claude/skills/`.** The Bash sandbox denies writes there; it isn't a
  protected path. The skill file is written with the Write tool, which may raise a
  permission prompt. If the write is refused, stop and ask.
- **Fragile doc parsing.** Hook registrations come from a prose bullet. The "each doc
  block is found" test fails loudly if a heading or bullet changes, rather than
  letting the check pass silently.
- **Slow runs.** Running the cited tests (mostly `test_hooks.py`) takes tens of
  seconds. That is accepted (spec concern 5).
- **Writes from the pytest subprocess.** It must write nothing to the repo. It runs
  with `-p no:cacheprovider` and `PYTHONDONTWRITEBYTECODE=1`, and writes its JUnit
  XML to a temporary directory outside the repo. A test asserts that `git status` is
  unchanged after a run on a temporary repo.
- **Registry maintenance.** It is keyed on the exact `by` text, so a reworded control
  fails the coverage test. This is intended (spec concern 3).

## Proof

Filled in during the build: the script's output on
`--history chore/main-backup`, the judgement-check report, and the verifier output.

## Decisions

Spec gaps found while planning, resolved here:

1. **Seven active controls have no ledger row.** The ledger header says rows exist
   only for controls that started `planned`. All seven are `active` in the doc
   catalogue:
   - GOV-002 owner review;
   - SCOPE-001 reviewer;
   - SCOPE-002 reviewer;
   - SEC-001 `.env` deny;
   - SEC-001 `.gitignore`;
   - DEP-001 owner review;
   - COST-001 agent asks.

   Their Evidence result is `pass: no ledger row required, active in the doc
   catalogue`. A missing row on any other active control is `fail`.
2. **Spec concern 4 says four stale rows; there are three.** They are GOV-004 CI,
   SEC-002 gitleaks and DEP-001 audit. SCOPE-002 CI now cites
   `tests/governance/test_check_scope.py`.
3. **A fixture cited as a node ID** (`tests/unittests/conftest.py::no_network`) is
   checked as defined in the file, not run as a test.
4. **Cited paths that git ignores are runtime output, not repo evidence.** For
   example, `.sessions/sessions.db`. Their existence isn't checked, and the report
   says so.
5. **What an Evidence cell cites.** It cites a path if the text has a `/` and an
   extension, as in `test_skills.py`'s `REPO_PATH`, optionally with `::name`. Bare
   names such as `AGENTS.md` in prose are not parsed; ND `text` checks cover them.
6. **The real baseline.** On `chore/main-backup`, the default baseline is `286c30a`,
   the PR #4 merge. `rules.yaml` was created with 7 active controls copied from the
   doc catalogue, so the first commit on the first-parent line that has it already
   counts. Weakening inside PR #4 before its merge is visible only through the doc
   comparison.
7. **A tool added to `tools.yaml` at the `deny` tier** is not reported. It widens
   nothing.
8. **A protected-path finding counts against a control.** A `protected_deny` failure
   counts against GOV-002 "permission deny on protected paths", and a
   `protected_sandbox` failure against GOV-002 "sandbox blocks indirect writes". So
   they get rule-based severity.
9. **"Other passing control."** An H control's `can't check` doesn't count as
   passing for the severity table.

## Owner actions

- Correct the three stale ledger Evidence cells to cite
  `.github/workflows/governance.yml` (EVID-001: the ledger is the owner's record).
- Review the first report's `not defensible` and `unclear` findings, and decide each.
- Keep `chore/main-backup` for as long as `--history` needs it.
