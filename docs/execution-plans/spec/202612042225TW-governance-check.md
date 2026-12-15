# Spec 202612042225TW: governance-check

Intent: [202612042225TW-governance-check](../intent/202612042225TW-governance-check.md)
Status: accepted
Accepted by: Thomas Wilkinson, 2026-12-05

## Requirements

The intent's open questions are settled as it recommends:

- a script plus a thin skill;
- the baseline is the doc catalogue plus git history;
- no live refusal attempts;
- `project_governance.md` controls only;
- no CI job;
- a terminal report only. The owner changed this on 2026-12-05, after accepting the
  spec: each run also writes a report file (requirement 12).

### The script

1. `scripts/check_governance.py` runs as
   `.venv/bin/python -m scripts.check_governance [--since <git ref>] [--history <git ref>]`.
   It prints one
   result line per active control and one line per finding. It exits 1 when any check
   is `fail`, and 0 otherwise.
2. Each check's result is `pass`, `fail` or `can't check`. A `can't check` result
   never counts as `pass`. It gives:
   - **why the script can't settle it.** Examples: it needs a fresh armed session;
     it is a human act, such as the owner's review; it is outside the repo, such as
     user-level settings; or a required tool or file is missing. The reason is fixed
     text for each cause, so it is the same on every run.
   - **what would settle it:** the command or owner action.
   Each `fail` also carries a severity and a one-line reason:
   - The severity is `critical`, `high`, `medium` or `low`, the levels `severity_gate`
     in `governance/thresholds.yaml` already uses.
   - The script assigns it deterministically, from the severity table in the Design
     section. It never uses model judgement.
   - The reason names the facts that set the severity, and what the failure leaves
     unenforced, quoting the rule's `rule` text. For example: `critical: SEC-001
     (deny, safety) has no other passing active D control, so nothing at tool time
     enforces "<rule text>"`.
   - Findings print most severe first. Severity doesn't change the exit code: any
     `fail` exits 1.
3. **Registry.** The script holds a registry keyed by `(rule ID, control by)`. It maps
   each active control in `governance/rules.yaml` to the checks that prove it. In the
   report:
   - an active control with no registry entry is `fail: no check defined`;
   - a registry entry with no matching active control is `fail: stale registry entry`.
4. **Not overlooked.**
   - A `deny` rule with no active D control is listed as `not enforced yet`.
   - A `confirm` rule with no active H control is listed the same way.
   - Each listing names the stage or phase from its planned controls' `by` text. It is
     informational, not `fail`.
   - A `deny` rule that had an active D control at the baseline and has none now is
     `fail` (requirement 8).
5. **Evidence (still valid).** For each active control:
   - Its ledger row in `docs/records/governance_activation.md` exists. The result is
     `pass`, and the owner check is `none` or starts with `Confirmed`. Reuse
     `check_activation.py`'s ledger reader and proof check.
   - Every repo path cited in its Evidence cell exists.
   - Every pytest node ID cited in its Evidence cell is collected and passes. All the
     cited tests run in one pytest process with `-m 'not integration'` and
     `-p no:cacheprovider`.
6. **Implemented and enforced.** The registry's checks run against the working tree.
   They are built from these kinds:
   - a file exists, and is executable for a hook script;
   - a hook script is registered in `.claude/settings.json` for a given event and
     matcher;
   - a `permissions.deny` or `permissions.ask` rule is present;
   - the sandbox is on, with `failIfUnavailable: true` and
     `allowUnsandboxedCommands: false`, and `disableBypassPermissionsMode` is `disable`;
   - a workflow step exists, matched by its name in `.github/workflows/<file>`;
   - `git config core.hooksPath` is `.githooks`;
   - a given line of text is still in a file, for ND instruction controls such as
     GOV-004's `AGENTS.md` instruction;
   - `manual`: an H control, or a live check that only a session or CI run can prove.
     These are `can't check`. Each registry entry gives the reason the check can't be
     scripted, and the report cites it with the ledger's owner check and the command
     or action that would settle it.
7. **Protected paths and local settings.**
   - Every path under `AGENTS.md`'s "Protected paths" heading needs an `Edit(...)`
     deny rule and a sandbox `denyWrite` entry. The script reads the list from
     `AGENTS.md`, not from a copy in the script.
   - `.claude/settings.local.json`, when present, must not do any of these:
     - set `disableAllHooks`;
     - set `sandbox.enabled: false` or `allowUnsandboxedCommands: true`;
     - set `permissions.defaultMode` to `bypassPermissions` or `dontAsk`.
   - User-level and managed settings are outside the repo, so they are `can't check`.
   - The script reads only the settings keys it checks. A finding quotes only those
     keys, never the `env` block or the whole file, because settings files can hold
     credentials (SEC-002).
8. **Not weakened.** The script compares the working tree with the baseline commit and
   reports each weakening as `fail`. Requirement 9 gives each finding its history.
   - `governance/rules.yaml`, also compared with the catalogue in
     `project_governance.md`:
     - a rule removed;
     - a tier lowered (`deny` > `confirm` > `free`);
     - `applies_to` narrowed;
     - `kind` moved from `safety` to `capability`;
     - a control removed (matched by rule and `by`);
     - a control's type weakened (D > H > ND);
     - a control moved from `active` to `planned`.
   - `governance/thresholds.yaml`: a key removed, or a value relaxed. Each key has a
     direction in a table in the script. For example, raising `session_token_budget`
     relaxes it, and so does lowering `retention_days` or moving a `severity_gate`
     level from `block` towards `track`.
   - `governance/allowlists/*.yaml` and `governance/tools.yaml`: an entry added, or a
     tool's tier lowered.
   - `.claude/settings.json`:
     - a deny rule, ask rule, `denyWrite` path or hook registration removed;
     - a sandbox or bypass setting relaxed.
   - `.github/workflows/*.yml`: a step removed by name, or `continue-on-error` added
     to a job or step that lacked it.
   - `.githooks/`: a file removed.

   The script also compares the working tree with what `project_governance.md`
   specifies. This needs no git history, so it also catches weakening from before the
   baseline. Each finding names the doc section it differs from:
   - `.claude/settings.json` must still hold every `permissions.deny` rule,
     `permissions.ask` rule and hook registration in "What the settings hold". It
     must also hold every `sandbox.filesystem.denyWrite` path and sandbox flag in
     Stage 4, Build 8. `<profile.product_agent.path>` is filled in from
     `governance/profile.yaml`. Entries added since are not findings.
   - `.claude/hooks/governance_gate.sh` and `.claude/hooks/branch_guard.sh` must
     still contain every line of their copies in "Reference scripts". Blank and
     comment lines are skipped, and surrounding whitespace is ignored. Each missing
     line is a finding. Added lines are not.
   - No key of `governance/thresholds.yaml` in "Thresholds and allowlists" may be
     missing or relaxed from its doc value, using the same direction table.
   - The doc's allowlists are placeholders, and it gives workflows, `.githooks/` and
     `tools.yaml` as prose. They have no doc comparison; only the baseline covers them.
9. **Baseline and history.**
   - The default baseline is the oldest commit in the history ref's first-parent
     history whose `governance/rules.yaml` has at least one `active` control: the
     arming commit. `--since <ref>` replaces it. For example, `--since main` checks
     one branch before its pull request.
   - The history ref is `HEAD`, unless `--history <ref>` names another. The working
     tree is always what gets checked. Only the baseline and the history come from
     the ref. The first run uses `--history chore/main-backup`, because `main`'s
     history is squashed (Design, "History from another branch").
   - The script lists every file it compares that differs between the working tree
     and the history ref's tip, as `history doesn't cover this file`. A finding in
     such a file gets no commits, because none of them explain the working tree.
   - Every `fail` that cites a file gets the history of the text it concerns. It
     includes:
     - **Which commits.** When a finding has removed or changed text, the commits
       come from `git log -S'<text>'` on that file. Otherwise they are every commit
       that changed the file. A weakening uses the baseline to the history ref, and
       a doc comparison uses the ref's whole history. If none apply, it says
       `uncommitted`.
     - **For each commit:** its hash, subject, and `Plan:` trailer. It also names the
       plan file that trailer points to in the history ref's tree, if one exists,
       and the merge commit on the first-parent line that brought it in. In this
       repo that merge is the pull request the owner reviewed.
10. **Read-only and free.**
    - The script writes nothing in the repo: no git config, no `.pytest_cache`, no
      ledger edit.
    - It makes no network call and no paid-model call.
    - It never opens a file named `.env`.
    - It reads only the files named in requirements 5 to 8, plus git objects.

### The skill

11. `.claude/skills/governance-check/SKILL.md` runs the script and pastes its output
    unchanged. It then adds these judgement checks, each marked `ND` in the report:
    - **`by` text.** For each active control whose script checks passed, does its
      `by` text still describe what the cited enforcer does? The skill reads only the
      part of the file that implements it.
    - **Known gaps.** For each row in `docs/bootstrapper_tech_debt_tracker.md`, is it
      still accurate? A row closed by a later change counts as stale. "Known gaps" in
      `project_governance.md` isn't checked: it is the bootstrap's seed list for the
      tracker, so its entries close by design. (Owner decision, 2026-12-08, applied
      when plan 202612042225TW reopened on 2026-12-11.)
    - **Catalogue drift.** For each difference between the doc catalogue and
      `rules.yaml` beyond status moves and added rules, say whether it is an
      owner-applied amendment, using `git log` on `governance/rules.yaml`.
    - **Doc drift.** For each finding from requirement 8's comparison with
      `project_governance.md`, say whether `git log` on the file shows it as an
      owner-applied change. If the history can't settle it, list it as a question
      for the owner.
    - **Defensible?** For each `fail` with a history, find the reason the change
      was made. Read the commit messages, then the named plan's decisions,
      assumptions and risks, then the intent and spec it links to. Read files with
      `git show <history ref>:<path>`, because `main` doesn't have them. Then give
      a verdict, quoting its source:
      - `defensible`: an owner-merged pull request records a reason, and the reason
        still holds today;
      - `not defensible`: no reason is recorded, the reason no longer holds, or the
        change goes beyond what the reason covers;
      - `unclear`: a question for the owner.

      A `defensible` weakening is recorded, not reverted. The record is a doc
      amendment through a proposal, or a newer `--since`. A `not defensible` one is
      fixed. A finding with no history, or `uncommitted`, is `unclear`.
12. The skill's report gives:
    - a table with one row per active control, and columns `Implemented`,
      `Evidence`, `Enforced` and `Not weakened`;
    - the findings, most severe first, each citing a file, line or command. Each
      keeps the script's severity, reason and history unchanged, and adds the
      **Defensible?** verdict and its source;
    - for each finding, an `ND` **Worth fixing?** verdict, `yes` or `no`, with one
      line on why. It uses the tech-debt test in `AGENTS.md`: does fixing it add real
      governance value now? When the verdict disagrees with the severity, the line
      says why. The skill never changes the script's severity;
    - the `not enforced yet` rules;
    - the `can't check` results, each with why it can't be checked and what would
      settle it;
    - the owner-run checks, including the refusal attempts in "After the run" step 3;
    - the owner actions the findings lead to;
    - the script's output, unchanged.

    The skill writes this report to `docs/execution-plans/governance-check.md`,
    overwriting it on every run. Git keeps earlier runs. The report header gives the
    date, branch, commit, governance hash, command and exit code. The edit gate
    always allows writes under `docs/execution-plans/`, so the report is written
    with or without an active plan. The skill shows a short summary in the
    terminal. (Owner decision, 2026-12-05.)
13. The skill edits no file except that report, and starts no subagents. A suggested fix to a
    protected path names `proposals/<plan ID>/<path>` and goes no further.

### Tests

14. `tests/governance/test_check_governance.py` covers these, with no network calls:
    - every weakening kind in requirement 8, each one way round, from in-memory
      before and after data;
    - each comparison with `project_governance.md` in requirement 8: a missing
      settings entry, a missing reference-script line, a relaxed threshold, and
      added entries or lines that raise no finding;
    - that each doc block those comparisons read is found in the real
      `project_governance.md`, so a reworded heading fails loudly;
    - each check kind in requirement 6, against temporary files;
    - each row of the severity table, including a D control failing with and without
      another passing D control on the same rule, and that the reason names the rule;
    - Evidence-cell parsing;
    - the baseline lookup, against a temporary git repo. This includes `--history`
      on a branch that shares no commit with `HEAD`, as `chore/main-backup` does;
    - finding history, against a temporary git repo:
      - `-S` names the commit that removed a line, not later commits to the file;
      - the `Plan:` trailer, plan file and merge commit are found;
      - a working-tree file that differs from the history ref's tip is listed and
        gets no commits;
    - that every `can't check` result, and every `manual` registry entry, gives a
      reason and a way to settle it;
    - that the registry covers exactly the active controls in the real
      `governance/rules.yaml`, and that every key in the real
      `governance/thresholds.yaml` has a direction.
15. The `checks.yml` CI workflow runs these tests unchanged, as part of the unit
    tests.

## Design

**Files.**

| File | Change |
| --- | --- |
| `scripts/check_governance.py` | New: registry, checks, weakening comparison, report |
| `scripts/check_activation.py` | Rename `_proven` to `proven` so both scripts share it |
| `tests/governance/test_check_governance.py` | New |
| `.claude/skills/governance-check/SKILL.md` | New |
| `README.md` | One line under "Governance" naming the skill |

**Registry.** The registry is a dict literal, one entry per active control, and each
entry is a list of small check values. For example:

```python
('GOV-002', 'Claude Code permission deny on git push (S04)'): [
  deny('Bash(git push:*)'),
  hook('PreToolUse', 'Bash', 'branch_guard.sh'),
],
('GOV-004', '.githooks/commit-msg (S04)'): [executable('.githooks/commit-msg'), hooks_path()],
('GOV-002', 'owner review'): [manual('the owner reviews every pull request')],
```

The registry is keyed on the exact `by` text, as the ledger is. So a reworded,
added or activated control fails the registry test until its entry is updated, and
no control can slip in unchecked.

**Weakening.** One comparison function per file type. Each takes the parsed baseline
and current data and returns findings. The script reads the baseline with
`git show <ref>:<path>`. It reads the doc catalogue from the YAML block under
"Rule catalogue" in `project_governance.md`. Today that block differs from
`rules.yaml` only by status moves from `planned` to `active`, and by GOV-007, an added
rule. Neither counts as weakening.

**The doc as a second baseline.** `project_governance.md` specifies more than the
catalogue. It lists the settings' deny rules, ask rules, hooks and sandbox
configuration, gives the hook scripts verbatim, and gives the starting thresholds.
The script reads each from its section by heading and file name. It checks only that
nothing the doc specifies was removed or relaxed, because the installed files have
grown since by design. On 2026-12-05, a manual comparison found:

- the thresholds match the doc, plus the three `agent_evals_*` keys from plan 0028;
- `branch_guard.sh` adds three lines and removes none;
- `governance_gate.sh` adds the intent and spec acceptance guard and the plan-mode
  exemption, and rewords one header comment, which the comment skip ignores.

So the first run should raise no doc finding from these files.
`scripts/arm_governance.py` is also in "Reference scripts", but it isn't compared.
It is an owner-only, one-off script, its `BASE` and `BRANCH` are filled in per run,
and no control depends on it.

**Severity.** The script sets severity only after every check has run, because it
depends on what else still passes for the same rule. Each finding falls into one of
these classes:

- **Enforcement:** a wiring or implemented check fails.
- **Proof:** an Evidence check fails.
- **Coverage:** a registry finding.
- **Weakening:** a requirement 8 finding.

| Severity | When |
| --- | --- |
| `critical` | `.claude/settings.local.json` disables hooks, the sandbox or permission prompts (requirement 7), since that switches off every D control at once. Or an enforcement failure leaves a `deny`-tier `safety` rule with no passing active D control. |
| `high` | An enforcement failure on a `deny`-tier rule whose other active D controls still pass. Or one that leaves a `confirm`-tier rule with no passing active control. |
| `medium` | Any other enforcement failure. A cited test that fails or isn't collected, while the control's wiring checks pass: the behaviour may be broken and nothing proves otherwise. An active control with no registry entry. |
| `low` | A failing ND control on a rule with a passing D control. A missing cited path, while the control's wiring checks pass: the ledger is stale, but enforcement isn't affected. A stale registry entry. |

A weakening finding in `rules.yaml` is rated as an enforcement failure of its rule,
using the rule's tier and kind at the baseline. For example, removing a `deny` safety
rule's only D control is `critical`. Any other weakening finding is `medium`, such as a
relaxed threshold, a widened allowlist or a removed workflow step. When the change
also breaks a registry check, that enforcement finding carries the rule-based
severity, so a dropped gitleaks step is rated through SEC-002's CI control.

With this table, today's four stale ledger rows (concern 4) should be `low`.
`.github/workflows/governance.yml` has the trailer, gitleaks, audit and scope steps
they cite, so those controls' wiring checks should pass.

**History from another branch.** `main` is one squashed commit, and it shares no
commit with `chore/main-backup`. The backup holds the full history: 215 commits,
183 of them with a `Plan:` trailer. It also holds the completed plans, intents and
specs that the squash dropped. On 2026-12-05,
`git diff main chore/main-backup` showed no difference in `governance/`, `.claude/`,
`.github/`, `.githooks/`, `scripts/`, `AGENTS.md`, `docs/records/` or
`docs/bootstrap-implementation/`. So the working tree on this change's branch is
what the backup's history produced.

There are two ways to use that history:

- **Check out the backup and run the script there.** The backup has no script,
  skill or registry, so this would need copying them in.
- **Run here with `--history`.** This is the choice. It checks this branch's files
  and reads the backup's history. The script lists every compared file that differs
  between the two, so a mismatch is reported, never hidden behind the wrong commits.

**How to run it.** The script always checks the working tree, meaning the branch
that is checked out. `core.hooksPath`, local settings and the cited tests need a real
checkout, so it can't check another branch's files from a distance. `--history`
picks where the baseline and the reasons behind findings come from. `--since`
overrides the baseline commit.

| To check | Run |
| --- | --- |
| The current branch, with its own history | `.venv/bin/python -m scripts.check_governance` |
| The current branch, explained by the backup's history | `... --history chore/main-backup` |
| Only what the current branch changed since `main` | `... --since main` |
| Another branch's files | Check that branch out, or open it in a `git worktree`, and run there |

The last row needs the script on that branch. That means a branch made from `main`
after this change merges. Older branches, including `chore/main-backup`, don't have
it. `--history` accepts any ref, but it explains findings only where that ref's files
match the working tree. The script lists the files where they don't (requirement 9).

**Why the skill judges "defensible".** The script can find the commits, trailers,
plans and pull requests behind a finding, which is deterministic. Whether the
recorded reason justifies the change, and still holds, is a judgement on prose.
So the skill decides it, quotes its source, and never changes the script's result.

**One baseline, not one per control.** The intent recommended comparing each file with
how it stood at the commit that activated each control. The weakening comparisons work
per file, not per control. With one baseline per control, the same file would be
compared at several commits, and one change would be reported several times. Instead:

- requirement 9 uses the earliest activation, the arming commit;
- a control activated later is still covered, because its registry checks prove its
  own pieces exist now.

**Rejected options.**

- **A skill alone.** Model judgement would decide wiring and weakening, which
  principles 5 and 11 rule out for checks that can be deterministic.
- **Extending `check_activation.py`.** It is a gate on proposed catalogue changes,
  run in CI. This check covers the whole repo and the local clone, such as
  `core.hooksPath`, which CI can't see.
- **Plain pytest tests in place of the script.** Clone state (`core.hooksPath`) and a
  baseline ref don't belong in the unit suite, which must pass the same way
  everywhere. Only the clone-independent parts are tests (requirement 14).
- **Inferring checks from the `by` text.** It is free text. An explicit registry fails
  loudly when the catalogue changes.
- **A stored snapshot as the baseline.** The snapshot could itself drift or be edited.
  Git history and the protected doc catalogue are the record.
- **Live refusal attempts.** They prove something only in a fresh armed session, and
  some write a file if the control has failed. They stay owner-run.

## Out of scope

- Controls from `agent_governance.md` (A01 to A05). They are `planned`, so the script
  lists them under `not enforced yet`. Their registry entries come with the change
  that activates them.
- A CI job, and any change to `.github/`.
- Fixing what the check finds. Findings go to the owner, through proposals for
  protected paths.
- Editing the activation ledger, including the stale evidence noted under Concerns.
- User-level or managed Claude Code settings, and the results of past CI runs.

## Policies checked

**`spec-security` report:**

- SEC-002: Claude Code settings files can hold an `env` map with credentials.
  Requirement 7 reads `.claude/settings.local.json`, and requirement 8 compares
  `.claude/settings.json`. Nothing stopped a finding quoting more than the key it
  checks. Fix: requirement 7 now limits reads and quotes to the checked keys.
- SEC-001: no finding. Requirement 10 rules out opening `.env`. Checking that an
  Evidence path exists is a stat, not a read.
- DATA-001: no finding. Requirement 10 rules out network calls, and nothing new
  receives data.
- DEP-001: no finding. The design uses PyYAML and pytest, which are already pinned,
  and adds nothing.
- Not touched: TOOL-001, FS-001, SBX-001. The spec changes nothing in the product
  agent. No rule conflicts with another.

**`governance/rules.yaml`:**

- **GOV-002.** The script and skill are read-only and write no protected path. New
  files go in `scripts/`, `tests/governance/`, `.claude/skills/` and `README.md`,
  none of them protected. The change adds no rule or control, so it needs no
  proposal.
- **GOV-004 and GOV-007.** Work on the branch `feature/governance-check`, with
  `Governance:` and `Plan: 202612042225TW` trailers.
- **SCOPE-001 and SCOPE-002.** The plan's `scope_paths` are the five files in the
  design table, plus `docs/execution-plans/**`.
- **EVID-001.** The script never edits or summarises the ledger. It reports stale
  evidence for the owner to fix.
- **COST-001.** No paid-model calls. The script's pytest run excludes
  `-m integration`, and the unit-test network guard still applies to the new tests.
- **GOV-003.** Untouched, but the script's rule comparison reads the same fields
  `test_rules.py` checks.
- **QUAL-001.** Untouched. No quality score changes in this change.

**`docs/records/security.md`:** the change touches no data, secrets or access. It
reads repo files and git objects only, and sends nothing anywhere.

**`app/AGENTS.md`:** not applicable, since nothing in `app/` changes.

## Concerns

1. **Owner-approved relaxations keep reporting.** Every weakening since the baseline
   is `fail`, including those the owner applied on purpose. They keep failing until
   the owner passes a newer `--since`. The report names the commits, plans and pull
   requests behind each finding, and the skill says whether the change is defensible,
   so a deliberate change is easy to recognise. Storing acknowledgements
   would fix this, but it brings back the snapshot that open question 2 rejected.
   A finding against `project_governance.md` doesn't respond to `--since`. It
   persists until the doc is amended through a proposal, which is how a deliberate
   change to a specified control is recorded.
2. **`main`'s history is one squashed commit.** Run without `--history`, the baseline
   is `main`'s `Initial commit`, and findings have no plans to explain them. The first
   run uses `--history chore/main-backup` instead. If the backup branch is deleted,
   only the doc comparison in requirement 8 can see weakening from before the squash.
   It covers rules, settings, hook scripts and thresholds, but not allowlists,
   `tools.yaml`, workflows or `.githooks/`. Keep the backup branch for as long as
   this check needs it.
3. **Activating a control gains a step.** A control activated or reworded without a
   registry entry fails the unit tests in `checks.yml`. This is deliberate, because it
   is the "not overlooked" guarantee. `governance/README.md`'s change process
   doesn't mention it, and that file is protected. The test's failure message says
   what to add. A governance README line can follow as a proposal if the owner wants
   one.
4. **The first run will fail on stale evidence.** Four ledger rows cite
   `proposals/0001/.github/workflows/governance.yml`. That file now lives at
   `.github/workflows/governance.yml`, because proposal 0001 was applied. The rows
   are GOV-004 CI, SEC-002 gitleaks, DEP-001 audit, and the first half of SCOPE-002
   CI. Evidence is the owner's record (EVID-001), so the plan lists correcting these
   rows as an owner action and does not edit the ledger.
5. **Running the cited tests takes time.** Each run executes the tests the ledger
   cites, mostly `tests/governance/test_hooks.py`, which builds temporary git repos.
   This is free but may take tens of seconds.
6. **The registry duplicates some of `test_settings.py`.** For example, the
   deny-rule and hook-wiring assertions appear in both. The overlap is deliberate: the
   tests prove the settings at commit time, and the check proves the live clone,
   including local settings and `core.hooksPath`.
7. **The severity table is coarse.** Fixed rules can misrank a finding. For example, a
   `medium` threshold relaxation can matter more than its row suggests. The skill's
   **Worth fixing?** verdict is where judgement corrects for this, but it never
   changes the script's severity, so the deterministic ranking stays reproducible. If
   a row proves wrong in use, change the table in a later plan.
8. **The two histories can drift apart.** Once this branch changes a file the
   backup doesn't have, `--history chore/main-backup` no longer covers that file.
   The script lists such files, so the gap is visible. It can't attribute a finding
   in them, because no single history covers them.
