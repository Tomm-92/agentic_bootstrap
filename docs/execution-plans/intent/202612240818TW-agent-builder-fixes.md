# Intent 202612240818TW: agent-builder-fixes

Author: Claude Code, for Tom Wilkinson, from the rows of
`docs/bootstrapper_tech_debt_tracker.md` that name plan 202612231702TW, or are dated
2026-12-24
Status: accepted
Accepted by: Thomas Wilkinson, 2026-12-24

## Problem

The first agent-builder run (`docs/records/builds/run-202612231656/`) ended with an agent
and a final proposal reported as finished. Neither was.

**The build doesn't check its own result:**

1. Code review isn't part of it. One review after the build found six bugs that every check
   had passed, two of them in controls the proposal made `active`.
2. It never tests its final proposal as applied. Applying it would have failed a unit test.
3. Nobody independent reviews the final proposal before the owner.

**Its requirements have gaps:**

4. `agent_governance.md` leaves out four cases its own design creates: what an executor sees
   after a confirmation, which findings a confirmation accepts, a stale review, and a
   sandbox that hangs. The next agent would probably have the same bugs.
5. Nothing says an activated control needs a `REGISTRY` entry in
   `scripts/check_governance.py`.
6. A step's file list covers the tests that read a changed file, but not the scripts. `A04`
   also leaves out `observability/README.md`, which describes the telemetry it adds.
7. The evals workflow's secret has no fixed name, and `README.md` named one that turns on a
   different paid workflow.
8. The final report left out nine of the ten weakenings the owner must accept.

**A discarded agent's records are lost.** They reach `main` only if its branch merges:

9. The report, raw telemetry and lessons of run-202612231656 were archived by hand. Loki
   keeps events on one Mac, and the report looks back only 30 days.

**A coding session's limits are wrong:**

10. The paid-command guard refuses free sandbox tests outside manual mode, and misses a paid
    command inside quotes or built by a script. It also refuses commands that only name a
    paid one, such as `git add` or `grep` on the eval script.
11. A session's shell can read almost everything the user can. On 2026-12-24 a scan with an
    empty variable started on `/`, and was stopped in `/Applications`.
12. The governance hash is checked only when the owner sends a message. Within one turn, a
    session can switch to a branch with other rules, commit there and switch back unseen.

## Proposed outcome

- Every build step's code is reviewed by someone other than its author before the next step
  starts, and the whole branch before the final records. A confirmed bug gets a failing
  test and a fix.
- No control is reported as proven while a confirmed bug against it is open.
- A build can't report its final proposal as finished until every check passes with it
  applied, and an independent review's findings are fixed or reported.
- The requirements cover the four cases, each with a test.
- A step's file list names every test, script and page that depends on a file it changes.
- The requirements, the owner's steps and the workflow name the same evals secret, and the
  final report lists every weakening.
- Every build's report, raw telemetry, design documents and outcome reach `main`, whether
  its agent is kept or discarded.
- Free tests that need Docker run without a paid command's approval, and so does a command
  that only names a paid one. A paid call from a coding session fails without the owner's
  approval, however the command is worded.
- A coding session can read only this repo and what its tools need.
- A coding session can't edit or commit under a governance hash other than the one it
  started with, at any point in a turn. It can always switch back.

## Affected users and systems

- **The owner,** who applies proposals, runs the owner batch and decides an agent's fate.
- **The agent-builder:** `SKILL.md`, `step.md` and `agent_governance.md`.
- **Build telemetry:** `scripts/build_session.sh`, `scripts/build_report.py` and
  `docs/records/builds/`.
- **Session limits:** `branch_guard.sh`, `governance_gate.sh`, their reference copies in
  `project_governance.md`, `.githooks/`, `.claude/settings.json`, and the hooks' tests.
- **Test selection:** `pytest.ini` and its copy in `codequality.md`.
- **Not affected:** the product agent in `app/`.

Two rows added to the tracker with these are out of scope, and stay there:

- **Counter alerts that miss a process's first count.** A separate small fix in
  `observability/alerts.yaml`.
- **No confirmation flow in `app/server.py`.** It needs its own intent, before any agent with
  a `confirm` tool can be deployed.

## Constraints

- Most of these files are protected, so they change through a proposal (GOV-002).
- No paid command loses its guard or its ask rule (COST-001).
- The guard and its reference copy change together, or `/governance-check` reports drift.
- Archived telemetry holds no prompt text, personal fields or secrets (DATA-001, SEC-001).
- The work has its own `governance/` branch (GOV-007), and makes no paid call.
- This plan's own proposal is tested as applied, as it will require of others.

## Open questions

1. **One plan or two?** Recommend two: the agent-builder and its telemetry (1 to 9), then
   the session limits (10 to 12). They touch different files, and the limits need testing
   against every hook and tool.
2. **How deep is each review?** Reviews cost money in every step. Recommend one read-only
   subagent for each step's diff, and a fuller review of the whole branch before `A05`. The
   spec sets a budget, using this run's review cost as a guide.
3. **Who writes the archive to `main`?** An agent's branch may never merge. Recommend that
   the launcher exports the raw data at each exit, and the last step prepares a separate
   `docs/` branch for the owner.
4. **Does raw telemetry belong in git?** This run's is under 0.5 MB compressed. Recommend
   yes, with a size limit in the spec.
5. **How does a coding session lose access to `ANTHROPIC_API_KEY`?** Claude Code may use it
   to sign in. Recommend that the spec checks this, then removes the key from the commands
   a session runs, not from the owner's terminal.
6. **Should CI run the free Docker tests?** Recommend yes. It costs no model credits, and
   the owner wouldn't need their terminal for them.
7. **Should the guard also look inside `sh -c` and `bash -c`?** Recommend yes, as a second
   layer. Question 5 is the real protection, because text matching can always be evaded.
8. **How does the commit hook know a session's starting hash?** The owner's own commits have
   none, and must still pass. Recommend that the spec finds a marker only a coding session
   has, and that a commit without it is left alone.
