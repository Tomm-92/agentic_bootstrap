# Spec 0027: make EVID-001 fit this project

Intent: [0027-evid-001-fit-review](../intent/0027-evid-001-fit-review.md)
Status: accepted
Accepted by: Thomas Wilkinson, 2026-11-25

<!-- Copy to docs/execution-plans/spec/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts plan mode. -->

## Requirements

The intent's open questions were settled by the owner on 2026-11-25. Protected files
change only through `proposals/0027/`, at the same relative path (GOV-002).

### The rule

1. In `governance/rules.yaml`, EVID-001 has two controls: the commit trailers (S04)
   and the durable session log (S06). The `evidence review each sprint (S09)` control
   is removed. The rule's other fields don't change.
2. `docs/bootstrap-implementation/project_governance.md`'s copy of the rule
   matches requirement 1.

### Retention

3. `governance/thresholds.yaml` has `retention_days: 30`. Its comment still names
   transcripts, sessions, traces and reports.
4. Every `actions/upload-artifact` step in `.github/workflows/` (`governance.yml`,
   `ai-review.yml` and `scheduled-scans.yml`) has `retention-days: 30`.
5. `.claude/settings.json` has `"cleanupPeriodDays": 30` at the top level.
6. A test in `tests/governance/test_settings.py` checks that `cleanupPeriodDays` and
   every workflow's `retention-days` equal `retention_days` in `thresholds.yaml`. The
   workflows' comments already claim they match, and this makes the claim checked.
7. `project_governance.md`'s copy of `thresholds.yaml` says 30, and
   `docs/records/security.md`'s retention item says 30.

### Deletions

8. These are deleted:
   - `scripts/evidence_report.py`
   - `tests/governance/test_evidence_report.py`
   - `docs/records/evidence_review.md`
9. The S09 EVID-001 row is removed from `docs/records/governance_activation.md`.
10. After the change, `git grep -n -i "evidence review\|evidence_review\|evidence_report"`
    finds matches only in completed plans, intents and specs, and in
    `docs/execution-plans/handover.md` where it records this decision.

### References

11. `docs/records/quality_score.md`:
    - level 5 reads "Proven in real use, and improved through evals or breach findings"
    - the Evidence row links only evidence that still exists, so
      `test_every_score_above_one_has_existing_evidence` passes. If removing the report
      leaves too little evidence for a score of 3, the score drops.
12. `README.md` drops the "hold the first evidence review" step and the sentence about
    `scripts.evidence_report`. The security sign-off step stays.
13. `AGENTS.md` (by proposal): the layout lines for `records/` and `scripts/` no longer
    name the evidence review or the evidence report.
14. `project_governance.md` (by proposal):
    - its S09 drops the `evidence_review.md` and `evidence_report.py` build items and
      their acceptance criteria
    - its text on when the first evidence review happens is removed
    - its tech-debt rows match requirement 16
15. `agent_governance.md` (by proposal):
    - A05 drops its `evidence_review.md` and `evidence_report.py` build items, and its
      ledger note on the EVID-001 review
    - A05's agent tech-debt row about CodeGuard risk classes names stage 6, not the
      evidence review, as where candidate rules are judged
    - the owner batch no longer runs the evidence report
    - "After the run" drops step 7 and renumbers the steps after it
    - the list of existing code to reuse drops `scripts/evidence_report.py`
16. `docs/bootstrapper_tech_debt_tracker.md`:
    - the GOV-006 row closes by "Stage 6: a session-length metric with a baseline", not
      by the evidence review
    - the EVID-001 retention row stays as it is. It names `retention_days`, not a number.
17. `docs/execution-plans/handover.md`:
    - the stage 2 and stage 3 notes that name the evidence review are corrected. The
      locked-test hook now waits on an eval or an incident.
    - stage 6 says it takes on learning from evidence, and its build step 4 no longer
      names the evidence review
    - a line records this plan's decision

### The diagram

18. `docs/diagrams/governance_controls.svg` is redrawn from the proposed `rules.yaml`
    and the ledger:
    - every control in `rules.yaml` appears once, in the column for its `at`, styled by
      its type, with planned controls dashed
    - no shape is left for a control that isn't in `rules.yaml`
    - the header counts of rules, active controls and planned controls match
      `rules.yaml`
    - the rows below a band whose height changed are moved to fit, with no overlaps
19. The plan records the counts and a check of each rule's controls against the SVG.

### Linear and checks

20. Linear TMW-11 gets a comment with the outcome and a link to the plan. The owner
    closes it.
21. ruff, vulture, mypy and the unit tests pass, including the governance tests run
    against the proposed files once the owner applies them.

### Automatic activation check (added by this spec)

The owner asked, on 2026-11-25, that the activation check run without anyone
remembering to run it. Today `scripts/check_activation.py` runs only inside particular
bootstrap steps.

22. `scripts/check_activation.py` gains a function, `activations(current, proposed,
    ledger)`. It matches controls across the two catalogues by rule ID and `by` text,
    and returns one problem for each of these:
    - a control that is `active` in `proposed` and wasn't `active` in `current`, and
      isn't proven in the ledger, by the same test as `_proven`: a `pass` row whose
      owner check is `none` or starts with "Confirmed"
    - a control that is `active` in `current` and `planned` in `proposed`

    Rule edits, removed controls and removed rules aren't problems. The owner reviews
    them under `governance/README.md`'s change process.
23. The script's command line gains `--since <file>`. With it, the script reads `<file>`
    as the current catalogue, compares it with `governance/rules.yaml` in the working tree
    using `activations`, and reads the ledger from the working tree. Without it, the
    script behaves as now: `problems()`, the strict check that `arm_governance.py` and
    the A05 proposal rely on.
24. `governance.yml` (by proposal) gains a step on pull requests, after the chain check.
    When the range changes `governance/rules.yaml`, the step writes the base commit's
    `rules.yaml` to a temporary file and runs `check_activation.py --since` on it. It
    saves the output in the governance report, as the scope and chain steps do. When
    `rules.yaml` doesn't change, the step reports that and passes.
25. `tests/governance/test_check_activation.py` tests `activations` with:
    - a proven activation, which passes
    - an unproven activation, which fails
    - an open owner check, which fails
    - a move back to `planned`, which fails
    - a removed control, which passes
    - a removed rule, which passes
    - a rule field change, which passes
    - a new rule with an unproven `active` control, which fails
    - an active control whose `by` text changed, without a ledger row for the new
      text, which fails
26. `governance/README.md`'s change process (by proposal) says that CI runs the check on
    every pull request that changes `rules.yaml`, and that activation proposals also
    run the strict form by hand.
27. The owner's apply PR for this plan is the first proof. It removes a control and
    activates nothing, so the new step passes. The owner records the result in the plan.

## Design

**Why remove the S09 control and add nothing in its place.** EVID-001's rule is that
evidence is kept and can be attributed. The trailers and the session log enforce that.
The review was a feedback loop: it read the evidence for lessons, and it didn't enforce
the rule. The intent showed the loop has nothing to work on yet. Learning from
evidence belongs to stage 6, which brings baselines and fixed breach detection.

**The retention test (requirement 6)** is the one addition. Today the workflows say in
comments that `retention-days` matches `retention_days`, and nothing checks it. The
test reads `thresholds.yaml`, `.claude/settings.json` and each workflow's YAML, so a
future change to one without the others fails. It doesn't add a control to
`rules.yaml`.

**`cleanupPeriodDays`** is a top-level Claude Code setting. Its default is 30 days.
Project settings take precedence over user settings, so setting it here stops a user
setting from shortening it. The plan checks the key name against the Claude Code
settings docs before writing the proposal.

**Applying the governance change.** This is a rule change, so `governance/README.md`'s
change process applies. Removing a control is a relaxation, which step 3 says gets the
most scrutiny, and the owner's review provides it. `scripts/check_activation.py` doesn't
apply. It checks activation proposals, which only move control statuses, and by design
it refuses any other change, including this removal. The owner applies
`proposals/0027/governance/` with `cp`, as for any rule change, and the plan's owner
actions say so.

**Two forms of the activation check.** The strict form, `problems()`, answers "did this
activation proposal move only statuses, and is each activation proven?". It's right for
`arm_governance.py` and the A05 proposal, and it stays. The CI form, `activations()`,
answers only "is every new activation proven?", so ordinary rule changes pass. The CI
form reuses `_proven`, so the two can't disagree on what proof means.

Matching controls by `by` text means rewording an active control looks like a new
active control. That's deliberate: the ledger is keyed by the same text, so a
rewording without a matching ledger row would leave the control unproven.

The check is advisory, like the other CI checks, until branch protection exists
(tracker row). A failure shows as a failed check on the PR, and doesn't block the merge.

**The diagram is edited, not generated.** Plan 0002 drew it by hand, and nothing
generates it. Removing one box leaves the EVID-001 row's review column empty, which is
correct in the grid: other rules also have empty cells. "Redrawn" means the whole SVG
is checked against the proposed `rules.yaml`, as requirement 18 says. It isn't only a
label edit, and any drift since plan 0002 is fixed at the same time.

**Order of work.**
1. Unprotected edits and deletions.
2. The new test, which fails against the current files.
3. The proposals.
4. The owner applies the proposals in one commit, and the full suite runs.

The new test fails until the owner applies the proposals. The plan commits it with
`@pytest.mark.xfail(strict=True, reason='retention proposals not applied')`. The
owner's apply commit removes the marker. This follows the repo's failing-test-first
pattern, and the checks pass at every commit.

**Rejected options:**
- **A fixed evidence check on plan close.** The intent's second draft proposed it. Run
  against the real data, its thresholds would either never fire (no confirmations
  exist) or always fire (hook denials aren't logged).
- **Keeping `evidence_report.py` as a manual tool.** Nothing would call it, and
  `AGENTS.md` says to delete code that a change leaves unused.
- **Keeping `evidence_review.md` as a closed record.** The owner chose deletion. Git
  history keeps the one review.
- **Leaving `cleanupPeriodDays` at its default.** The owner chose to pin it.
- **Generating the SVG from `rules.yaml` with a script.** That adds a generator for a
  one-off redraw, which the code style rules out.

## Out of scope

- Expiring the session stores, the Docker volumes or CI artifacts on a schedule, and
  redacting prompts in session logs. These stay with the `docs/records/security.md`
  sign-off, as the tracker row says.
- Logging hook denials, which a future evidence metric would need. That is stage 6's
  call.
- Stage 6 itself, and any breach detection.
- Changes to the product agent in `app/`.
- Changing the strict form, `problems()`, to accept removed controls.
- A control in `rules.yaml` for the new CI step. It would start `planned` and need its
  own activation once the step has run. A later plan can add it.
- Running the activation check in a local git hook. CI covers every PR. A local hook
  would only add a second place to keep in step.

## Policies checked

`spec-security` report:

- DATA-001: no finding. No new exporter, endpoint or service receives prompts,
  sessions, traces or outputs. Retention gets shorter, so stored prompts are held for
  less time. The spec doesn't rely on the planned ORR sign-off: expiry and redaction
  stay deferred to it, as they already are.
- SEC-002: no finding. No credential is added or moved. The workflow edits change only
  `retention-days`. Applying them edits `ai-review.yml`, the workflow a same-repo PR can
  use to reach the API key (tracker row), but that PR is the owner's own, and the key's
  handling doesn't change.
- SEC-001: no finding. Nothing reads, loads or logs a `.env` file. The new test reads
  `thresholds.yaml`, `.claude/settings.json` and the workflows.
- DEP-001: no finding. Nothing is added. The test parses YAML with PyYAML, already
  pinned in `requirements-dev.lock` (6.0.3) and used by other governance tests. The new
  activation step runs the repo's own script with the existing `.venv`, and needs no
  new action, tool or secret.
- Not touched: TOOL-001, FS-001, SBX-001. No two rules conflict.

Other rules in `governance/rules.yaml`:

- **EVID-001:** the rule and its two enforcing controls stay. Retention drops to 30
  days throughout, by the owner's decision. Requirement 6 tests that it is consistent.
  No evidence that exists today is deleted by this change. Only the review's record
  and tooling go, and git history keeps them.
- **GOV-002:** every protected file changes through `proposals/0027/`:
  - `governance/rules.yaml` and `governance/thresholds.yaml`
  - `.claude/settings.json`
  - the three workflows, and the new activation step in `governance.yml`
  - `governance/README.md`
  - `AGENTS.md`
  - `project_governance.md` and `agent_governance.md`
- **GOV-003:** the S09 control is removed, not weakened in place. The rule keeps
  a `because`, and still has a deterministic control at each point it applies
  (commit and runtime).
- **GOV-004:** commits carry the Governance and Plan trailers. The owner's apply commit
  changes the governance hash.
- **GOV-005, GOV-006:** applying the change moves the hash. Product-agent sessions halt
  on the change, and coding sessions start again, as designed. The build finishes in
  this plan's session before the owner applies anything.
- **QUAL-001:** the quality score links only evidence that exists (requirement 11).
- **SCOPE-001, SCOPE-002:** `scope_paths` cover every edited and deleted file, including
  the paths the owner's apply commit touches.
- **COST-001:** no paid calls.
- `docs/records/security.md`: the retention item changes to 30 days. Data handling
  doesn't change otherwise.
- `app/AGENTS.md`: not applicable. `app/` doesn't change.

## Concerns

1. **Removing a control relaxes EVID-001.** `governance/README.md` says this gets the
   most scrutiny. The case for it is in the intent: the control never fired, and it had
   nothing to judge. The rule keeps a deterministic control at each point it applies.
2. **Retention shorter than the gap between releases.** At 30 days, an incident found
   more than a month after the session that caused it has no transcript left. The owner
   accepted this. `docs/records/security.md`'s incident step already says to copy the
   stores first.
3. **No feedback loop until stage 6.** With the review gone, nothing reads the
   product-agent evidence for lessons until stage 6 is unblocked, which is after
   deployment (M2). Stage 4's evals and the PR review cover the build side meanwhile.
4. **Quality score.** If the Evidence area keeps only the plugin tests as evidence, a
   score of 3 may overstate it. The plan proposes the score, and the owner decides.
