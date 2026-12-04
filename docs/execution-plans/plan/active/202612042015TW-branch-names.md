---
id: '202612042015TW'
rules: [GOV-002, GOV-003, GOV-004, GOV-006, SCOPE-001, SCOPE-002]
scope_paths:
  - docs/execution-plans/**
  - docs/records/governance_activation.md
  - proposals/202612042015TW/**
  - scripts/arm_governance.py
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
- **`docs/records/governance_activation.md`**: three GOV-007 rows. The commit and push
  rows name their tests, with owner check `none`. The CI row says "actionlint, and the
  step ran on this PR", with an open owner check that the owner confirms.
- This plan file, in `active/` and then `completed/`.

## Order of work

Session 1 (governance `f9218716`):

- [ ] Branch `governance/branch-names` from `main` (`e927f61`). Commit the intent and
      spec, then this plan, each with `Plan: 202612042015TW`.
- [ ] Write the proposals. Check each against the live file with `diff`.
- [ ] Add the tests and the `GITHOOKS_DIR` override. Run
      `GITHOOKS_DIR=proposals/202612042015TW/.githooks pytest tests/governance/test_hooks.py`.
      Run `actionlint` on the proposed workflow if it's installed; if not, record that.
- [ ] Run `scripts/check_activation.py proposals/202612042015TW/governance/rules.yaml`
      with the ledger rows in place.
- [ ] Rename the branches in `arm_governance.py`.
- [ ] ruff, mypy, vulture, and the unit and governance tests pass (verifier).
- [ ] Write `## Next session` and commit. Hand over the owner actions, then stop.

Owner, between sessions:

- Copy `proposals/202612042015TW/*` over the live paths, commit with the new governance
  hash, and push `governance/branch-names`. The branch name passes the new pre-push check.
- Open the PR and confirm the "Branch" step ran and passed.

Session 2 (new governance hash):

- [ ] Run the governance tests against the live `.githooks/`. Confirm that a commit on a
      branch named `bad_name` is refused in this repo.
- [ ] Delete `proposals/202612042015TW/`, record the owner's CI confirmation in the
      ledger, and move this plan to `completed/`.

## Assumptions and decisions

- The concerns were settled in the spec: R9 checks both directions, existing branches are
  refused only if committed to or pushed again, the protected-path list is copied with a
  test, and a stale `main` gets a `git fetch` hint.
- This branch, `governance/branch-names`, follows the rule it creates. It ends with
  protected-path changes, so R9 passes at the PR.
- `.claude/hooks/branch_guard.sh` is unchanged; the spec rejected it as the place for this
  check.

## Risks

- A bug in `commit-msg` would block every commit in the repo. The tests run against the
  proposal before the owner applies it, and session 2 checks the live hook.
- The proposed workflow can't be run before the PR. actionlint and the owner's PR check
  are the proof.
