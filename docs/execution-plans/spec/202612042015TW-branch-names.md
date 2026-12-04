# Spec 202612042015TW: branch-names

Intent: [202612042015TW-branch-names](../intent/202612042015TW-branch-names.md)
Status: accepted
Accepted by: Tom Wilkinson, 2026-12-04

<!-- Copy to docs/execution-plans/spec/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts plan mode. -->

## Requirements

Names:

- **R1.** A valid branch name matches
  `^(feature|governance|fix|docs|chore)/[a-z0-9]+(-[a-z0-9]+)*$`. `main` is exempt from
  every check here, because GOV-002 already governs it.

Commit time, for everyone, through `.githooks/commit-msg`:

- **R2.** A commit on a branch whose name fails R1 is refused. The message names the
  branch, the pattern and the fix: `git branch -m <type>/<slug>`.
- **R3.** A commit is refused when its `Plan:` trailer differs from the trailer of any
  commit already on the branch. "Already on the branch" means the non-merge commits
  reachable from `HEAD` and not from `main` or `origin/main` (whichever exist). The
  message names the plan already on the branch.
- **R4.** The first commit on a branch may name any plan that passes the existing GOV-004
  trailer check.
- **R5.** With a detached `HEAD`, as during a rebase or bisect, R2 and R3 are skipped. The
  GOV-004 check still runs.

Push time, through `.githooks/pre-push`:

- **R6.** A push to a remote branch whose name fails R1 is refused. Deletions, tags and
  `main` are skipped. R6 checks the remote ref's name, not the local one, so
  `git push origin HEAD:<name>` is covered.

Pull requests, in a new step of `.github/workflows/governance.yml`:

- **R7.** The step fails when the PR's head branch (`github.head_ref`) fails R1. The step
  passes the name through an `env:` variable and quotes it. It never writes
  `${{ github.head_ref }}` into `run:`, because git allows `$`, `;` and backticks in a
  ref name, and inlining one would run it in the shell.
- **R8.** The step fails when the PR's non-merge commits (`BASE_SHA..HEAD_SHA`) don't all
  carry the same `Plan:` trailer.
- **R9.** The step fails when a `governance/` branch changes no protected path, or another
  type changes one. The protected paths are those listed under AGENTS.md's "Protected
  paths".

The rule:

- **R10.** `governance/rules.yaml` gains a rule `GOV-007`:
  - `applies_to: [build]`, `tier: deny`, `kind: safety`.
  - Rule: a branch needs a name of the form `<type>/<slug>` and commits from one plan
    only.
  - Because: a branch that mixes plans merges as one PR covering work no single plan
    reviewed, and a name that hides a governance change hides it from the review GOV-002
    calls for.
  - Controls (all `D`): `.githooks/commit-msg` at `commit` (R2 to R5),
    `.githooks/pre-push` at `push` (R6), and the governance workflow branch check at `ci`
    (R7 to R9).
  - Each control has a `pass` row in `docs/records/governance_activation.md`, with the
    test that proves it.

Other changes:

- **R11.** `scripts/arm_governance.py` uses names that pass R1: `governance/bootstrap` in
  place of `governance_bootstrap`, and `governance/activate-sandbox` and
  `governance/activate-cost-runtime` for its activation branches.
- **R12.** AGENTS.md's Git section states the convention in two lines, and suggests
  (without requiring) that the slug equal the plan's name.
- **R13.** `tests/governance/test_hooks.py` covers R1 to R6, accepting and refusing at
  least one case each. A test checks that the CI script's protected-path list equals the
  `PROTECTED` paths in `tests/governance/test_settings.py`.

## Design

**One script, three callers.** A new `.githooks/check_branch.sh` holds the pattern, the
plan comparison and the protected-path list. `check_trailers.sh` works the same way.

| Caller | Call | Checks |
|---|---|---|
| `commit-msg` | `check_branch.sh --message <file>` | name of the current branch, and its plan against the commits already on the branch |
| `pre-push` | `check_branch.sh --name <remote branch>`, for each ref pushed | name only |
| CI | `check_branch.sh --pr <head_ref> <BASE_SHA>..<HEAD_SHA>` | name, one plan, and type against protected paths |

`commit-msg` calls `check_trailers.sh` and then `check_branch.sh`, and fails if either
fails, so both report in one go.

**Comparing plans.** The plan comparison reads `Plan:` trailers with
`git interpret-trailers --parse`, as `check_trailers.sh` does. It skips merge commits
(`--no-merges`). Merges from `main` carry main's plans, and a merge commit made on the
branch already passed R3 when it was made.

**Settling the intent's open questions:**

1. **Rule placement:** a new rule, GOV-007, as the intent recommended. GOV-004 stays about
   what a commit records, and GOV-007 covers how commits group.
2. **Tier:** `deny`, enforced at commit and push. The fix is a rename.
3. **Slug equals plan name:** suggested in AGENTS.md (R12) but not enforced.
4. **Types:** the five in R1.
5. **First commit:** checked against the branch's own commits, not the active plan (R4).
   This works for people who have no active plan in a session, and for the intent and spec
   commits made before the plan exists. Those commits share the plan's ID.
6. **Linear's branch format:** out of scope for the repo. See Out of scope.

**Options rejected:**

- **Plan ID in the branch name.** It would let the check compare name and trailer
  directly, but the timestamp is unreadable and long. The trailers already carry the ID,
  so R3 and R8 get the same protection without it.
- **The check in `.claude/hooks/branch_guard.sh`.** It would cover only Claude Code
  sessions, and parsing the branch name out of `git switch -c`, `checkout -b`,
  `git branch` and `worktree add -b` commands is fragile. `commit-msg` covers every
  committer and reads the branch from git itself. An agent sees the refusal in the
  command's output, as it does for the trailer check.
- **Checking at branch creation.** There's no git hook for it, and nothing is recorded
  until the first commit, so commit time is early enough.
- **Comparing to the active plan at commit.** It ties the hook to the session layout, and
  a person committing outside a session has no active plan. The branch's own commits are
  the record that matters.
- **A Linear key required in the name.** The plan and the trailers are the evidence. A
  Linear issue would be a second, external record, and chores would need one for no gain.

## Out of scope

- Renaming existing branches. They are checked only if someone commits to or pushes them
  again, and are renamed then.
- Linear's branch name setting. The owner can change the workspace setting to
  `<type>/{issue-identifier}-{issue-title}` so a copied name passes, but this isn't a repo
  change.
- Making CI blocking. The governance workflow stays advisory on private GitHub Free.
- Folding the workflow's "Changed protected paths" list into `check_branch.sh`.

## Policies checked

- `spec-security` report:
  - SEC-002: as first drafted, R7 passed `github.head_ref`, a value the PR author
    controls, into the workflow. Inlining it in `run:` would run a crafted branch name as
    shell with the job's `GITHUB_TOKEN` (`contents: read`). Fix: pass it through `env:`
    and quote it. R7 now requires this. No other credential is involved: the hooks and
    the step read only git data.
  - DEP-001: no finding. The design uses bash, git and the existing workflow's Python
    environment. It adds no library, tool, action or service.
  - Not touched: SEC-001, DATA-001, TOOL-001, FS-001, SBX-001.
- `governance/rules.yaml`:
  - **GOV-002:** every enforcing file is a protected path: `governance/rules.yaml`,
    `.githooks/` and `.github/workflows/governance.yml`, plus `AGENTS.md`. The agent
    writes them to `proposals/202612042015TW/`, and the owner applies them.
    `scripts/arm_governance.py`, the tests and the ledger aren't protected, and the agent
    changes them directly.
  - **GOV-003:** GOV-007 has a because, a tier, a kind and `D` controls, as `deny` needs.
    `tests/governance/test_rules.py` checks this.
  - **GOV-004 and EVID-001:** unchanged. `commit-msg` still runs the trailer check first.
    R3 and R8 add a check on top that the trailers agree.
  - **GOV-006:** the owner applying `governance/rules.yaml` changes the hash. The plan
    writes a `## Next session` section and commits it before the hand-over.
  - **SCOPE-001 and SCOPE-002:** the plan's `scope_paths` cover `proposals/202612042015TW/`,
    `scripts/arm_governance.py`, `tests/governance/`, `docs/records/governance_activation.md`
    and its own plan file.
  - **Activation:** each new control lands `active` with a `pass` row naming its test, so
    `scripts/check_activation.py --since` passes.
- `docs/records/security.md`: no data, secrets or access change. The scripts read branch
  names, commit messages and changed file names, all of which are already in the repo.
- `app/AGENTS.md`: not applicable; `app/` doesn't change.

## Concerns

The owner settled each concern on 2026-12-04 by taking the recommendation.

1. **Protected changes in a non-governance branch.** Plan 0028 was feature work that also
   applied a proposal to `.claude/hooks/`. Under R9, such a branch must be `governance/`,
   and a plan that learns partway through that it needs a protected change renames its
   branch. After a push, that means a new remote branch and a new PR. **Decision:** R9
   checks both directions. CI checks the PR at its final state, by which point the owner
   has applied the proposal, so a `governance/` branch in its proposal-only phase isn't
   refused early.
2. **Existing branches.** The hooks can't tell an old branch from a new one, so committing
   to or pushing an old branch after this lands is refused until it's renamed.
   **Decision:** accepted, as Out of scope says. `thomasmarkwilkinson/plan-ids`, which this
   change depends on, is already merged (PR #13).
3. **The protected-path list in another place.** It lives in AGENTS.md, the settings deny
   rules and the workflow's "Changed protected paths" step, and `check_branch.sh` adds
   another copy. **Decision:** accepted. R13's test keeps the new copy in line with
   `test_settings.py`.
4. **Stale `main`.** R3 excludes commits reachable from `main` or `origin/main`. If both
   are behind a `main` that was merged into the branch, main's newer commits look like
   branch commits, and R3 refuses a valid commit. **Decision:** accepted. The refusal
   message tells the committer to run `git fetch`.
