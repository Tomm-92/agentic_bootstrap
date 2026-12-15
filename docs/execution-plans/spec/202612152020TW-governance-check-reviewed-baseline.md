# Spec 202612152020TW: governance-check-reviewed-baseline

Intent: [202612152020TW-governance-check-reviewed-baseline](../intent/202612152020TW-governance-check-reviewed-baseline.md)
Status: accepted
Accepted by: Thomas Wilkinson, 2026-12-15

This spec supersedes two earlier choices: the default baseline in requirement 9 of spec
202612042225TW, and the "no default `--since`" choice in decision 15 of plan 202612042225TW.
The rest of that spec stands.

## Requirements

1. **The record file.** A new file, `governance/reviewed_baseline.yaml`, holds a list of
   reviews, oldest first. Each review has:
   - `commit`: the full 40-character hash of the commit the owner reviewed;
   - `date`: the review date, as `YYYY-MM-DD`;
   - `accepted`: a non-empty list of strings. Each string names one accepted finding, or
     one group of findings, and the plan, decision or pull request that justifies it.

   The file's header comment says that only the owner moves the baseline. It also says
   that adding a review accepts every finding the check reported against that commit's
   predecessor review.
2. **The first content.** The file starts with one review:
   - commit `e71b3eb58e99f8a43fe37777bedb75587b991fea`, dated `2026-12-15`;
   - the 11 findings accepted on 2026-12-08 in decision 15 of plan 202612042225TW,
     listed as that decision lists them;
   - the 3 `deployed_sinks` entries added by plan 202612061123TM (PR #20, `859aaee`),
     accepted on 2026-12-15. The entry states the condition: before the first deployment,
     `docs/records/security.md` must cover these three destinations.
3. **The default baseline.** Without `--since`, `scripts/check_governance.py` uses the
   `commit` of the last review in `governance/reviewed_baseline.yaml`. If the file
   doesn't exist, it uses the arming commit, as today. `--since <ref>` overrides both.
4. **A baseline outside the history.** If the stored commit isn't an ancestor of the
   history ref, or equal to it, the script exits with a message naming the commit, the
   ref and `--since`, and runs no check. This doesn't apply to `--since`, which keeps
   today's behaviour.
5. **Naming the baseline's source.** The first output line says where the baseline came
   from:
   - `(reviewed <date>, governance/reviewed_baseline.yaml)`;
   - `(--since)`;
   - `(arming commit)`.
6. **Squash merges.** In a finding's history, a commit on the history ref's first-parent
   line whose subject ends in `(#<n>)` is described as `squash-merged as pull request
   #<n>`, not `committed directly on <ref>`. All other commits are described as they
   are today.
7. **Detection is unchanged.** Every existing test in
   `tests/governance/test_check_governance.py` passes without being edited. No comparison,
   severity or "can't check" rule changes.
8. **New tests,** using the file's existing `Repo` helper:
   - the baseline is the last review's commit;
   - with no file, the baseline is the arming commit;
   - `--since` overrides a stored review;
   - a stored commit outside the history ref is refused;
   - the first line names each of the three sources;
   - a squash-merge subject gets the pull-request description, and a subject without
     `(#<n>)` still gets `committed directly on <ref>`.
9. **The skill.** `.claude/skills/governance-check/SKILL.md`:
   - drops every mention of `chore/main-backup`, including from the `--history`
     description. `--history` keeps its default of `HEAD`;
   - says that the default baseline is the last owner review in
     `governance/reviewed_baseline.yaml`;
   - says that an owner records a defensible weakening by adding a review, through a
     proposal. This replaces "or by a newer `--since`";
   - adds the baseline's source to the report header's baseline line.
10. **The governance README.** `governance/README.md` gets:
    - a row for `reviewed_baseline.yaml` in "What each file holds";
    - one change-process line: moving the baseline accepts weakenings, so it's an owner
      change with the same scrutiny as widening an allowlist.
11. **The security sign-off.** `docs/records/security.md` gets a section, "Deployed
    destinations", with unchecked items:
    - the ADOT sidecar (`http://localhost:4318`) sends traces to X-Ray and metrics to
      Managed Prometheus. Spans hold prompts and responses unless
      `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` is set in the image. The owner has
      decided which, and the image matches;
    - the `postgres_rw` session store holds whole sessions, unredacted. The owner has
      decided how `retention_days` is met there;
    - CloudWatch Logs receives stdout and stderr. The owner has decided its retention, and
      accepts any content ADK logs;
    - each of the three is listed under `deployed_sinks` in
      `governance/allowlists/services.yaml`, and nothing else receives deployed data.

    The section cites the 2026-12-15 acceptance. Nothing else in the file changes, and the
    sign-off stays unsigned.
12. **Result on `main`.** After the owner applies the proposal on this branch, a plain
    `.venv/bin/python -m scripts.check_governance` reports no `weakened` finding and exits
    0. The plan records the output.
13. **Read-only and free.** Requirement 10 of spec 202612042225TW still holds. The script
    reads one more file, `governance/reviewed_baseline.yaml`.

## Design

**Where the record lives: `governance/`.** Moving the baseline accepts every weakening up
to that commit, so it has to be an owner act. `governance/` is already protected in every
layer: the `Edit(/governance/**)` deny rule, the sandbox's `denyWrite`, the edit gate,
CODEOWNERS, and CI's governance-branch check (GOV-002, GOV-007). Its contents are also
part of the governance hash. So a change to the baseline starts a new session (GOV-006),
and every runtime event shows that it happened (GOV-005).

**Script changes in `scripts/check_governance.py`:**
- **`baseline`.** It tries `governance/reviewed_baseline.yaml` in the working tree first,
  through the existing `Tree.yaml`. If the file is there, it checks the stored commit with
  `git merge-base --is-ancestor <commit> <history>`, and returns the commit together with
  its source label. If the file is missing, it falls back to the arming-commit search.
- **`run`.** Its header line prints the source label.
- **`_describe`.** For a commit in `firsts`, it matches `\(#(\d+)\)$` on the subject it
  already reads. That's one branch in the existing `if`.
- **No new options and no new modules.**

**History default.** `--history` already defaults to `HEAD`. With the baseline at
`e71b3eb`, every commit since the baseline is on `main`'s own history, so `HEAD` explains
every finding. The 11 findings that once needed `chore/main-backup` to trace now have
their reasons in the record file. The doc comparison (`doc_weakenings`) ignores the
baseline, and today it finds nothing. A new mismatch there needs a new commit, which is
also on `main`. So nothing in this design reads `chore/main-backup`, and whether that
branch is kept is the owner's choice. Intent question 4 needs no code change, only the
skill text in requirement 9.

**Protected paths.** Two of the files can't be written directly:
- `governance/reviewed_baseline.yaml` and `governance/README.md` are protected (GOV-002);
- the sandbox's `denyWrite` covers `.claude/skills/`.

So all three changes go under `proposals/202612152020TW/`, at the same relative paths, and
the owner applies them. The script, its tests and `security.md` are ordinary edits within
the plan's `scope_paths`.

**Order on the branch:**
1. The script and its tests. `governance/reviewed_baseline.yaml` doesn't exist yet, so
   the arming fallback keeps today's behaviour.
2. `security.md`.
3. The proposal, and the plan's `## Next session` section, committed.
4. The owner applies the proposal, which changes the governance hash.
5. In a new session, run the check (requirement 12) and record its output.

The branch is `governance/governance-check-reviewed-baseline`.

**Options rejected:**
- **`docs/records/reviewed_baseline.md` with new protected-path entries.** The same
  protection would need edits to `AGENTS.md`, `.claude/settings.json`,
  `.githooks/check_branch.sh`, `.github/CODEOWNERS` and the governance workflow. That's
  five protected files instead of none, and the file would still sit outside the hash.
- **A suppression list matched against finding text.** A message's wording changes as
  the script changes. A list matched on text would also hide a later, different weakening
  whose message happened to be the same. It is also more code.
- **Passing `--since` by hand each time.** This is what happens today. It depends on the
  owner remembering a ref, and nothing records why the ref moved.
- **Moving the baseline to `HEAD` automatically after each merge.** It would accept
  weakenings without any review.
- **Keeping accepted findings in the output, marked "accepted".** Intent question 3: the
  record and `git log` keep them, and showing them again brings the noise back.

## Out of scope

- Changing what counts as a weakening, any severity, or any "can't check" rule.
- Making `scripts/check_governance.py` run in CI.
- Signing off `docs/records/security.md`, or setting
  `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` in the Dockerfile. Those are the owner's
  decisions, which requirement 11 lists.
- Fixing the incident-response steps in `security.md` for a deployed image (see Concerns).
- `.claude/hooks/checks_on_stop.sh` passing without checking when the tree hasn't changed.
  That's working as designed (see Concerns).

## Policies checked

### spec-security report

Produced by `/spec-security` on this draft. Diffs are reviewed by the CI review, not here.

- **DATA-001: finding.** Requirement 11 adds the deployed destinations to the
  data-handling sign-off, and the owner's acceptance of the three `deployed_sinks` depends
  on that sign-off being done before the first deployment. That sign-off ("ORR
  data-handling sign-off (S09)") is still `planned`. Nothing deterministic enforces it:
  `scripts/package_agent.py` doesn't read `docs/records/security.md`, so an unsigned
  sign-off doesn't stop a build or a push. No new exporter, endpoint or service receives
  data, and no shell into a sandbox is added. **Fix:** say in Concerns that the condition
  is an owner commitment, not a control, and name the follow-up that would make it one.
  Added as Concern 4.
- **SEC-001: no finding.** Requirement 13 keeps "never opens a file named `.env`". The
  only new file the script reads is `governance/reviewed_baseline.yaml`.
- **DEP-001: no finding.** No library, tool, action or service is added. The script
  already uses `yaml` and `git`.

Not touched: SEC-002 (no credential is read or handled), TOOL-001 (no product-agent tool
or target), FS-001 (the product agent writes nothing new), SBX-001 (nothing generated is
run or scanned).

### Rules that apply

- **GOV-002.** The record file, the governance README and the skill all go through
  `proposals/202612152020TW/`, and the owner applies them. No script writes to a protected
  path.
- **GOV-004 and GOV-007.** The work is on a `governance/` branch for this plan only, and
  every commit carries the `Governance:` and `Plan:` trailers.
- **GOV-005 and GOV-006.** Applying the proposal changes the governance hash. The plan's
  `## Next session` section is committed before handover, and requirement 12 runs in a
  new session.
- **SCOPE-001 and SCOPE-002.** The plan's `scope_paths` are:
  - `scripts/check_governance.py`;
  - `tests/governance/test_check_governance.py`;
  - `docs/records/security.md`;
  - `proposals/202612152020TW/`;
  - this change's intent, spec and plan;
  - `docs/execution-plans/governance-check.md`, for the report.
- **DATA-001.** Requirement 11 adds the deployed destinations to the security sign-off,
  which is still `planned`. No data goes anywhere new.
- **COST-001.** The script and the tests stay free, and the unit tests use temporary git
  repos.
- **QUAL-001.** No quality score changes.

### `docs/records/security.md`

The change touches the sign-off's content only, under requirement 11. It touches no
secrets, network access or data stores.

### `app/AGENTS.md`

Does not apply, because `app/` doesn't change.

## Concerns

1. **A review accepts everything up to its commit, not only the findings it lists.** If
   the owner adds a review without running the check at that commit first, a weakening
   the owner never saw becomes part of the baseline. The `accepted` list is a record; the
   script doesn't check it against what the check reported. Mitigation: the skill tells
   the owner to run the check, and to list every finding it reports, before adding a
   review. Checking this automatically would mean re-running the check at the previous
   review and matching on message text, which is the fragile matching this spec rejects.
2. **The incident response doesn't fit a deployed image.** It says "make `governance/`
   dirty so it refuses to start", but a deployed image checks the hash sealed into
   `governance.sha` and doesn't read `governance/` at all. This is outside the condition
   the owner set, so this spec doesn't fix it. I recommend a doc correction, as its own
   small change, before the first deployment.
3. **The checks hook can look like a pass.** `.claude/hooks/checks_on_stop.sh` exits 0
   without running anything when the tree is unchanged since its last run. That's
   documented behaviour, but it misled this session once. The hook is protected and
   behaves as designed, so this spec records the point and changes nothing.
4. **The acceptance condition is a commitment, not a control (DATA-001).** "Sign off
   `security.md` before the first deployment" rests on the ORR sign-off, which is
   `planned`. Nothing refuses a build while it's unsigned. To make it a control,
   `scripts/package_agent.py` would refuse to build while `security.md` says "not yet
   signed". That's a small change, but it's a separate deployment change: it alters
   `agent_deployment.md`'s contract, and that file is protected. I recommend a tech-debt
   row, or its own intent, rather than widening this spec.
