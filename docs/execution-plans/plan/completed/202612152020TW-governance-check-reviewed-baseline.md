---
id: '202612152020TW'
rules: [SCOPE-001, SCOPE-002, GOV-002, GOV-004, GOV-005, GOV-006, GOV-007, DATA-001, SEC-001, COST-001]
scope_paths:
  - proposals/202612152020TW/**
  - scripts/check_governance.py
  - tests/governance/test_check_governance.py
  - docs/records/security.md
  - README.md
---

# Plan 202612152020TW: governance-check-reviewed-baseline

## Goal

Intent: [202612152020TW-governance-check-reviewed-baseline](../../intent/202612152020TW-governance-check-reviewed-baseline.md)
Spec: [202612152020TW-governance-check-reviewed-baseline](../../spec/202612152020TW-governance-check-reviewed-baseline.md)

**Context.** The governance check compares against the arming commit `286c30a`, so every
run reports 14 findings again. The owner has already accepted all of them: 11 in decision
15 of plan 202612042225TW, on 2026-12-08, and the 3 `deployed_sinks` entries on
2026-12-15. The 3 were accepted on one condition: `docs/records/security.md` must cover
them before the first deployment.

**What this plan delivers:**
- an owner-only record of reviewed baselines, in `governance/reviewed_baseline.yaml`;
- the script's default baseline taken from the last review in that record;
- squash merges named as pull requests in a finding's history;
- the owner's condition added to `security.md` as unchecked items.

**Result:** a plain run of the check on `main` reports no weakening findings, while any
new weakening is still reported. Branch: `governance/governance-check-reviewed-baseline`,
from `main`. Every docs path under `docs/execution-plans/` is exempt from scope.

## Files that change

**`scripts/check_governance.py`** (spec requirements 3 to 6):
- A new constant: `REVIEWED = 'governance/reviewed_baseline.yaml'`.
- A new function, `pick_baseline(tree, since, history) -> tuple[str, str]`, returns the
  baseline commit and its source label, one of:
  - `--since`: `rev-parse` of the ref;
  - the reviewed baseline: the last review's `commit`, labelled
    `reviewed <date>, governance/reviewed_baseline.yaml`. It's read through the existing
    `Tree.yaml`, which returns `None` when the file is missing. The function checks that
    the commit is in the history with `git merge-base <commit> <history>` and
    `check=False`: the result must equal the commit, which also covers the commit being
    the ref itself. Otherwise it raises `SystemExit`, naming the commit, the ref and
    `--since`, and runs nothing;
  - `arming commit`: the existing `baseline(tree, history)`. That function is unchanged,
    so its two existing tests pass unedited.
- `run` calls `pick_baseline`, and the header becomes
  `Governance check. Baseline: <h s> (<source>). History: <ref>.`
- `_describe`: inside the existing `if commit in firsts:`, a subject matching
  `\(#(\d+)\)$` gives `squash-merged as pull request #<n>`. Any other subject keeps
  `committed directly on <ref>`. `re` is already imported.
- The `--since` help text becomes: `baseline commit; default: the last review in
  governance/reviewed_baseline.yaml, else the arming commit of --history`.

**`tests/governance/test_check_governance.py`**: new tests only, using the existing
`Repo` helper and `_rules` (requirement 8). No existing test is edited.
- `test_baseline_is_the_last_review`: two reviews; the result is the second commit, with
  the `reviewed <date>` label.
- `test_baseline_without_a_review_file_is_the_arming_commit`: the label is
  `arming commit`.
- `test_since_overrides_a_stored_review`.
- `test_a_review_outside_the_history_is_refused`: the review names a commit on an orphan
  branch, and `pytest.raises(SystemExit, match='--since')`.
- `test_a_squash_merge_is_named_as_its_pull_request`: a first-parent commit
  `Add x (#20)` gives `squash-merged as pull request #20`. A plain subject in the same
  repo still gives `committed directly on main`.

**`docs/records/security.md`** (requirement 11): a new section, `## Deployed
destinations`, after "Approved services". It cites the 2026-12-15 acceptance and plan
202612061123TM, and has four unchecked items, as the spec words them:
- the ADOT sidecar, and the decision on `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS`;
- the Postgres session store and its retention;
- CloudWatch Logs and its retention;
- nothing outside `deployed_sinks` receives deployed data.

Nothing else in the file changes, and it stays unsigned.

**`README.md`**: the "Checking governance" paragraph. The default baseline is the last
owner review in `governance/reviewed_baseline.yaml`, `--since` overrides it, and the
`--history` sentence stays.

**`proposals/202612152020TW/`** (GOV-002; the owner applies these):
- `governance/reviewed_baseline.yaml`: a header comment saying it's owner-only, and that
  adding a review accepts every finding the check reports at that commit, so the check is
  run first and every finding listed. It holds one review:
  - commit `'e71b3eb58e99f8a43fe37777bedb75587b991fea'`, date `2026-12-15`;
  - `accepted`: decision 15's 11 findings (EVID-001 S09 review removed; `retention_days`
    from 90 to 30; the 4 dice-roller tools at `free`; the `coding-agent` use for
    `claude-haiku-5-5`; the 4 settings entries for the old doc paths), citing plan
    202612042225TW decision 15 for each group;
  - the 3 `deployed_sinks`, citing plan 202612061123TM, PR #20 and the
    `security.md`-before-first-deployment condition.
- `governance/README.md`: the full file, with one row in "What each file holds" and one
  change-process line: moving the baseline accepts weakenings, so it gets the same
  scrutiny as widening an allowlist.
- `.claude/skills/governance-check/SKILL.md`: the full file. The sandbox `denyWrite` covers
  `.claude/skills/`. It changes in four places:
  - the `--history` bullet: delete the `chore/main-backup` sentence;
  - a new bullet: the default baseline is the last review in
    `governance/reviewed_baseline.yaml`;
  - judgement check 1: "or by a newer `--since`" becomes "or by adding a review to
    `governance/reviewed_baseline.yaml` through a proposal, after running the check at
    that commit and listing every finding it reports";
  - the report header: the baseline line includes the source the script prints.

## Order of work

- [x] Create `governance/governance-check-reviewed-baseline` from `main`. Write this plan
      to `docs/execution-plans/plan/active/`.
- [x] Commit the intent and spec once the owner has fixed the spec's
      `Status: accepeted` typo (Decision 6). The owner committed them in `425499d`,
      with the proposal.
- [x] Script and tests. Commit.
- [x] `security.md` and `README.md`. Commit.
- [x] Write the proposal. Check it with `yaml.safe_load` on `reviewed_baseline.yaml`, and
      by copying it into a temporary clone, then running the new tests and the check
      there: expect no weakening findings.
- [x] Write the `## Next session` section. Commit with the proposal.
- [x] Run the checks: ruff, mypy, vulture, and the unit and governance tests pass. The
      output is in Proof.
- [x] Hand over. The owner applies the proposal, and the governance hash changes.
- [x] Next session: run `.venv/bin/python -m scripts.check_governance` (requirement 12),
      run `/governance-check` for the report, record both in Proof, and move this plan to
      `completed/`.

## Risks

- **A stored commit not in the history.** For example, a branch cut before `e71b3eb`.
  It shows as a clear refusal (requirement 4); the fix is `--since` or rebasing.
- **`yaml` turning the date into a `datetime.date`.** The label prints it as
  `2026-12-15`. A test asserts the exact label.
- **The working tree's record, not `HEAD`'s.** An uncommitted edit to the record would
  move the baseline locally. That's consistent with the script checking the working tree,
  and the edit gate and sandbox block agents from editing `governance/`.
- **A review accepts everything up to its commit** (spec Concern 1). The skill's new
  wording is the mitigation.

## Proof

**Checks, 2026-12-15, before the proposal is applied:**

```text
$ .venv/bin/ruff check --config ruff.toml --output-format concise .
All checks passed!
$ .venv/bin/ruff format --check --config ruff.toml .
37 files already formatted
$ .venv/bin/vulture app tests scripts --min-confidence 80
(no output, exit 0)
$ .venv/bin/mypy
Success: no issues found in 37 source files
$ .venv/bin/pytest -q
655 passed, 1 deselected in 48.47s
```

`tests/governance/test_check_governance.py` has 66 tests, all passing: the 61 existing
ones, unedited, and the 5 new ones.

**Dry run of the proposal, 2026-12-15.** In a throwaway clone of `main` at `e71b3eb`, I
copied in the new script and the proposal, and committed them there, because GOV-005
refuses to import the agent while `governance/` is uncommitted. Then I ran
`.venv/bin/python -m scripts.check_governance`:

```text
Governance check. Baseline: e71b3eb Feature/governance check (reviewed 2026-12-15, governance/reviewed_baseline.yaml). History: HEAD.
Findings, most severe first (4):
FAIL high GOV-004 ".githooks/commit-msg (S04)" [enforced]: git config core.hooksPath is not .githooks in this clone
FAIL high GOV-007 ".githooks/commit-msg branch name and one-plan check" [enforced]: git config core.hooksPath is not .githooks in this clone
FAIL high GOV-007 ".githooks/pre-push branch name check" [enforced]: git config core.hooksPath is not .githooks in this clone
FAIL high EVID-001 "Governance and Plan trailers enforced by commit-msg (S04)" [enforced]: git config core.hooksPath is not .githooks in this clone
Files the history doesn't cover:
none
```

There were no `weakened` findings: the 14 accepted ones are gone. The 4 failures come
from the clone itself, because a fresh clone has no `core.hooksPath`, and GOV-004
forbids changing it. Requirement 12's real run is in the next session.

**Requirement 12: the real run, 2026-12-15, after the owner applied the proposal.**
The run is on this branch at `425499d`, under governance hash
`9a1ce5943e63c1716c09773cb47cc7c86d0511c1`. The SessionStart hook reported that hash,
and this plan was the only active one.

```text
$ .venv/bin/python -m scripts.check_governance
Governance check. Baseline: e71b3eb Feature/governance check (reviewed 2026-12-15, governance/reviewed_baseline.yaml). History: HEAD.
...  (34 PASS, 5 CAN'T CHECK; full output in docs/execution-plans/governance-check.md)
Findings, most severe first (0):
...
Files the history doesn't cover:
none
exit 0
```

There are no `weakened` findings and no failures, and the exit code is 0. The four
`core.hooksPath` failures from the dry run don't appear, because this clone has the
hooks set. `/governance-check` wrote the report to
`docs/execution-plans/governance-check.md`. It has 0 findings, and all 12 tracker rows
still hold. Its one owner action that matters is the open "Deployed destinations"
condition in `security.md`.

**Checks, 2026-12-15, after the proposal is applied:**

```text
$ .venv/bin/ruff check --config ruff.toml --output-format concise .
All checks passed!
$ .venv/bin/ruff format --check --config ruff.toml .
37 files already formatted
$ .venv/bin/vulture app tests scripts --min-confidence 80
(no output, exit 0)
$ .venv/bin/mypy
Success: no issues found in 37 source files
$ .venv/bin/pytest -q
655 passed, 1 deselected in 49.58s
```

## Decisions

1. **`pick_baseline` is a new function alongside `baseline`, not a change to
   `baseline`'s signature.** Requirement 7 says existing tests pass unedited, and two of
   them call `baseline(tree, ref)` and compare it with a commit.
2. **The "header names its source" test targets `pick_baseline`'s label**, not the
   output of `run`. `run` needs a whole governed repo, and the header is one f-string
   around the label.
3. **The ancestor check uses `git merge-base` output, not `--is-ancestor`.** `Tree.git`
   returns stdout, not the exit code. Comparing the merge base with the commit gives the
   same answer with no change to `Tree`.
4. **`README.md` is in scope although the spec doesn't name it.** Its "Checking
   governance" paragraph describes the baseline, and without the update it would be
   wrong.
5. **The Next session is needed because applying the proposal changes the governance
   hash** (GOV-006). Requirement 12's run happens there.
6. **The intent and spec are committed last, not first.** The spec's header still reads
   `Status: accepeted`. The edit gate stops an agent from writing an acceptance, so the
   owner fixes it. The code, docs, proposal and plan were committed first, so the work
   isn't held up. CI's chain check runs on the pull request, when all of them are there.
7. **The proposal's README and skill were written with Read and Write, not `cp`.** The
   session refused the shell copy. Both files are the originals plus only the changes
   this plan lists. `diff` against the originals confirmed it.

## Next session

**Where the work stands.** Everything this plan builds is committed on
`governance/governance-check-reviewed-baseline`:
- the script and its tests;
- `security.md` and `README.md`;
- `proposals/202612152020TW/`.

Every check passes, and the dry run showed no `weakened` findings. The proposal isn't
applied yet, and the intent and spec commit waits for the owner to fix `accepeted`.

**What the owner applies:**
1. Fix `Status: accepeted` in the spec header, then commit the intent and spec:
   `git add docs/execution-plans/intent/202612152020TW-* docs/execution-plans/spec/202612152020TW-*`,
   with the `Governance:` and `Plan: 202612152020TW` trailers.
2. Apply `proposals/202612152020TW/`, using the command in Owner actions. It adds
   `governance/reviewed_baseline.yaml`, updates `governance/README.md`, and replaces
   `.claude/skills/governance-check/SKILL.md`. The governance hash changes.

**The new session's first steps:**
1. Confirm the SessionStart hook reports the new hash, and that this plan is the only
   active one.
2. Run `.venv/bin/python -m scripts.check_governance`. Expect the header
   `(reviewed 2026-12-15, governance/reviewed_baseline.yaml)`, no `weakened` finding,
   and exit 0. Record the output under Proof.
3. Run `/governance-check` to replace `docs/execution-plans/governance-check.md`. Commit
   the report.
4. Rerun the checks, then move this plan to `completed/` and commit.
5. Hand back to the owner to push, open the pull request and merge.

## Owner actions

1. Fix `Status: accepeted` in the spec header, so CI's `check_chain.py` accepts it.
2. Review `proposals/202612152020TW/`, then apply it in one commit that also deletes the
   folder:

   ```bash
   cp -R proposals/202612152020TW/. . && rm -rf proposals/202612152020TW
   git add -A && git commit -m "Apply proposal 202612152020TW" \
     -m "Governance: $(git rev-parse HEAD:governance)
   Plan: 202612152020TW"
   ```

3. Start a new session for the final check.
4. Push, open the pull request and merge.
5. Before the first deployment, complete the new "Deployed destinations" items in
   `docs/records/security.md`.
6. Optional: decide whether to keep `chore/main-backup`. Nothing needs it now.
