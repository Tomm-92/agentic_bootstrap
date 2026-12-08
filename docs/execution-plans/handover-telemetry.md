# Handover: build telemetry (plan 202612042212TW)

Session ended 2026-12-08, under governance hash
`9c99874943468e8e866131985c3c80a664702b7c`, which this work didn't change.

This file covers the build-telemetry work only. The wider goal, turning
`agent_governance.md` into an agent-builder skill, is in
[handover-agent-gov.md](handover-agent-gov.md). Steps 1 to 5 there are done, and its
step 6 is where the owner picks up.

## Where things stand

| Item | Path | State |
| --- | --- | --- |
| Intent | `docs/execution-plans/intent/202612042212TW-build-telemetry.md` | Accepted 2026-12-04 |
| Spec | `docs/execution-plans/spec/202612042212TW-build-telemetry.md` | Accepted 2026-12-08, after two amendments (below) |
| Plan | `docs/execution-plans/plan/completed/202612042212TW-build-telemetry.md` | Completed 2026-12-08 |
| Proposal | `proposals/202612042212TW/` | Applied by the owner in `6b880eb` and deleted |
| Branch | `governance/build-telemetry`, from `main` | All commits made. **Not pushed, and no PR yet**: the owner does both |
| End-to-end check | spec requirement 18 | **Deferred** to the owner |

No plan is active. With the decision 3 skips removed, `.venv/bin/pytest -q` gives
`590 passed, 1 deselected` against the live files. Ruff, vulture and mypy are clean.

## What was built

- **`scripts/build_session.sh <design|build> [<run> | --no-collector] [claude args]`.**
  - Sets Claude Code's OTEL variables for its own process only, and unsets the five
    content-logging variables.
  - Labels the run. A build session continues the newest run in
    `output/build-telemetry/runs.jsonl`.
  - Refuses to start when the collector on `127.0.0.1:4318` is down.
- **`.claude/hooks/build_phase.sh`, on SubagentStop.**
  - Writes one phase record per subagent to `output/build-telemetry/phases.jsonl`,
    and posts it to Loki as `service.name=build-phase`.
  - The phase is a `Phase: <label>` line in the prompt, else the first `A01`–`A05`,
    else the agent type.
- **`governance_gate.sh`** blocks prompts that lack the launcher's marker,
  `BUILD_TELEMETRY_RUN`, only in design and build sessions. Those are sessions:
  - on `governance/agent-purpose`
  - under an active plan named `A00-*.md`
  - whose prompt matches `design session in .*agent_governance\.md`
- **COST-001.** `branch_guard.sh` and two ask rules treat `build_session.sh design|build`
  as a paid command.
- **`observability/grafana/dashboards/build.json`**, with a `build.run` variable read
  from Prometheus `target_info`. Its panels are cost, tokens, time, retries and failed
  tool calls by phase, design and orchestration, and totals per run.
- **Docs.** README step 5, `agent_governance.md`'s "How to run" and
  `observability/README.md`'s new "Telemetry from build sessions" section.

## Decided in this session

- **The gate is narrowed** to design and build sessions, with no activation-ledger
  condition. It turns itself off when the build merges, because the branch and plan
  A00 are gone.
- **Explicit `Phase:` labels.** A prompt for a vertical slice cites several part IDs,
  and would otherwise be counted under the first one. The hook is protected, so the
  label was added now rather than in a later proposal.
- **Comparing the baseline with the skill.** Use the same written purpose inputs and
  the same pre-build state for both runs, and trust only large differences. These are
  in handover-agent-gov.md step 6.
- **Departures from the spec**, all in the plan's Decisions:
  - The paid pattern and ask rules match `build_session.sh design|build`, not
    `*build_session*`.
  - `--no-collector` sets only the marker `none`.
  - There is no ledger row for the end-to-end check.
  - Fixture transcripts are written by the tests.
  - `test_every_hook_script_exists` looks in both `HOOKS_DIR` and the live hooks.

## Facts verified against Claude Code 2.1.332

Read from the installed binary and from this session's own subagent transcript:

- The SubagentStop input has `agent_id`, `agent_transcript_path` and `agent_type`, plus
  `session_id`.
- Every event a subagent emits, `api_request` and `tool_result` included, carries
  `agent_id` and `parent_agent_id`. Main-agent events don't.
- The transcript is `~/.claude/projects/<project>/<session>/subagents/agent-<id>.jsonl`.
  Its first line is `type: user`, with the prompt and a `timestamp`.
- `~/.claude/settings.json` has an empty `env`, and there is no
  `~/.claude/settings.local.json`. So spec concern 8 (`OTEL_LOG_*` in user settings)
  doesn't apply now.

Still unconfirmed until the end-to-end check:

- the Prometheus metric names `claude_code_cost_usage_USD_total` and
  `claude_code_token_usage_tokens_total` (concern 2)
- the Grafana joins and the Loki field names (concern 4)

## Next steps

1. **The owner pushes and opens the PR**, from the main checkout:
   `git push -u origin governance/build-telemetry`, then `gh pr create --base main`.
   A PR description was drafted in the session's last messages.
2. **The owner runs the end-to-end check** (plan Owner actions 2 and 3):
   - Start the stack: `docker compose -f observability/compose.yaml up -d`.
   - Run `scripts/build_session.sh build e2e-check`, and start one subagent.
   - In Loki, check for `api_request` events with `agent_id`, and a `build-phase`
     record with the same `agent_id`.
   - Check that the Build telemetry dashboard shows its cost under its phase.
   - Check that the Prometheus metric names match the dashboard's queries.
3. **If the dashboard is wrong**, a new session fixes `build.json` as a small plan.
   Name the plan `fix/…`, and cite this spec's concerns 2 and 4. The dashboard isn't
   protected, so no proposal is needed.
4. **Then the baseline run**, under handover-agent-gov.md step 6. After that comes
   step 7: the intent for the agent-builder skill.

## Watch out for

- **There are two worktrees.**
  - `/Users/thomaswilkinson/Projects/agentic_bootstrap` is on
    `governance/build-telemetry`.
  - `/Users/thomaswilkinson/Projects/agentic_bootstrap-findings` is on
    `fix/governance-check-findings`.

  Check which one a terminal is in before running git commands. An apply was run once
  in the wrong one, harmlessly.
- **`feature/governance-check` isn't merged into `main`.** Its skill file,
  `.claude/skills/governance-check/SKILL.md`, can be left untracked after switching
  branches, because the sandbox can't delete it. On this branch, that fails
  `tests/governance/test_skills.py`. The owner deletes it by hand.
- **The gate is now live.** A session on `governance/agent-purpose`, under plan A00,
  or opening with the design-session phrase must start with the launcher. Its prompts
  are blocked otherwise.
- **The check script prints nothing when everything passes.** To get counts for a
  plan's Proof, run `.venv/bin/pytest -q` separately.
- **Protected files.** A single Bash command that both read a protected file and
  wrote elsewhere was denied. Copy the protected file into `proposals/` with a plain
  `cp`, then edit the copy with the Edit tool.

## How to resume

Start a new session at the repo root and say:

> Read docs/execution-plans/handover-telemetry.md and continue from "Next steps".
