---
id: '202612240818TW'
rules: [GOV-002, GOV-003, GOV-004, GOV-007, SCOPE-001, SCOPE-002, EVID-001, DATA-001, SEC-001, SEC-002, COST-001]
scope_paths:
  - proposals/202612240818TW/**
  - docs/execution-plans/**
  - .claude/agents/reviewer.md
  - scripts/check_proposal.sh
  - scripts/archive_build.py
  - scripts/telemetry_fields.txt
  - scripts/build_session.sh
  - scripts/build_report.py
  - scripts/check_activation.py
  - scripts/check_governance.py
  - tests/governance/*
  - README.md
  - observability/README.md
  - docs/bootstrapper_tech_debt_tracker.md
---

# Plan 202612240818TW: agent-builder-fixes

## Goal

Intent: [202612240818TW-agent-builder-fixes](../../intent/202612240818TW-agent-builder-fixes.md)
Spec: [202612240818TW-agent-builder-fixes](../../spec/202612240818TW-agent-builder-fixes.md)

**Context.** The first agent-builder run ended with an agent and a final proposal reported as
finished. Neither was: six bugs had passed every check, and the proposal failed a test once
applied. The run's records had to be archived by hand.

This is **plan 1 of the spec's two**: requirements 1 to 21, and 36 to 38 for its own work. After
it, each build step is reviewed, a proposal is tested as applied, and one command archives a
build. The session limits (22 to 35) follow in their own plan, on `governance/session-limits`.

It makes no paid call, and doesn't change `governance/`. So the owner's apply doesn't block the
session.

## Files that change

**In `proposals/202612240818TW/`** (protected):

- `.githooks/check_trailers.sh`: in range mode, find the plan with `git ls-tree` on the commit,
  as `_plan_globs` in `scripts/check_scope.py` does. `--message` still reads the working tree.
- `.claude/skills/agent-builder/`:
  - `SKILL.md`: the reviews, `check_proposal.sh`, the file search, the archive steps and the
    evals secret. It stays within 300 lines.
  - `step.md`: how to reproduce a finding, then fix it (60 lines at most).
  - `review.md`: new, what the reviewer reads and reports (60 lines at most).
  - `profiles.md`: new, "Example profiles" moved out of `SKILL.md`.
- `docs/bootstrap-implementation/agent_governance.md`: `A02.4`, `A03.3`, `A03.4`, `A03.5`,
  `A04.3` and `A05.4` (380 lines at most).

**In place:**

- `.claude/agents/reviewer.md`: `tools: Read, Grep, Glob`, `maxTurns: 20`, `model: inherit`.
- `scripts/check_activation.py`: `with_open_bugs(ledger, tests)` turns a rule's ledger results
  into a failure while a test is marked `xfail` with that rule ID. `scripts/check_governance.py`
  applies it in `evidence()`, so `proven()` needs no new parameter.
- `scripts/check_proposal.sh`: new.
- `scripts/build_report.py`: exports the raw data, then builds the report from the exported
  files.
- `scripts/archive_build.py`, `scripts/telemetry_fields.txt`: new.
- `scripts/build_session.sh`: names each exported run that has no record on `main`.
- `README.md` (sections 5 and 6), `observability/README.md`, `docs/execution-plans/templates/plan.md`.
- `docs/bootstrapper_tech_debt_tracker.md`: nine rows removed.
- `tests/governance/`: `test_check_proposal.py` and `test_archive_build.py` are new.
  `test_hooks.py`, `test_agent_builder.py`, `test_build_report.py`, `test_build_session.py`,
  `test_check_activation.py` and `test_check_governance.py` gain cases.

**To reuse:** `test_hooks.py`'s `Repo` class and `GITHOOKS_DIR`, `test_agent_builder.py`'s
`AGENT_BUILDER_ROOT`, `test_build_session.py`'s stubs, `build_report._cost` and `_jsonl`, and the
archived run in `docs/records/builds/run-202612231656/` as test data.

## Order of work

Each item is one commit or more, with the `Governance:` and `Plan:` trailers.

- [x] **Write this plan** to `plan/active/` and commit it.
- [x] **Finding 1.** Commit a test that pushes a commit whose plan isn't in the working tree,
      as a strict `xfail`. Then propose the fix. Also test that a commit whose plan is missing
      from its own files is still refused.
- [x] **Open bugs block activation** (6). Add `with_open_bugs` and its tests: one rule ID, several,
      and a reason with none.
- [x] **`check_proposal.sh`** (7, 8):
  - Refuse uncommitted changes. Clone to a temporary folder, link `.venv`, and point the
    clone's `main` at this repo's.
  - Apply the proposal, delete its folder and commit.
  - Run the Stop hook's checks and `check_governance --since main` at the same time, then
    `check_activation.py --since` against `main`'s rules.
  - Fail on any finding that isn't `[weakened]`, other than the clone's `core.hooksPath`.
    Print each weakening.
  - Test it on small temporary repos with stub checks, so the suite stays quick.
- [x] **Export at exit** (15). First, in its own commit, change `test_fetch_stops_at_lokis_limit`:
      the spec changes that behaviour. Then:
  - Write `loki-<run>-<yyyymmdd>-<hh>.json.gz` for each hour that has events. Split an hour
    at the limit in half, down to one second.
  - Write the Prometheus samples, and the rows of the three `.jsonl` files that belong to the
    run, matched on the run label or on its events' session IDs.
  - Write `report.md` beside them, in `output/build-telemetry/<run>/`.
- [x] **`archive_build.py`** (16 to 19), run as `.venv/bin/python -m scripts.archive_build`:
  - Run it on the agent's branch, with a clean tree. The branch name gives the documents and
    the plan ID.
  - Check everything before the commit. gitleaks needs `--max-archive-depth 1` to look inside
    `.gz` files.
  - Commit in a temporary worktree from `main`, with the hooks on. If anything fails, remove
    the worktree and the new branch.
  - Create `telemetry_fields.txt` from the fields of the two archived runs, less the identity
    fields. An unknown field stops the archive and is named.
  - Test each stop condition, and that the new branch passes the trailer, branch, scope and
    chain checks.
- [x] **The launcher's reminder** (20), at start and exit, with its tests.
- [x] **`reviewer.md`,** with a test that its tools are exactly the three read-only ones.
- [x] **The requirements proposal** (11, 12, 14), then **the skill proposal** (1 to 5, 9, 10, 13,
      14, 18). Tests cover the size limits, citations, the four requirements and the secret's name.
- [x] **The pages:** `README.md`, `observability/README.md` and the plan template. Then remove the
      nine tracker rows.
- [x] **Run `check_proposal.sh 202612240818TW`** and the `verifier`. Paste both outputs in Proof.
- [x] **Stop for the owner's review and apply** (Owner actions 1 and 2).
- [x] **After the apply:** remove the temporary markers in one commit that changes no
      assertion. Run the checks on the live files.
- [x] ruff, mypy, vulture, and the unit and governance tests pass.
- [x] Move this plan to `completed/`.

## Risks

- **The archive publishes something private.** Git history keeps it for good. The field list,
  the content checks and gitleaks all run before the commit, and nothing is pushed.
- **A Claude Code upgrade adds telemetry fields,** and the archive stops until they are reviewed
  and added to the list. That is deliberate. The raw data stays in `output/`.
- **`archive_build.py` leaves a branch or worktree behind** after a failure. Tests cover a failure
  before and after the worktree exists.
- **The skill's new steps don't work in a real build.** Only the next paid agent build tests them.
  Free tests cover the scripts and the files' structure, not how the orchestrator follows them.
- **`SKILL.md` outgrows its limit.** Moving the profiles frees about 40 lines. If that isn't
  enough, wording is cut, not the limit raised.

## Proof

Before the apply, on 2026-12-24, at commit `f466768`:

- **The proposal, tested as applied.** `scripts/check_proposal.sh 202612240818TW`:

  ```text
  Weakenings since main, for the owner to accept:
  none
  exit 0
  ```

  `test_check_proposal.py` shows it exits non-zero on a proposal that breaks a check.
- **The full checks,** from the `verifier`: "All checks passed", exit 0 with no output. The
  tests that need the proposal are skipped on the live files, and run in the clone above.
- **Finding 1.** `.githooks/check_trailers.sh main..build/run-202612231656` refuses all 23
  commits. The proposed copy passes them, with exit 0.
- **The archive.** `test_archive_build.py` archives the first run's telemetry in a temporary
  repo. Its README says $26.05 over 312 requests, as the record does. The new branch passes the
  trailer, branch, scope and chain checks.
- **This branch.** The trailer, scope and chain checks pass on `main..HEAD`. `check_branch.sh
  --pr` fails until the apply, because a `governance/` branch must change a protected path.
- **Not tested:** the export against the live telemetry stack (Owner action 4),
  `archive_build.py` in the owner's terminal with the real gitleaks, and the skill's new steps
  in a real build.

After the apply (`efe15bf`), on the live files, at commit `b7c1572`:

- The six applied files are identical to the reviewed proposal.
- `checks_on_stop.sh` with `force`: exit 0, no output. No test is skipped or marked for the
  proposal any more.
- `check_governance --since main`: exit 0. `check_activation.py --since` main's rules: "The
  proposal passes."
- The trailer, branch, scope and chain checks pass on `main..HEAD`.
- The live `check_trailers.sh main..build/run-202612231656` now exits 0.

## Decisions

1. **Tests stay in `tests/`, not in the proposal, which departs from the spec's Design.** ruff's
   test exemptions match only `tests/**`, so a test file under `proposals/` fails the checks
   (tried on 2026-12-24). Changing that needs `ruff.toml`. Instead, a test that needs a protected
   change is skipped, or for finding 1 marked `xfail`, only while the live file lacks it. It runs
   in `check_proposal.sh`'s clone, and the markers go after the apply. Plan 202612230851TW did
   the same.
2. **`check_chain.py` still needs an exact `Status: accepted` line.** Ignoring trailing spaces was
   offered on 2026-12-24 and not taken up, so it isn't in scope.
3. **The report is built from the exported files, not a second Loki query.** So a relaunch can't
   produce a report that disagrees with the archive.

4. **The final report points to the reviews' cost instead of stating it.** The session can't
   read Loki, and the report is written only after it exits. So the skill's last lines tell
   the owner to add up the `reviewer` rows in `output/build-telemetry/<run>/report.md`.
5. **The agent's plan moves to `completed/` after the proposal's review, not in `A05`.** With
   no active plan, the edit gate would refuse the review's fixes.
6. **The requirements and skill proposals were written with the file tool.** On 2026-12-24 auto
   mode refused a shell command that read the live page and wrote the copy. The owner then
   approved writing the copies. The shell command was refused again, and the file tool wasn't.
   Only `proposals/202612240818TW/` was written.

## Owner actions

1. Review `proposals/202612240818TW/`, then apply it:

   ```bash
   cp -R proposals/202612240818TW/. . && rm -rf proposals/202612240818TW
   git add -A && git commit -m "Apply proposal 202612240818TW: agent-builder fixes" \
     -m "Governance: $(git rev-parse HEAD:governance)
   Plan: 202612240818TW"
   ```

2. Tell the session it's applied, so it can remove the temporary markers and finish.
3. Push the branch, open a pull request and merge it. Plan 2 starts from `main` after that.
4. Optional: with the telemetry stack up, start and exit a measured session, to see the export on
   real data. It is an ordinary Claude session, so it uses your plan or credits.
