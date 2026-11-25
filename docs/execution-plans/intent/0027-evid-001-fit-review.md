# Intent 0027: make EVID-001 fit this project

Author: Claude, drafted for the owner
Status: accepted
Accepted by: Thomas Wilkinson, 2026-11-25

<!-- Copy to docs/execution-plans/intent/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts the spec. -->

## Problem

EVID-001 (`governance/rules.yaml`) says evidence is kept and attributable for
`retention_days` (90), and is never summarised away. It has three controls:

- Governance and Plan commit trailers (S04)
- a durable session log with compaction off (S06)
- a human "evidence review each sprint (S09)", backed by `scripts/evidence_report.py`
  and logged in `docs/records/evidence_review.md`

The first two enforce the rule. The third doesn't fit this project (Linear TMW-11):

- **No sprint ever comes due.** There is one owner and no sprints. The only review, on
  2026-11-11, covered two product-agent runs. About 98 commits and plans 0004 to 0026
  have landed since, with no second review, yet the ledger says the control is `active`.
- **The report has nothing to judge.** Run on 2026-11-25, it gives:
  - counts of commits, plans, ledger rows and transcripts, whose real checks
    (`check_trailers.sh`, `check_chain.py` and the scope check) already run in CI
  - 9 product-agent sessions with 7 tool decisions, all `allowed`, and no
    confirmations
- **A threshold on it would never fire, or always fire.** An approval rate can't be
  measured with no confirmations. "A rule never triggered" would flag almost every
  rule, because hook denials aren't logged and product-agent sessions aren't tied to
  plans.
- **Its one useful finding was a bug.** The 2026-11-11 review found a tool call with no
  logged decision. A unit test catches that kind of bug better than a review.

Learning from evidence becomes possible once the deployed product agent has a real
workload and its metrics have a baseline. That is stage 6 (Linear TMW-20, play 13), which
already plans deterministic breach detection and the triage of what it finds.

The 90-day retention doesn't match the repo either. Claude Code deletes local
transcripts after `cleanupPeriodDays`, 30 days by default, and the CI workflows keep
their reports for 90 days only to match `retention_days`. The owner has decided that
30 days is enough.

## Proposed outcome

- **EVID-001 loses its S09 control, with no replacement.** The rule and its trailer and
  session log controls don't change.
- **The review's machinery is deleted:**
  - `scripts/evidence_report.py` and `tests/governance/test_evidence_report.py`
  - `docs/records/evidence_review.md`, whose one review stays in git history
  - the S09 ledger row, and every reference to the review or the report
- **Stage 6 takes on learning from evidence.** Its handover section says so, and the
  GOV-006 tech-debt row, which waited on the review to spot drift in long sessions,
  points at stage 6.
- **Retention is 30 days throughout:**
  - `retention_days` in `governance/thresholds.yaml`
  - `retention-days` in the CI workflows
  - `cleanupPeriodDays: 30` in `.claude/settings.json`, so a user setting can't change it
- **The bootstrap instructions match,** so a re-run doesn't put the review back.

## Affected users and systems

- **The owner:** holds no evidence reviews. Applies the proposals.
- **Proposals (GOV-002):**
  - `governance/rules.yaml`: EVID-001 without the S09 control
  - `governance/thresholds.yaml`: `retention_days: 30`
  - `.claude/settings.json`: `cleanupPeriodDays: 30`
  - `.github/workflows/`: `retention-days: 30` in `governance.yml`, `ai-review.yml` and
    `scheduled-scans.yml`
  - `AGENTS.md`: the layout lines that name the evidence review and the evidence report
  - `docs/bootstrap-implementation/project_governance.md`: S09, and its copies of the
    rule and thresholds
  - `docs/bootstrap-implementation/agent_governance.md`: A05 and "After the run",
    which run the evidence report and hold the first review
- **Unprotected files:**
  - the deletions listed under "Proposed outcome"
  - `docs/records/governance_activation.md`: the S09 row
  - `docs/records/quality_score.md`: the Evidence row links the report, and level 5
    names evidence reviews
  - `README.md`: the lines on the first evidence review and on the report
  - `docs/bootstrapper_tech_debt_tracker.md`: the GOV-006 row and the EVID-001 retention row
  - `docs/execution-plans/handover.md`: stage 6
  - `docs/diagrams/governance_controls.svg`: redrawn without the review control
- **Linear:** a comment on TMW-11 with the outcome, then close it.
- **Not affected:** the product agent in `app/`.

## Constraints

- **GOV-002:** protected files go through `proposals/0027/`.
- **GOV-006:** one plan, one session. Stage 4 moves to plan 0028.
- **COST-001:** no paid calls.
- **Milestone 1 closes on 2026-11-29.** The change is mostly deletions and proposals.
- **The activation check:** `scripts/check_activation.py` refuses a proposal that
  removes a control. It checks activation proposals only and doesn't run in CI. The
  owner applies this change as an ordinary governance change.
- **The ledger:** the ledger test, the quality score test and `scripts/arm_governance.py`
  may expect the S09 row or the report. Their tests must still pass.

## Open questions

All decided by the owner on 2026-11-25:

1. **`docs/records/evidence_review.md`:** deleted. Git history keeps the one review.
2. **`cleanupPeriodDays: 30`:** set explicitly, though it's the default, so a user
   setting or a change to the default can't change it.
3. **The EVID-001 retention row in the tracker:** kept, with 30 days, and closed by the
   `docs/records/security.md` sign-off as now.
4. **Quality score level 5:** "Proven in real use, and improved through evals or breach
   findings".
5. **The diagram:** redrawn in this plan, so that EVID-001 shows two controls and the
   layout has no gap where the review was. A label edit alone isn't enough.
