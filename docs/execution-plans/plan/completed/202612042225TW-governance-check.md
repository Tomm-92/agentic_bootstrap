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
  - docs/records/governance_activation.md
  - docs/bootstrapper_tech_debt_tracker.md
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
- `docs/execution-plans/governance-check.md` (new): the report each run writes,
  replacing the last (decision 14).
- `README.md`: one paragraph under "Governance", after **Runtime.**, naming
  `/governance-check`, its `--history` and `--since` options, and that it only
  reports.

Reopened 2026-12-11 for the owner's review of the first report (decisions 15 and 16):

- `docs/records/governance_activation.md`: in the GOV-004 (trailer check), SEC-002
  (gitleaks) and DEP-001 (audit) rows, the Evidence cell's
  `proposals/0001/.github/workflows/governance.yml` becomes
  `.github/workflows/governance.yml`. Result and Owner check stay as they are.
- `.claude/skills/governance-check/SKILL.md`: step 2.4 "Known gaps", and its bullet in
  the report template, check only `docs/bootstrapper_tech_debt_tracker.md`.
- `docs/execution-plans/spec/202612042225TW-governance-check.md`: requirement 11's
  Known gaps bullet is amended the same way, with a note naming this reopening.
  `Status` is untouched.
- `docs/bootstrapper_tech_debt_tracker.md`: only if the probe shows that the sandbox
  allows writes to `.git/config`. The first row's sentence "The sandbox already refuses
  writes to `.git/config`." is then corrected.
- `docs/execution-plans/governance-check.md`: replaced by a fresh run's report.
- `docs/execution-plans/handover-governance-check-findings.md`: progress record while
  the reopening is open. Deleted when it completes.

## Order of work

- [x] Create branch `feature/governance-check` from `main`. Commit the intent, spec,
      this plan and `handover-project-gov-skill.md`, with the `Governance:` and
      `Plan: 202612042225TW` trailers. Leave the build-telemetry intent and spec and
      `handover-agent-gov.md` untracked.
- [x] Rename `_proven` to `proven` in `check_activation.py`, and commit.
- [x] Script, part 1: parsers, check kinds, evidence and local settings, each with
      tests.
- [x] Script, part 2: the weakening comparisons (baseline and doc) and the threshold
      directions, with tests.
- [x] Script, part 3: baseline lookup, `--history`, finding history, severity and
      report, with temporary-git-repo tests.
- [x] Registry for all 39 active controls, with the coverage test against the real
      `rules.yaml`. Then commit the script and tests.
- [x] Skill, then the README paragraph. Commit.
- [x] Run `.venv/bin/python -m scripts.check_governance --history chore/main-backup`.
      Then follow the skill's steps on that output, because the new skill may not
      load until a new session. Record the findings, verdicts and `can't check`
      list under Proof. Add the stale ledger rows to Owner actions.
- [x] ruff, mypy, vulture, and the unit and governance tests pass (verifier
      subagent). Paste the output.
- [x] Move this plan to `completed/`, delete `handover-project-gov-skill.md`, and
      commit.
- [x] Reopened at the owner's request: the skill writes its report to
      `docs/execution-plans/governance-check.md` on every run. Amend spec
      requirements 12 and 13, the skill and the README. Write the first run's
      report, rerun the checks, move the plan back to `completed/`, and commit.
- [x] Owner: switch to `feature/governance-check` (it and
      `fix/governance-check-findings` were both at `e8c5784`, so no file changes) and
      delete `fix/governance-check-findings`.
- [x] Reopened again, 2026-12-11, for the owner's review of the first report
      (decisions 15 and 16). Move this plan back to `active/`, add the two
      `scope_paths`, fold in withdrawn plan 202612082012TW, and update the handover.
      Commit.
- [x] Correct the three ledger Evidence cells. Commit.
- [x] Narrow the skill's Known gaps step and spec requirement 11. Commit.
- [x] Probe `.git/config` from the sandbox:
      `git config --local governance.probe 1`. If it is refused, the tracker row
      stands. If it succeeds, run `git config --local --unset governance.probe`
      straight away, correct the tracker row and add an owner action. Record the result
      under Proof. Commit any tracker change.
- [x] Rerun `.venv/bin/python -m scripts.check_governance --history chore/main-backup`
      and follow the skill's steps to rewrite `docs/execution-plans/governance-check.md`.
      Expected: the three evidence `FAIL`s pass, the 11 weakenings remain and are marked
      accepted, and no Known gaps note names `project_governance.md`. Commit.
- [x] ruff, mypy, vulture, and the unit and governance tests pass (verifier subagent).
      Paste the output under Proof.
- [x] Move this plan to `completed/`, delete the handover, and commit.
- [ ] Owner: push `feature/governance-check`, and review the ledger and spec diffs in
      the PR.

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
  with `-p no:cacheprovider` and `PYTHONDONTWRITEBYTECODE=1`, and its results are read
  from its `-rA` output, so it writes no report file. A test asserts that
  `git status --ignored` is empty after a run on a temporary repo.
- **Registry maintenance.** It is keyed on the exact `by` text, so a reworded control
  fails the coverage test. This is intended (spec concern 3).
- **Writing `SKILL.md` again (reopening).** The Bash sandbox denies writes to
  `.claude/skills/`. Use the Edit tool, which may raise a permission prompt. If the
  edit is refused, stop and ask.
- **The `.git/config` probe** writes one harmless key and removes it straight away.
  Nothing else in `.git/config` changes.
- **An amended accepted spec.** Requirement 11 changes after acceptance, as
  requirements 12 and 13 did at the first reopening. The owner sees the diff in the PR.

## Proof

**Checks.** `echo '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh`
(ruff, ruff format, vulture, mypy, unit and governance tests, as CI runs it) exited 0
with no output. `tests/governance/test_check_governance.py`: 61 passed.

**First run,** `.venv/bin/python -m scripts.check_governance --history chore/main-backup`
on 2026-12-05. It took about 20 seconds, exited 1, and left `git status` unchanged.
Two runs over the same tree gave byte-identical output.

- Baseline `286c30a`, the PR #4 merge. History `chore/main-backup`. Every compared file
  matches the backup's tip.
- 39 active controls: 31 `PASS`, 3 `FAIL` (evidence only), 5 `CAN'T CHECK` (the H
  controls). Plus one `can't check` for user-level and managed settings.
- Not enforced yet: SPEC-001, SBX-001, VER-001 and REV-001, all planned for A02 and A03.
- 14 findings, with the skill's judgement:

| Severity | Finding | Behind it | Defensible? (ND) | Worth fixing? (ND) |
| --- | --- | --- | --- | --- |
| high | EVID-001 "evidence review each sprint (S09)" removed | b79ba19, plan 0027, PR #9 | defensible: intent 0027, accepted 2026-11-25: "No sprint ever comes due. There is one owner and no sprints." Still true | no: the doc was amended in the same change; the D controls still pass |
| medium | `retention_days` 90 to 30 | b79ba19, plan 0027, PR #9 | defensible: intent 0027: "The owner has decided that 30 days is enough", to match `cleanupPeriodDays` | no |
| medium | 4 tools added at `free` (`roll_agent`, `prime_agent`, `roll_die`, `check_prime`) | 31dd2e6, plan 202612042114TW, PR #16 | defensible: owner-applied `tools.yaml` proposal, no paths or targets | no |
| medium | `models.yaml`: `coding-agent` use on `claude-haiku-5-5` | db9671b, plan 0028, PR #11 | defensible: plan 0028, spec requirement 19 | no |
| medium | 4 settings entries for the old doc paths (2 deny, 2 `denyWrite`) | b1f8e55, plan 0020, PR #8 | defensible: plan 0020 moved both docs; the new paths have both entries, and `protected_deny` and `protected_sandbox` pass | no |
| low | 3 Evidence cells (GOV-004 CI, SEC-002 gitleaks, DEP-001 audit) cite `proposals/0001/.github/workflows/governance.yml` | 272aafe, 0ed31ba, 9b6f40e, plan 0001, PR #4 | not defensible: true when written; nothing updated the cells when the proposal was applied and its folder deleted | yes: a cheap owner edit, and EVID-001 evidence should be checkable |

**ND checks.**

- **`by` text:** all 31 `PASS` controls' enforcers match their `by` text. OBS-001's
  in-memory exporter is in `tests/unittests/conftest.py`.
- **Catalogue drift:** none. The doc catalogue differs from `rules.yaml` only by status
  moves and GOV-007, and proposal 0027 amended both together.
- **Doc drift:** no finding names `project_governance.md`.
- **Known gaps:** five rows in `project_governance.md` are stale. Arming closed them:
  - deny rules vs scripts: the sandbox is active;
  - plan check vs scope: SCOPE-002's hook is active;
  - trailers as instructions: `commit-msg` is active and `core.hooksPath` is set;
  - "all runtime rules are planned": nine runtime controls are active;
  - "the sandbox can't be proven inside the run": the owner confirmed it on 2026-11-11.
- **Unclear:** the doc's `branch_guard.sh` row says a write to `.git/config` can
  repoint `core.hooksPath`. The bootstrapper tracker's first row says the sandbox
  already refuses those writes. The check is read-only, so it didn't test which is
  true.
- The 7 tracker rows still hold.

**`.git/config` probe (reopening, 2026-12-11).** From the Bash sandbox,
`git config --local governance.probe 1` exited 255 with
`error: could not lock config file .git/config: Operation not permitted`, and
`git config --local --get governance.probe` then found nothing. The sandbox refuses
writes to `.git/config`, so the tracker's first row is accurate and stays unchanged.
No owner action on `denyWrite` is needed.

**Rerun (reopening, 2026-12-11)** at `32068a9`, same command. Exit 1; `git status`
was unchanged apart from the report the skill writes.

- 39 active controls: 34 `PASS`, 0 `FAIL`, 5 `CAN'T CHECK`. The three evidence
  `FAIL`s now pass.
- 11 findings, all weakenings the owner accepted in decision 15, each marked
  defensible in the report.
- The Known gaps check read only the tracker. All seven rows hold, and no note names
  `project_governance.md`.
- New: "Files the history doesn't cover" lists `docs/records/governance_activation.md`,
  because this branch's `37a1e63` changed it after `chore/main-backup`'s tip. This is
  expected, and no finding depends on it.
- `docs/execution-plans/governance-check.md` is rewritten from this run.

**Checks (reopening, 2026-12-11, verifier subagent).**
`echo '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh` exited
0 with no output. No `app/` file changed, so no scripted session ran.
`.venv/bin/python -m pytest -p no:cacheprovider tests/governance/test_check_governance.py -q`:
`61 passed in 2.65s`.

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
10. **Decision 1, as built:** a control with no ledger row that the doc made active
    shows `evidence pass`, with no separate note.
11. **`checks.yml` names no steps.** A workflow step's identity is its `name`, or
    failing that its `run` or `uses` text. Every test-based D control also checks
    that `checks.yml` still runs the Stop hook's checks.
12. **Built after the first trial run:**
    - test results are read from whole `PASSED <id>` lines, because parametrized IDs
      hold spaces;
    - history uses `git log --follow -G<text>`, so a renamed file such as the ledger
      keeps its history, and a changed line is found as well as a removed one;
    - the merge behind a commit is the oldest first-parent merge on its ancestry
      path, found without `--first-parent`, which would hide second-parent merges.
13. **The "deny rule lost its last D control since the baseline" check (spec
    requirement 4)** isn't a separate check. Every removal, type change or move to
    `planned` of a D control is already a `rules.yaml` weakening. It is rated
    `critical` when no other D control on a `deny` safety rule passes.
14. **The report file (owner decision, 2026-12-05, after completion).** Each run writes
    `docs/execution-plans/governance-check.md`, replacing the last run's, and git
    keeps the history. This reverses the intent's "terminal report only" and spec
    requirement 13's "never edits files". The spec's requirements 12 and 13 are
    amended to match.
    - **Why `docs/execution-plans/`:** the edit gate exempts it, so the skill can
      write the report in any session. A file in `docs/records/` would be refused
      unless the active plan listed it in `scope_paths`.
    - **What the skill doesn't do:** it doesn't commit the report. The session's
      plan decides that.
15. **The owner's review of the first report (2026-12-08).** It settles the five owner
    actions this plan listed at its first completion:

    | Finding | Decision | Why |
    | --- | --- | --- |
    | EVID-001 S09 sprint review removed (high) | Accept, no change | Intent 0027: there's one owner and no sprints. Both EVID-001 D controls pass |
    | `retention_days` 90 to 30 | Accept, no change | Intent 0027: matches `cleanupPeriodDays` |
    | 4 tools added at `free` | Accept, no change | Owner-applied proposal (plan 202612042114TW); no paths or targets |
    | `claude-haiku-5-5` gets `coding-agent` use | Accept, no change | Plan 0028, spec requirement 19 |
    | 4 settings entries for the old doc paths | Accept, no change | Plan 0020 moved the docs; the new paths have both entries |
    | How to stop the 11 accepted weakenings reporting | Keep the arming baseline; no default `--since` | The owner prefers an unchanged baseline. The report marks each one defensible |
    | 3 stale ledger Evidence cells (low) | Agent edits, owner reviews | The ledger isn't protected. Only the Evidence cell changes, never Result or Owner check |
    | 5 stale "Known gaps" rows | Narrow the skill to the tracker. `project_governance.md` is unchanged | The section is the bootstrap's seed list ("Seed the tracker with these"), so its rows close by design. The live record is the tracker, pruned in plan 202612042227TW |
    | `.git/config`: doc row vs tracker row | Probe, then correct the tracker if it's wrong | The doc row is part of the seed list and isn't edited. Only the tracker claims a current fact |
    | Keep `chore/main-backup` | Keep | `--history` needs it; `main`'s history is squashed |
16. **Why this plan reopens rather than a new one (owner decision, 2026-12-11).** The
    review was first planned as plan 202612082012TW, approved 2026-12-08, on
    `fix/governance-check-findings` stacked on `feature/governance-check`. The
    commit-msg hook (GOV-007) counts plans on `HEAD --not main origin/main`, so it
    refused that plan's first commit: "this commit is for plan '202612082012TW', but
    'fix/governance-check-findings' already has commits for plan '202612042225TW'". The
    governance-check PR can't merge yet. 202612082012TW was never committed; it is
    withdrawn and folded in here, and the work lands in the governance-check PR.

## Owner actions

- Review the ledger diff: only the three Evidence cells should change.
- Push `feature/governance-check` when the reopening completes.
- Keep `chore/main-backup` for as long as `--history` needs it.
