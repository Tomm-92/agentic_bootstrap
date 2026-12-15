---
name: governance-check
description: Check that every active control in governance/rules.yaml is implemented, proven, enforced and not weakened, and judge whether each failure is defensible and worth fixing. Use when the owner asks for a governance check or runs /governance-check, or before handing over a governance change. Writes its report to docs/execution-plans/governance-check.md; never fixes.
argument-hint: "[--history <ref>] [--since <ref>]"
---

Run the governance check and write its report. Edit no file except the report, and
never start a subagent. Read only what a check below needs.

## 1. Run the script

Run `.venv/bin/python -m scripts.check_governance $ARGUMENTS`. It takes tens of seconds,
because it runs the tests the activation ledger cites. Keep its output unchanged, for
the report. Exit code 1 means at least one `fail`. If the command itself errors, report
the error and stop.

- The baseline is the commit of the last owner review in
  `governance/reviewed_baseline.yaml`, so weakenings the owner has accepted aren't
  reported again. The script's first line names where the baseline came from.
- `--history <ref>` reads the baseline and each finding's commits from another branch.
- `--since <ref>` replaces the baseline commit for one run. For example, `--since main`
  checks only what the current branch changed.

The script's `pass`, `fail`, `can't check`, severities and reasons are deterministic.
Never change them. The checks below are judgement, so mark each one `ND`.

## 2. Judgement checks (ND)

1. **Defensible?** For each `fail` with a history, find why the change was made:
   - the commit message: `git log -1 <sha>`;
   - the plan its `Plan:` trailer names: read its Decisions, Assumptions and Risks with
     `git show <history ref>:<plan path>`, because `main` may not have it;
   - the intent and spec that plan links to, the same way.

   Then give one verdict, quoting its source:
   - `defensible`: an owner-merged pull request records a reason, and the reason still
     holds today;
   - `not defensible`: no reason is recorded, the reason no longer holds, or the change
     goes beyond what the reason covers;
   - `unclear`: say what to ask the owner. A finding with no history, or whose file
     the history doesn't cover, is `unclear`.

   A `defensible` weakening is recorded, not reverted: by amending
   `docs/bootstrap-implementation/project_governance.md` through a proposal, or by
   adding a review to `governance/reviewed_baseline.yaml` through a proposal. A review
   accepts every weakening since the previous one, so run the check at the review's
   commit first, and list every finding it reports with its reason. A
   `not defensible` one is fixed.
2. **Worth fixing?** `yes` or `no` for each finding, with one line on why. Use the
   tech-debt test in `AGENTS.md`: would fixing it add real governance value now? When
   the verdict disagrees with the script's severity, say why.
3. **`by` text.** For each control whose script line is `PASS`, does its `by` text in
   `governance/rules.yaml` still describe what its enforcer does? Read only the lines
   that implement it, found with grep. Report only mismatches, and say how many you
   checked.
4. **Known gaps.** For each row in `docs/bootstrapper_tech_debt_tracker.md`, is it
   still accurate? A row a later change closed is stale. Don't check "Known gaps" in
   `project_governance.md`: it is the bootstrap's seed list for the tracker, so its
   entries close by design.
5. **Catalogue drift.** Compare the "Rule catalogue" block in
   `docs/bootstrap-implementation/project_governance.md` with `governance/rules.yaml`.
   For each difference other than a status move or an added rule, say whether
   `git log <history ref> -- governance/rules.yaml` shows it as an owner-applied
   amendment.
6. **Doc drift.** For each finding whose message names `project_governance.md`, say
   whether the file's history shows an owner-applied change. If it can't, list it as a
   question for the owner.

## 3. Report

Write the report to `docs/execution-plans/governance-check.md`, replacing the last run's.
Git keeps earlier runs. The edit gate always allows this path, so it works with or
without an active plan. Start the file with a header:

- the date;
- the branch and commit (`git rev-parse --short HEAD`);
- the governance hash (`git rev-parse HEAD:governance`);
- the command and its exit code;
- the baseline, with the source the script names for it, and the history ref, from the
  script's first line;
- one line of counts: controls that pass, fail and can't be checked, and findings by
  severity.

Then these sections, in order:

1. A table with one row per active control: rule, control, and the script's
   `implemented`, `evidence`, `enforced` and `not weakened` results.
2. The findings, most severe first. Each one keeps the script's severity, message,
   reason and history, and adds **Defensible?** with its source and **Worth fixing?**.
3. The `ND` findings from checks 3 to 6.
4. The `can't check` results, each with why it can't be checked and what would settle it.
5. The rules the script lists as not enforced yet.
6. The owner-run checks: the eight refusal attempts in "After the run" step 3 of
   `docs/bootstrap-implementation/project_governance.md`. Only a fresh session under the
   armed settings proves them.
7. The files the history doesn't cover.
8. Owner actions: what the findings ask the owner to do or decide, most important first.
9. The script's output, unchanged, in a code block.

In the terminal, give only the counts line, the findings table and the owner actions,
then link the report file. Don't commit it. The session's plan decides whether it is
committed.

## 4. Fixes

Suggest fixes; never make them. A fix to a protected path names
`proposals/<plan ID>/<path>` and goes no further. The activation ledger is the owner's
record (EVID-001), so correcting it is an owner action.
