# Telemetry stack

The local stack that records what the product agent does in each session: which model
and tool calls it made, what the governance layer decided, and what each call cost.

![Telemetry data flow from the agent to the collector, then to Tempo, Prometheus and Loki, and Grafana](observability.svg)

The source of truth is the code and config below. This page copies facts from them, so
check them when it and they disagree:

- [`ARCHITECTURE.md`](../ARCHITECTURE.md), "Telemetry invariants": the required span
  attributes (OBS-001)
- [`app/governance.py`](../app/governance.py): `GovernancePlugin`, which sets them, except
  the `sandbox` failure source, which `run_verify` sets in
  [`app/agent.py`](../app/agent.py)
- [`collector.yaml`](collector.yaml): where each signal goes (DATA-001)
- [`alerts.yaml`](alerts.yaml): the alert rules

## What is observed

### Spans (Tempo)

| Span | Carries | Lets you answer |
| --- | --- | --- |
| Every model and tool span | `session.id`, `user.id`, `governance.sha`, `guardrail.result` | Which session and user made this call, under which rules, and what the guardrail decided |
| Every model and tool span, once a request is approved | `intent.sha`, `work_item`, `verify.gate`, `verify.findings.<severity>` | Which approved request and report this call was for, and whether the report had passed verification |
| `governance.model_call` | `model.id`, `tokens.input`, `tokens.output`, `latency.ms` | Which model ran, what it cost in tokens and how long it took |
| `execute_tool <name>` | `tool.name`, `tool.tier` | Which tool ran, and at what tier in `governance/tools.yaml` |

`guardrail.result` is `allowed`, `denied`, `waiting` (a confirmation is pending),
`confirmed` or `rejected` on tool spans, and `allowed` or `refused` on model spans.

`verify.gate` is `pass`, `acknowledge`, `block` or `none`. There is one
`verify.findings.<severity>` count for each severity in `governance/thresholds.yaml`. Both
hold the report's state when the call starts, so `run_verify`'s result shows from the next
span. Before a verify and after a write, the gate is `none` and the counts are 0.

On an error, a span also carries `failure.source`, so a failure is attributed rather
than guessed at:

| Value | Set when |
| --- | --- |
| `model` | The model call raised an error |
| `harness` | The model's response had no token count |
| `tool` | The tool raised an error |
| `policy` | A tool was denied, or the session was over its token budget |
| `sandbox` | `run_verify` got no gate, because `scripts/verify.sh` failed or left no readable summary |

### Metrics (Prometheus)

The collector sends metrics to Prometheus over OTLP, which renames them: dots become
underscores and counters gain `_total`. So `governance.tool_calls.blocked` is queried as
`governance_tool_calls_blocked_total`. `run_verify` emits `governance.verify.runs`, and
`GovernancePlugin` emits the rest.

| Metric | Lets you catch |
| --- | --- |
| `governance.tool_calls.blocked` (`tool.name`, `rule`) | Which rule is blocking which tool, and how often |
| `governance.confirmations` (`outcome`: asked, approved, rejected) | Whether confirmations still get read, or are approved on reflex |
| `governance.budget_refusals` | Sessions stopped by `session_token_budget` |
| `governance.session_tokens` (gauge, `session.id`) | Sessions heading for their budget |
| `governance.verify.runs` (`gate`, `first_pass`) | How often a report passes on its first run. A run whose sandbox failed isn't counted |

### Alerts (Prometheus)

| Alert | Fires when | Suggests |
| --- | --- | --- |
| `BlockedToolCallsRising` | Blocked calls in the last hour more than doubled on the same hour yesterday, and are over 5 | The agent is trying something new that policy refuses |
| `ApprovalRateNearTotal` | Over 95% of at least 20 confirmations in a day were approved | Consent fatigue: confirmations are no longer read |
| `SessionTokenSpike` | A session has used over 150,000 tokens, 75% of `session_token_budget` | A run is looping or reading too much |
| `FirstPassVerifyRateDrop` | The share of first verify runs that pass fell below 80% of the day before's, with at least 10 first runs in the day | A prompt, model or rule change made the reports worse |

There is no Alertmanager, so alerts notify nobody. See them at
<http://localhost:9090/alerts>.

The alerts that count events miss the first count of each process, so sessions run one per
process, such as with `scripts/local_session.py`, may never set them off
([tech-debt tracker](../docs/bootstrapper_tech_debt_tracker.md)).

### Logs (Loki)

ADK's own GenAI log events for each model call. Each carries the trace ID of the call
that emitted it.

## How it works

1. `adk web` sets up OpenTelemetry exporters once, at server start, and only when an
   `OTEL_EXPORTER_OTLP_*` variable is already in its environment (`_setup_telemetry` in
   `google/adk/cli/api_server.py`). The agent's `.env` is loaded later, so it cannot
   carry the variable.
2. `GovernancePlugin` opens a `governance.model_call` span around each model call, adds
   attributes to ADK's `execute_tool` span on each tool call, and records the metrics
   above, except the one `run_verify` records. ADK emits the log events.
3. Everything goes over OTLP/HTTP to the collector on port 4318. The collector batches
   it and runs one pipeline per signal: traces to Tempo, metrics to Prometheus and logs
   to Loki. Its exporters must match `telemetry_exporters` in
   `governance/allowlists/services.yaml` (DATA-001, tested by
   [`tests/governance/test_observability.py`](../tests/governance/test_observability.py)).
4. Grafana reads all three stores. Its datasources and the Governance dashboard are
   provisioned from [`grafana/`](grafana/).

Every port is bound to 127.0.0.1, and every image is pinned to a version.

## Running it

Run docker from your own terminal: the Claude Code sandbox blocks it.

One-time setup:

1. Add this line to `~/.zshrc`, then open a new terminal:

   ```sh
   export OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318
   ```

   Check it in the terminal that will run `adk web`:

   ```sh
   echo $OTEL_EXPORTER_OTLP_ENDPOINT
   ```

   It prints `http://localhost:4318`. Terminals opened before the edit, including VS
   Code's integrated terminal, don't have it until you reopen them. `adk web` started
   from one of them sends no traces and gives no warning.

2. In Docker Desktop's settings, turn on "Start Docker Desktop when you sign in".
3. Start the stack:

   ```sh
   docker compose -f observability/compose.yaml up -d
   ```

Every service has `restart: unless-stopped`, so from then on the stack starts whenever
Docker does. It stays down only after `docker compose stop` or `down`, until you start
it again. While it runs it holds memory between sessions.

To check, restart Docker Desktop, then, without running `up`:

```sh
curl -s localhost:3200/ready
```

It prints `ready`.

The stack is the Compose project `agentic_bootstrap-observability`, with its own
volumes. Only one stack can hold its ports (4317, 4318, 3000, 3100, 3200, 9090). If `up`
fails with "port is already allocated", another stack holds them, for example one from
another project with the same setup. Stop that stack first.

If the endpoint is set but the stack is down, the exporter logs connection errors, the
session still runs, and its telemetry is lost.

Check it is up:

```sh
curl -s localhost:3200/ready
```

### Finding a session's trace

1. Run `adk web .` and send a message. Note the session ID in the web UI.
2. Open Grafana at <http://localhost:3000>. The first login is admin/admin.
3. For an overview, open Dashboards → Governance. Its "Recent traces" panel lists the
   latest traces.
4. For one session, open Explore, choose Tempo, and search with TraceQL:

   ```text
   { span.session.id = "<session ID>" }
   ```

5. Open the trace. Each `governance.model_call` and `execute_tool` span shows the
   attributes above. Look for `failure.source` on any span that errored.

## Telemetry from build sessions

The stack also records the Claude Code sessions that run the `/agent-builder` skill, so
you can see where a run spends cost, tokens and time. Open Dashboards → Build telemetry and choose a `build.run`.

**The launcher.** Claude Code ignores OpenTelemetry variables in the repo's
`.claude/settings.json`, so they have to be in its environment when it starts. Start the
design session with `scripts/build_session.sh design`, and the build session with
`scripts/build_session.sh build`, instead of plain `claude`. Any further arguments go to
`claude`. The launcher:

- sets, for that process only, `CLAUDE_CODE_ENABLE_TELEMETRY=1`, OTLP/gRPC export to
  `localhost:4317` with cumulative temporality, `OTEL_METRICS_INCLUDE_ACCOUNT_UUID=false`,
  and `OTEL_RESOURCE_ATTRIBUTES=build.run=<run>,build.session=<design|build>`;
- unsets `OTEL_LOG_USER_PROMPTS`, `OTEL_LOG_TOOL_DETAILS`, `OTEL_LOG_TOOL_CONTENT`,
  `OTEL_LOG_ASSISTANT_RESPONSES` and `OTEL_LOG_RAW_API_BODIES`, so prompts, tool inputs
  and replies stay out;
- names the run: a design session starts `run-<UTC yyyymmddHHMM>`, and a build session
  continues the newest run in `output/build-telemetry/runs.jsonl`. Give a label as the
  second argument to choose your own, such as `scripts/build_session.sh design baseline`;
- refuses to start when the collector doesn't answer on `127.0.0.1:4318`. Pass
  `--no-collector` as the second argument to run a session unmeasured;
- when a measured session exits, waits 10 seconds for the collector, writes the run's
  report (see "The report" below), and exits with `claude`'s own status.

It needs `curl` and `jq`. Starting it is a paid run, so agents may start it only in
manual mode, after a permission prompt (COST-001).

**The collector drops your identity.** Claude Code tags every signal with `user.email`,
`user.id` and `organization.id`, and the collector deletes those and `user.account_uuid`
before export. Data stored before plan 202612222048TW still has them.

**Your user settings can turn content logging back on.** `env` in
`~/.claude/settings.json` is applied after launch. Don't set any `OTEL_LOG_*` variable
there, or full prompts and commands reach Loki.

**The gate.** `governance_gate.sh` blocks the prompts of a design or build session
started without the launcher: a prompt containing `/agent-builder design`, or any prompt
on a `governance/agent-build-*` branch. Other sessions need no launcher. The gate
guards against forgetting, not against you: it checks the marker
`BUILD_TELEMETRY_RUN`, which the launcher sets, because hooks can't see `OTEL_*`.

**Phases.** When a subagent finishes, `.claude/hooks/build_phase.sh` records its phase
in `output/build-telemetry/phases.jsonl` and sends it to Loki as `service.name =
build-phase`. The phase is a `Phase: <label>` line in the subagent's prompt, else the
first part ID (`A01` to `A05`) in it, else the subagent's type. Nothing else from the
prompt leaves the hook. The dashboard joins these records to Claude Code's events on
`agent_id`. Work outside subagents shows in the "Design and orchestration" panel,
split by `build.session`.

**Commits.** Every commit of a run carries a `Phase: <label>` trailer, next to
`Governance:` and `Plan:`, so the report can count commits and changed lines by phase.

**Files.** In a measured session, `.claude/hooks/build_files.sh` records each Read,
Write and Edit in `output/build-telemetry/files.jsonl`: the time, the session and tool
use IDs, the tool, and the path relative to the repo (`<outside>` for a path outside
it). It records no content. The report joins these to Loki's `tool_result` events on
`tool_use_id`, for the bytes each file returned.

**The report.** `.venv/bin/python scripts/build_report.py <run>` writes
`docs/records/builds/<run>.md`: cost and tokens by session and by phase, the 20 files
with the most bytes read, the design milestones, your prompts and the permission prompts
you answered, commits by phase, and tool failures. It reads Loki one hour at a time from
the run's first launch, no further back than `retention_days`, and stops rather than
report low figures if an hour reaches Loki's 5,000-event limit. It holds no prompt text,
no session or agent IDs and no personal fields. The launcher runs it on every measured
exit, so the last exit leaves the whole run; if it fails, the launcher prints the command
to run it again. Commit the report with the final proposal.

`cost_usd` is Claude Code's estimate, not your bill. It is fine for comparing phases and
runs. The run totals also come from Loki's events, because Prometheus's counters reset
when a session is relaunched.
