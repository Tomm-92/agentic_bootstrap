# Handoff: design session for the `csv-report` agent

Written 2026-12-23. Check `git log` and `proposals/202612231702TW/` before relying on it.

## Where it stands

- **Branch:** `governance/agent-build-csv-report`, not pushed.
- **Governance hash:** `998e6c18167aceb16adb10cc421c75ba7fcdf234`, until the owner applies
  the first proposal.
- **Telemetry run:** `run-202612231656`. The build session continues it.
- **Done:** the [intent](../intent/202612231702TW-agent-csv-report.md) and
  [spec](../spec/202612231702TW-agent-csv-report.md) are accepted, and the plan
  `202612231702TW` is approved and active. The backlog has four rows, and the first
  proposal is written. All are in the commit that adds this file.
- **Not started:** every build step.

The plan's "Next session" says what the owner applies and how the build starts.

## Decisions that shape the build

- `approve_intent` takes the whole request, not only a work item name, so the
  confirmation shows what is approved.
- `propose_intent` and `approve_intent` validate the request themselves. When a request
  fails validation, ADK 2.14.0 still passes the raw dict to the tool.
- `eval_runs` is 3. The skill's list of proposal files doesn't name `thresholds.yaml`, so
  the proposal adds it.
- `evals.yml` uses its own secret, `EVALS_ANTHROPIC_API_KEY`, never the existing
  `AGENT_CI_ANTHROPIC_API_KEY`.
- The dice/prime tool entries stay until the final proposal.

## For the build session

- In auto mode, `branch_guard.sh` refuses any shell command whose text contains
  `eval_pass_rate`, or the launcher followed by `design` or `build`, even inside a
  heredoc. Write such text with the Edit and Write tools, and use `git add -A`.
- Docker and paid checks are `deferred` to the owner batch in the plan's "Owner actions".

## For the owner, later

- `/governance-check` reports `eval_runs` as weakened until
  `governance/reviewed_baseline.yaml` accepts it.
- `agent_governance.md` calls the MVP deployable, but `agent_deployment.md` refuses every
  agent with a `confirm` tool or the Docker sandbox (spec, Concern 1).
