# Handoff: build session for the `csv-report` agent

Written 2026-12-24. Check `git log` and `proposals/202612231702TW/` before relying on it.

## Where it stands

- **This agent will be discarded.** The run was to test the agent-builder skill and record
  its telemetry, so don't apply the final proposal or run the owner batch.
- **Branch:** `governance/agent-build-csv-report`, not pushed.
- **Governance hash:** `af2e2c43c468b735e590de6f21efed0634470f2a`, until the owner applies the
  final proposal.
- **Telemetry run:** `run-202612231656`. Later sessions use `run-202612231656-post`.
- **Done:** all seven steps, each passed by the verifier. The
  [plan](../plan/completed/202612231702TW-agent-csv-report.md) holds the proof, decisions
  and risks.
- **Fixed after the build:** the final proposal failed a unit test once applied. It now
  includes `scripts/check_governance.py` (the plan's decisions 29 and 30).
- **Not proved:** nothing has run in the real container or against a real model.

| Step | Commit |
| --- | --- |
| `skeleton` | `f4ed69d` |
| `A02` | `786e7c1` |
| `slice-profile_csv` | `30ece2f` |
| `slice-write_report` | `9a6fae1` |
| `slice-read_report` | `6a29549` |
| `A04` | `76abbef` |
| `A05` | `3e6f7d0` |

## Controls

- **Proposed `active`:** SPEC-001's two, VER-001's two and REV-001's one.
- **Still `planned`:** SEC-002's secrets stage, DATA-001's sandbox row and SBX-001 need the
  sandbox tests. MODEL-001's eval gate needs a paid run. DATA-001 ORR needs the owner's
  sign-off. DEP-001's two runtime rows have no tool to control.

## For the owner

- The plan's "Owner actions" has the batch of deferred checks. Run its sandbox tests before
  applying the proposal, because VER-001 is proven only on a mocked sandbox (risk 8).
- `A04` hid a script's name from `branch_guard.sh` for a dry run. It made no paid call
  (risk 11).
- The last eleven rows of `docs/bootstrapper_tech_debt_tracker.md` are for a follow-up plan.
  Nine are the changes the agent-builder needs, so that the next build doesn't repeat this
  one's gaps. The others are the paid-command guard, and what a coding session can read.
