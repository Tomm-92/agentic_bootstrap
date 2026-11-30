---
id: '0028'
rules: [COST-001, DEP-001, SEC-001, SEC-002, GOV-002, GOV-004, GOV-006, SCOPE-001, SCOPE-002, EVID-001, MODEL-001]
scope_paths:
  - evals/**
  - scripts/agent_evals.py
  - scripts/ci_triage.py
  - tests/governance/**
  - proposals/0028/**
  - README.md
  - REVIEW.md
  - docs/bootstrapper_tech_debt_tracker.md
  - .github/workflows/agent-evals.yml
  - .github/workflows/ci-triage.yml
  - governance/thresholds.yaml
  - governance/allowlists/models.yaml
  - .claude/hooks/branch_guard.sh
  - .claude/settings.json
---

# Plan 0028: coding-agent evals and CI failure triage

<!-- Written to docs/execution-plans/plan/active/<ID>-<name>.md when the owner approves it
in plan mode. Moved to docs/execution-plans/plan/completed/ when done. -->

## Goal

Intent: [0028-coding-agent-evals](../../intent/0028-coding-agent-evals.md)
Spec: [0028-coding-agent-evals](../../spec/0028-coding-agent-evals.md)

Linear TMW-17, stage 4 plus play 12. This plan builds spec 0028's 32 requirements:
- about 25 eval tasks in `evals/`;
- a runner that runs them in throwaway clones with the repo's hooks and sandbox on;
- a read-only CI failure triage;
- two opt-in or opt-out workflows, a dedicated CI key with a spend limit, local
  paid-run guards, and a tech-debt row for the switches.

The spec approves a budget of $20 a month. Each paid step in this plan still needs
the owner's approval before it runs.

## Files that change

- `evals/<id>.json`, about 25 files: the tasks (spec requirements 1 to 4).
- `scripts/agent_evals.py` (new): requirements 5 to 12.
  - It follows `scripts/check_scope.py`'s shape: `_git`, plain functions, and a
    `__main__` over `sys.argv`.
  - Each check kind is a function that returns a list of problems.
  - The `trailers` check shells out to the clone's `.githooks/check_trailers.sh
    <start>..HEAD`, so trailers aren't checked by a second implementation.
  - Its values come from `governance/thresholds.yaml` and, by use `coding-agent`, from
    `governance/allowlists/models.yaml`, as `scripts/ai_review.py` reads the reviewer
    model.
- `scripts/ci_triage.py` (new): requirements 22 and 23. It collects the failed-step log
  tail and the diff, runs `claude -p` with no project settings and read-only tools, and
  prints `triage.md`.
- `tests/governance/test_agent_evals.py` and `test_ci_triage.py` (new): requirement 26.
  - A fake `claude` script on `PATH` prints canned `stream-json` and can edit or commit
    in the clone.
  - The tests build throwaway git repos, as `test_check_scope.py` and `test_hooks.py`
    do.
  - The task-file test loads every file in `evals/`.
- `proposals/0028/`, written with the Write tool and checked with `diff` against each
  real path:
  - `.github/workflows/agent-evals.yml`: requirements 13 to 17 and 32;
  - `.github/workflows/ci-triage.yml`: requirements 20, 21, 24 and 32;
  - `governance/thresholds.yaml`: the three `agent_evals_*` keys (requirement 18);
  - `governance/allowlists/models.yaml`: adds the use `coding-agent` to
    `claude-haiku-5-5` (requirement 19);
  - `.claude/hooks/branch_guard.sh` and `.claude/settings.json`: the paid patterns and
    `ask` rules (requirement 25).
- After the owner applies the proposals, in a new session:
  - `tests/governance/test_hooks.py` and `test_settings.py`: requirement 27;
  - `README.md`, `REVIEW.md`, `docs/execution-plans/handover.md` and
    `docs/bootstrapper_tech_debt_tracker.md`: requirements 28 and 29.

## Order of work

Session 1 (this one; governance hash `11618992`):
- [ ] Copy this plan to `docs/execution-plans/plan/active/0028-coding-agent-evals.md`
      and commit it.
- [ ] Runner and check functions, with fake-`claude` tests (TDD).
- [ ] Tasks in `evals/`, and the task-file test.
- [ ] Triage script and its tests.
- [ ] Proposals. Test the proposed hook with `HOOKS_DIR=proposals/0028/.claude/hooks
      .venv/bin/pytest tests/governance/test_hooks.py -k "not guard"`, plus the new guard
      cases in a throwaway file under `proposals/0028/`, deleted before committing.
- [ ] Checks pass, through the `verifier` subagent, with the output pasted below.
- [ ] Hand over the owner actions, then stop. Applying the `governance/` proposal
      changes the governance hash, so GOV-006 needs a new session.

Paid, owner-run, each approved separately (COST-001):
- [ ] The owner runs, from their own terminal in manual mode:
      `.venv/bin/python scripts/agent_evals.py run <one or two task ids>`. It can't
      run inside a Claude Code session, because the nested sandbox fails there (intent
      calibration). The owner pastes `summary.md` here. Expected cost is under $0.50.

Session 2 (after the owner applies the proposals and adds the secret):
- [ ] Hook and settings tests (requirement 27).
- [ ] README, `REVIEW.md`, handover and tracker (requirements 28 and 29).
- [ ] The owner dispatches `agent-evals` once, approved separately. Record the
      sandbox result (spec concern 2), the pass rate, the per-task counts and the real
      cost per task (concern 5). If the floor or caps need tuning, propose it.
- [ ] Checks pass; run `scripts/check_chain.py main..HEAD`.
- [ ] Move this plan to `completed/`, staging its last edits first. Comment on TMW-17,
      and move it to Done.

## Risks

- **The sandbox fails on GitHub's runners** (spec concern 2). Every session fails
  closed, and the first dispatch shows it.
- **Tasks are too strict or too loose for Haiku.** The first dispatch's per-task
  counts show which, and the fix is to adjust the task, not to lower the floor.
- **The fake `claude` drifts from the real `stream-json` format.** The owner's local
  run and the first dispatch check the parser against real output.
- **The guard's new patterns match too much,** as `eval_pass_rate` did. Requirement
  27's test covers the floor key name.

## Proof

Filled in during the build. It will hold the checks' output, the owner's local run
summary and the first dispatch's `summary.md`.

## Decisions

- Two sessions, because the `governance/` proposal changes the governance hash
  (GOV-006).
- The `trailers` check reuses `.githooks/check_trailers.sh` rather than parsing
  trailers again.
- `.venv` in each clone is a symlink to the workspace's `.venv`, as in the calibration.

## Owner actions

1. Review and apply `proposals/0028/` in one commit that also deletes it.
2. Create a dedicated Anthropic workspace with a $20 monthly spend limit. Create a key
   in it, and add it as the repo secret `AGENT_CI_ANTHROPIC_API_KEY` (requirement 32).
   Record here that it's done.
3. Approve and run the local test, then the first dispatch.
4. Start a new session for session 2.
