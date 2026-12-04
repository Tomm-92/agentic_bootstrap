---
id: '202612042015TW'
rules: [GOV-002, GOV-003, GOV-004, GOV-006, SCOPE-001, SCOPE-002]
scope_paths:
  - docs/execution-plans/**
  - docs/records/governance_activation.md
  - proposals/202612042015TW/**
  - README.md
  - scripts/agent_evals.py
  - scripts/arm_governance.py
  - tests/governance/test_agent_evals.py
  - tests/governance/test_hooks.py
---

# Plan 202612042015TW: branch-names

## Goal

Intent: [202612042015TW-branch-names](../../intent/202612042015TW-branch-names.md)
Spec: [202612042015TW-branch-names](../../spec/202612042015TW-branch-names.md)

Every new branch is named `<type>/<slug>` and carries commits from one plan only. A new
rule, GOV-007, is enforced by `.githooks/commit-msg`, `.githooks/pre-push` and a
governance workflow step. All of them call one new script, `.githooks/check_branch.sh`.
The enforcing files are protected, so the agent writes them to
`proposals/202612042015TW/` and the owner applies them. That takes two sessions, because
applying `governance/rules.yaml` changes the hash (GOV-006).

## Files that change

Written by the agent, as proposals under `proposals/202612042015TW/`, at the same relative
paths:

- **`.githooks/check_branch.sh`** (new). It holds the name pattern
  `^(feature|governance|fix|docs|chore)/[a-z0-9]+(-[a-z0-9]+)*$` and the protected-path
  list from AGENTS.md. It has three modes:
  - `--message <file>`: the current branch's name, and its plan against the existing
    branch commits (R2–R5). It uses `git rev-list --no-merges HEAD --not main origin/main`,
    counting only the refs that exist, and reads trailers with
    `git interpret-trailers --parse`, as `check_trailers.sh` does. It skips `main` and a
    detached `HEAD`. A plan mismatch tells the committer to `git fetch` if they think
    `main` is stale.
  - `--name <ref>`: the name only, for `refs/heads/*` other than `main`. Other refs and
    deletions are skipped (R6).
  - `--pr <head_ref> <range>`: the name, one plan across the non-merge commits, and the
    type against protected paths in `git diff --name-only <base>...<head>` (R7–R9).
- **`.githooks/commit-msg`**: run `check_trailers.sh`, then `check_branch.sh --message`,
  and fail if either fails, so both report.
- **`.githooks/pre-push`**: also call `check_branch.sh --name "$remote_ref"` for each ref
  pushed. It reads the remote ref field, which is now discarded as `_`.
- **`.github/workflows/governance.yml`**: a new "Branch" step, on `pull_request` only. It
  passes `HEAD_REF: ${{ github.head_ref }}` through `env:` and never inlines it (R7,
  SEC-002). It tees to `governance-report/branch.txt`, like the other steps.
- **`governance/rules.yaml`**: GOV-007 after GOV-006, as in spec R10, with three `D`
  controls (`commit`, `push`, `ci`), all `active`.
- **`AGENTS.md`**: two lines in the Git section giving the convention, and suggesting the
  slug match the plan's name (R12).

Changed directly by the agent:

- **`tests/governance/test_hooks.py`** (R13):
  - Add a `GITHOOKS_DIR` env override, like `HOOKS_DIR`, so the tests can run against the
    proposal before it's applied.
  - Add tests for each mode, accepting and refusing at least one case each:
    - a bad name;
    - `main` and detached `HEAD` skipped;
    - a first commit with any plan;
    - a second plan refused;
    - merges from `main` ignored;
    - pre-push on a bad `refs/heads/` name and on deletions and tags;
    - `--pr` with mixed plans;
    - `--pr` with a `governance/` branch with no protected change, and a `feature/`
      branch with one.
  - Add a test that writes one file under each path in `test_settings.PROTECTED` and
    checks that `--pr` refuses it on a `feature/` branch. This keeps the list in line.
  - The existing tests stay unchanged: they commit on `main`, and pre-push uses
    `refs/b`, so both are skipped.
- **`scripts/arm_governance.py`**: the branch names become `governance/bootstrap`,
  `governance/activate-sandbox` and `governance/activate-cost-runtime` (R11). Any test or
  doc that names the old ones changes too.
- **`scripts/agent_evals.py`** (added in session 2): each eval clone checks out
  `chore/eval-<task id>`, not `eval/<task id>`, and its `main` points at the source
  HEAD, so the branch holds only the setup commit and the agent's commits.
  `tests/governance/test_agent_evals.py` changes to match.
- **`docs/records/governance_activation.md`**: three GOV-007 rows. The commit and push
  rows name their tests, with owner check `none`. The CI row says "actionlint, and the
  step ran on this PR", with an open owner check that the owner confirms.
- This plan file, in `active/` and then `completed/`.

## Order of work

Session 1 (governance `f9218716`):

- [x] Branch `governance/branch-names` from `main` (`e927f61`). Commit the intent and
      spec, then this plan, each with `Plan: 202612042015TW`.
- [x] Write the proposals. Check each against the live file with `diff`: each differs
      only as intended. `shellcheck` is clean on the proposed `.githooks/`, and
      `actionlint` is clean on the proposed workflow.
- [x] Tests. The GOV-007 tests are in `tests/governance/test_hooks.py`, each marked
      `needs_check_branch` (see Decisions). Running them with
      `GITHOOKS_DIR=proposals/202612042015TW/.githooks`, they all run; against the live
      hooks they skip. The counts are under the verifier step.
- [x] `scripts/check_activation.py proposals/202612042015TW/governance/rules.yaml`: the
      commit and push controls pass. The CI control fails only on its open owner check,
      as intended, until the owner confirms the step ran.
- [x] Rename the branches in `arm_governance.py`. `ruff format` wrapped one line, and
      the embedded copy in the `project_governance.md` proposal matches.
- [x] ruff, mypy, vulture, and the unit and governance tests pass (verifier). The Stop
      hook's checks exited 0 with no output. `pytest -q tests/`: `486 passed, 41 skipped,
      1 deselected`. The 41 skips are the GOV-007 cases, and the deselected test is the
      integration test. With `GITHOOKS_DIR=proposals/202612042015TW/.githooks`,
      `pytest tests/governance/`: `465 passed`.
- [x] Write `## Next session` and commit. Hand over the owner actions, then stop.

## Next session

**Where it stands.** Session 1 is done. Everything is committed on
`governance/branch-names`, and nothing has been pushed. `proposals/202612042015TW/`
holds:

| Path | Status |
|---|---|
| `.githooks/check_branch.sh` | new |
| `.githooks/commit-msg` | changed |
| `.githooks/pre-push` | changed |
| `.githooks/check_trailers.sh` | unchanged; copied so the folder runs as a whole under test |
| `.github/workflows/governance.yml` | new "Branch" step |
| `governance/rules.yaml` | GOV-007 |
| `AGENTS.md` | two Git lines |
| `docs/bootstrap-implementation/project_governance.md` | branch renames in its embedded `arm_governance.py` |

**The owner applies:**

1. Copy every file in `proposals/202612042015TW/` over its live path, for example
   `cp -Rp proposals/202612042015TW/. .`. Check that `.githooks/check_branch.sh` is
   still executable. Commit with the trailers
   `Governance: f9218716c813345fbd75a099f0f2c2d05ce99b0e` and `Plan: 202612042015TW`.
   The trailer records the parent's hash, so this commit carries the current one, not
   the hash it creates. The new commit-msg runs on this same commit: the branch name
   and its single plan already pass.
2. Push `governance/branch-names` and open the PR. The new pre-push check runs on its
   own branch name.
3. Once the PR's "Branch" step has run and passed, rewrite the GOV-007 CI row's owner
   check in `docs/records/governance_activation.md` to start with `Confirmed`. Until
   then, the "Activation check" step fails on that row, by design.

**Session 2** (governance `2acdfd6e`):

- [x] `pytest tests/governance/test_hooks.py` ran the GOV-007 cases against the live
      `.githooks/`: `196 passed`, no skips. The `needs_check_branch` marker is removed
      (52fff3d).
- [x] On `bad_name`, an empty commit with valid trailers was refused:
      `GOV-007: branch 'bad_name' needs a name matching ...`. The branch is deleted.
- [x] Fixed `scripts/agent_evals.py` for GOV-007 (6f02f94 scope, b722de4 fix, 2da3107
      tests; see Decisions, session 2).
- [x] Deleted `proposals/202612042015TW/` after checking that each file matched its live
      path. The CI ledger row now cites the live workflow. Checks pass (see Proof).
      Plan moved to `completed/`.

**Session 2, reopened** (governance `2acdfd6e`, approved by the owner):

- [x] README: a **Branches.** paragraph in "Development process", a GOV-007 row in the
      "Coding agents" table, and `governance-agent-purpose` → `governance/agent-purpose`
      in steps 4 and 5.
- [x] Propose `docs/bootstrap-implementation/agent_governance.md` with the same rename
      (three lines). Spec 0021 and completed plans 0023 and 0024 keep the old name, as
      history.
- [x] Run the checks, update Proof and Owner actions, and move this plan to
      `completed/`.
- [x] Reopened again, approved by the owner: in the same proposal, make the closing
      paragraph of "After the run" say a later plan, such as an amendment `A02a`, goes on
      its own `<type>/<slug>` branch from `main`. `governance/agent-purpose` already
      carries A00, so GOV-007 would refuse it there.

## Assumptions and decisions

- The concerns were settled in the spec: R9 checks both directions, existing branches are
  refused only if committed to or pushed again, the protected-path list is copied with a
  test, and a stale `main` gets a `git fetch` hint.
- This branch, `governance/branch-names`, follows the rule it creates. It ends with
  protected-path changes, so R9 passes at the PR.
- `.claude/hooks/branch_guard.sh` is unchanged; the spec rejected it as the place for this
  check.
- **Added in session 1:** `docs/bootstrap-implementation/project_governance.md` embeds
  `arm_governance.py` and names `governance_bootstrap` in its Stage 1 steps. It's
  protected, so its renames are a proposal too, keeping the doc and script in step.
- **Added in session 1:** the new tests fail against the live hooks, so as plain tests
  they would leave the branch's checks red until the owner applies the hooks. Two
  alternatives failed. A test file under `proposals/` is linted by the Stop hook as
  non-test code. A separate test file importing `test_hooks.py` can't be resolved by
  mypy, and `mypy.ini` is protected. So the tests are in `test_hooks.py`, each marked
  `needs_check_branch`: a skip that applies only while the hooks directory under test
  has no `check_branch.sh`. Session 2 removes it.
- **Added in session 1:** spec R13's list check reads AGENTS.md's "Protected paths"
  section, not `test_settings.PROTECTED`. That was another sibling-module import mypy
  rejects, and AGENTS.md is the source the script's list copies.
- **Added in session 1:** the test that commits every protected path force-adds, because
  a user's global git ignore can list `.claude/settings.local.json`. This one did.
- **Added in session 1:** the ledger's CI row has an open owner check until the step has
  run on the PR. The commit and push rows are proven by tests and need none.

- **Added in session 2, approved by the owner:** with the hooks live, three tests in
  `test_agent_evals.py` failed. `make_clone` checked out `eval/<task id>`, which GOV-007
  refuses, and linked the live hooks. The clone's `main` was the source's `main`, so on
  a feature branch the one-plan check counted the source branch's own commits and
  refused an agent's commit under the fixture plan. Session 1 missed this because those
  tests use the live `.githooks/`. The owner widened the scope to fix it here: the
  branch is `chore/eval-<task id>` (every task id fits the slug), and `update-ref` points
  the clone's `main` at the source HEAD, which works whether or not `main` is checked out.
- **Added in session 2, reopened:** once the PR was green, the owner found that the
  README doesn't state the branch convention. The agent governance run also creates
  `governance-agent-purpose`, which GOV-007 refuses, so its first commit would fail.
  Both gaps belong to R11 and R12 of this plan. GOV-007 also refuses a second plan on
  this branch, so the owner approved reopening this plan instead. `agent_governance.md`
  is outside `governance/`, so the hash and the session are unchanged (GOV-006).

## Risks

- A bug in `commit-msg` would block every commit in the repo. The tests run against the
  proposal before the owner applies it, and session 2 checks the live hook.
- The proposed workflow can't be run before the PR. actionlint and the owner's PR check
  are the proof.

## Proof

- Live hooks: `pytest tests/governance/test_hooks.py`: `196 passed`.
- Live commit-msg on `bad_name`: exit 1 with the GOV-007 name message.
- `.claude/hooks/checks_on_stop.sh` (ruff, ruff format, vulture, mypy, unit and
  governance tests): exit 0, no output. `pytest -q tests/`: `530 passed, 1 deselected`
  (the integration test).
- `scripts/check_activation.py governance/rules.yaml`: `The proposal passes.` CI runs it
  `--since` main's rules, where GOV-007 is new, so its "Activation check" step fails on
  the CI row until the owner confirms it.
- Reopened: `diff` of the proposal against the live `agent_governance.md` shows only
  lines 48, 73, 120 and the "After the run" closing paragraph (593 to 596).
  `checks_on_stop.sh`: exit 0. Over
  `$(git merge-base main HEAD)..HEAD`, `check_branch.sh --pr governance/branch-names`,
  `check_scope.py`, `check_chain.py` and `check_trailers.sh` each exit 0.

## Owner actions

Done: the PR is open, and the GOV-007 CI row is confirmed (a05a00c).

1. Review `proposals/202612042015TW/`, then apply it: copy
   `docs/bootstrap-implementation/agent_governance.md` into place, delete
   `proposals/202612042015TW/`, and commit with the trailers
   `Governance: 2acdfd6e4d6e39847598e4f49dc43e4752aa08f3` and `Plan: 202612042015TW`.
2. Push the branch. The PR's checks run again.
