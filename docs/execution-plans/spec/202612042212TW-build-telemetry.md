# Spec 202612042212TW: build-telemetry

Intent: [202612042212TW-build-telemetry](../intent/202612042212TW-build-telemetry.md)
Status: accepted
Accepted by: Thomas Wilkinson, 2026-12-08

## Requirements

### The launcher

1. A new script, `scripts/build_session.sh <design|build> [run]`, starts an
   `agent_governance.md` session with telemetry on. It exports exactly these variables,
   then `exec`s `claude` with any further arguments:
   - `CLAUDE_CODE_ENABLE_TELEMETRY=1`
   - `OTEL_METRICS_EXPORTER=otlp` and `OTEL_LOGS_EXPORTER=otlp`
   - `OTEL_EXPORTER_OTLP_PROTOCOL=grpc` and `OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317`
   - `OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative`
   - `OTEL_METRICS_INCLUDE_ACCOUNT_UUID=false`
   - `OTEL_RESOURCE_ATTRIBUTES=build.run=<run>,build.session=<design|build>`
   - `BUILD_TELEMETRY_RUN=<run>`, the marker the gate checks (requirement 4)
2. **Content stays out.** The launcher unsets `OTEL_LOG_USER_PROMPTS`,
   `OTEL_LOG_TOOL_DETAILS`, `OTEL_LOG_TOOL_CONTENT`, `OTEL_LOG_ASSISTANT_RESPONSES` and
   `OTEL_LOG_RAW_API_BODIES`, whatever the owner's shell holds. So prompt text, tool
   inputs, tool content and assistant replies stay out of the telemetry.
3. **The run label and the stack.**
   - With no `run`, the label is the build session's label from the newest record in
     `output/build-telemetry/runs.jsonl`, for a `build` session. Otherwise it is
     `run-<UTC yyyymmddHHMM>`.
   - The launcher appends `{time, run, session}` to that file, so a design session and
     its build session share a label without the owner typing it twice.
   - Before starting, it checks the collector with
     `curl --max-time 2 http://127.0.0.1:4318`. If the collector doesn't answer, it
     exits non-zero, saying `docker compose -f observability/compose.yaml up -d`. Only
     `--no-collector` overrides this, for a run the owner chooses not to measure. The
     gate still lets that session through, but its marker is `none`.
   - It needs `curl` and `jq`, and says so if either is missing.

### The gate

4. **Only `agent_governance.md` sessions must come from the launcher.** A session is
   one when either of these holds:
   - **Build session:** the current branch is `governance/agent-purpose`, or the single
     active plan's file name starts with `A00-`.
   - **Design session:** the prompt matches `design session in .*agent_governance\.md`,
     case ignored. That is the start phrase `agent_governance.md` documents. The design
     session starts on `main`, before `governance/agent-purpose` exists, so the branch
     can't identify it.

   For those sessions, `governance_gate.sh` does this:
   - At SessionStart, on a build session's branch or plan, it reports the run label, or
     reports that the marker is missing.
   - At UserPromptSubmit, it blocks the prompt when `BUILD_TELEMETRY_RUN` is unset. The
     message names the launcher command for that session, `design` or `build`.

   Every other session, such as the tech-debt review, uses plain `claude`, and the gate
   adds nothing to it. When the build is merged, the branch and the active plan are
   gone, so the check is off without any other condition.
5. The gate checks only that the marker exists. It can't see `OTEL_*`, because Claude
   Code doesn't pass those to hooks. The launcher sets both together, which is why the
   marker stands in for them.
6. `agent_governance.md` and the root `README.md` tell the owner to start each session
   with `scripts/build_session.sh design` or `scripts/build_session.sh build`, instead
   of plain `claude`.
7. `observability/README.md` gains a section, "Telemetry from build sessions". It
   explains the launcher, the gate, the variables and the `--no-collector` override.

### Phase records

8. A new hook, `.claude/hooks/build_phase.sh`, runs on `SubagentStop`. For each
   subagent that finishes, it writes one phase record:
   `{time, session_id, agent_id, agent_type, phase, started, duration_ms}`.
9. `phase` comes from the first user message of the subagent's transcript
   (`agent_transcript_path`), taking the first of these that matches:
   1. an explicit label: a line of the form `Phase: <label>`, where the label is 1 to 40
      characters from `A-Z a-z 0-9 . _ -`, matched by `(?m)^Phase: ([A-Za-z0-9._-]{1,40})$`
   2. the first part ID that matches `\bA0[1-5][a-z]?\b`
   3. the `agent_type`, such as `verifier`

   The current `agent_governance.md` needs no label, because its part prompts already
   name the part. A later process that isn't split into A01 to A05, such as the planned
   skill's vertical slices, writes `Phase: <label>` in each subagent's prompt, so a
   prompt that cites several part IDs isn't put under the first one. The rest of the
   prompt never leaves the hook.
10. `started` is the timestamp of the transcript's first entry. `duration_ms` runs from
   there to the hook's own time.
11. The hook appends the record as one JSON line to
   `output/build-telemetry/phases.jsonl`. It also posts the record as one OTLP/HTTP JSON
   log record to `http://127.0.0.1:4318/v1/logs`, with `service.name=build-phase`, a
   2-second timeout, and every field as an attribute.
12. **The hook never affects the session.** It always exits 0 and prints nothing to
   stdout. A missing transcript, a down collector or bad input skips the post or the
   whole record. It never blocks or delays the subagent's stop beyond the timeout.
13. `.claude/settings.json` wires the hook under `SubagentStop`. Every existing rule and
   hook stays.

### Dashboard

14. A new dashboard, `observability/grafana/dashboards/build.json`, has a `build.run`
    variable and these panels:
    - **cost (USD) by phase**, from Loki: `claude_code.api_request` `cost_usd` summed
      by `agent_id`, joined to the phase records on `agent_id`
    - **tokens by phase and type**, with the same join
    - **wall-clock time by phase**, from the phase records' `duration_ms`
    - **retries by phase**, which is the phase records per phase minus one
    - **failed tool calls by phase**, from `claude_code.tool_result` with
      `success=false`
    - **design and orchestration**: cost, tokens and time for events with no
      `agent_id`, split by `build.session`
    - **total cost and tokens per run**, from Prometheus `claude_code_cost_usage_USD_total`
      and `claude_code_token_usage_tokens_total`, by `build_run`. The exact metric names
      come from the installed version. See Concern 2.
15. Phase names are `design`, `orchestration`, `A01` to `A05` (with amendment letters),
    explicit labels and agent types. Every run is comparable on the per-run totals and
    on `design` and `orchestration`. A later process, such as the planned skill, is
    comparable phase by phase only where its labels match. Its own labels, such as one
    per slice, still get their own figures on the same dashboard.

### Tests

16. The new tests are free, and make no network call. They include:
    - **The hook:**
      - an explicit `Phase:` label wins over a part ID in the same prompt
      - a label with a character outside the allowed set, or over 40 characters, is
        ignored, and the part ID or `agent_type` is used
      - the part ID when there is no label, and the fallback to `agent_type` when
        there is neither
      - exit 0 with empty stdout on a missing transcript, on bad input and with no
        collector
      - a JSONL line with every field and no prompt text
    - **The settings:** the hook is wired under `SubagentStop`.
    - **The launcher**, with `claude` and `curl` replaced by stubs on `PATH`:
      - it exports every variable in requirement 1, and unsets every one in
        requirement 2
      - it reuses the build's run label
      - it refuses when the collector is down, unless given `--no-collector`
    - **The gate:**
      - it blocks a prompt with no marker on `governance/agent-purpose`
      - it blocks a prompt with no marker when `A00-agent-purpose.md` is the active plan
      - it blocks the design start phrase with no marker on `main`
      - it lets each of those through with the marker
      - it lets an ordinary prompt through with no marker on any other branch and plan
    - **The dashboard:** `build.json` parses and has the `build.run` variable.
    - **No telemetry variables in the repo:** the repo's settings set no
      `OTEL_*` or `CLAUDE_CODE_ENABLE_TELEMETRY` variable.
17. The tests run against the proposal with `HOOKS_DIR` and `SETTINGS_PATH`, as the
    existing tests already do. `test_every_hook_script_exists` resolves the hooks through
    `HOOKS_DIR`, so it passes against the proposal before the owner applies it.

### Owner check (deferred)

18. One check proves the whole thing end to end, in the owner's terminal, with the
    stack running:
    - Run one short manual session that starts one subagent.
    - Loki holds that subagent's `api_request` events with `agent_id`, and a
      `build-phase` record with the same `agent_id`.
    - The dashboard shows its cost under its phase.

## Design

### Where the variables go

Claude Code ignores OpenTelemetry exporter variables in a repo's
`.claude/settings.json` and `.claude/settings.local.json`. So the repo can't turn
telemetry on through settings, and this is the documented behaviour. They must be in
the process environment when `claude` starts. A launcher script does that every time,
so nothing depends on the owner remembering. It sets the variables only for that
process, so other repos on the machine are untouched.

Claude Code doesn't pass `OTEL_*` variables to hooks, but it does pass the rest of its
environment. So the launcher also sets `BUILD_TELEMETRY_RUN`, and the existing session
gate refuses prompts without it in a design or build session (requirement 4). That
turns a forgettable step into an enforced one, without touching other work. The phase hook can't read the endpoint or the
run label either. It posts to a fixed local endpoint, and joins on `session_id` and
`agent_id` instead.

### How a phase is attributed

Claude Code tags a subagent's API and tool events with `agent_id`. Its metrics carry
`agent.name` but not `agent_id`. The build session's prompt for each part names the part
(`agent_governance.md`: "Its prompt names the part, plan A00 and spec A00"). The
SubagentStop input gives `agent_id` and `agent_transcript_path`, and the transcript's
first user message is that prompt. So one hook, on one event, holding no state, maps
`agent_id` to the phase.

An explicit `Phase:` line comes first, so that the phase doesn't depend on how the
current file splits its work. The planned skill builds in vertical slices, one per
tool, and each slice covers several controls. A slice's prompt can cite A01, A02 and
A04 together, and the part-ID match alone would put the whole slice under A01. The hook
is a protected path, so adding the label now saves a second proposal when the skill
arrives.

Per-phase figures come from Loki events joined to the phase records. Prometheus metrics
give only per-run and per-session totals.

### Data flow

```text
Claude Code (owner env) ──OTLP gRPC──> collector :4317 ──> Prometheus (metrics), Loki (events)
build_phase.sh (SubagentStop) ──OTLP HTTP──> collector :4318 ──> Loki (phase records)
                               └─> output/build-telemetry/phases.jsonl (local, durable)
Grafana build.json: Loki events ⋈ phase records on agent_id; Prometheus totals by build_run
```

The collector, its exporters and `governance/allowlists/services.yaml` don't change. The
collector is already the allowlisted sink, and `telemetry_exporters` lists where the
collector sends, not where clients send. `governance/` doesn't change, so the governance
hash doesn't change (GOV-006).

### The intent's open questions

1. **Phase attribution:** SubagentStop, reading the transcript, as above.
2. **When telemetry is on:** in every session started by the launcher. The gate
   requires the launcher only in design and build sessions. Other sessions never need
   it.
3. **Prompt text:** off. See requirement 2.
4. **Allowlist:** no change, as above.
5. **Retries:** extra phase records for the same phase in a run, plus failed tool
   results. A verifier subagent is counted under `verifier`, not under the part it
   checked.
6. **The phase log:** `output/build-telemetry/phases.jsonl`. `output/` is already
   ignored by git and excluded from the checks.

### Options rejected

- **Tag each phase with `OTEL_RESOURCE_ATTRIBUTES`.** It is set once per process, and
  subagents run in the parent's process, so it can't tell A01 from A02.
- **`env` in the repo's settings.** Claude Code ignores exporter variables there.
- **Variables in `~/.claude/settings.json` or a shell profile.** They would turn
  telemetry on for every repo, and the run label would still have to be set by hand.
  Nothing would notice if they were missing.
- **Managed settings.** They apply to the whole machine, and need admin rights.
- **Gate every session, always.** The launcher would become a tax on ordinary work after
  the build, for no measurement anyone needs.
- **Gate every session while the build is unfinished,** read from the activation
  ledger. It would block unrelated work, such as the tech-debt review, during a build
  that can span several days. It would also tie the gate to the ledger's format.
- **Measure every session, with the run label defaulting to the active plan ID.** It
  goes beyond the intent, which covers `agent_governance.md` runs only. It is left for
  a later intent, if the owner wants it.
- **Gate on whether the collector is reachable.** Hooks run on every prompt, and a
  network probe there would slow every turn. The launcher checks it once, at start.
- **Part IDs only.** It fits the current file, but it misattributes any prompt that
  cites several parts, and the skill would need a new hook proposal.
- **PreToolUse on the `Agent` tool.** It sees the prompt but not the `agent_id` that is
  assigned later. Pairing it with SubagentStart would need hook state and an ordering
  assumption.
- **Attributing by time window.** Parts run one at a time, so it would work. But Grafana
  can't join on time ranges simply, and `agent_id` is exact.
- **`OTEL_LOG_TOOL_DETAILS` to read the `Agent` tool's description from events.** It
  would put every tool's inputs, including Bash commands and file paths, into Loki.
- **A report script that computes cost from transcripts.** It would need a price table
  in the repo, which is an invented value that goes stale. Claude Code's `cost_usd` is
  already there.
- **Traces (`CLAUDE_CODE_ENHANCED_TELEMETRY_BETA`).** They're beta, and events answer
  the intent's questions.
- **The collector's `deltatocumulative` processor.** The core collector image doesn't
  include it. Claude Code's temporality setting does the same job.

### Files

The plan ID is `202612042212TW`. The branch is `governance/build-telemetry`.

| File | Change |
| --- | --- |
| `proposals/202612042212TW/.claude/hooks/build_phase.sh` | new hook (protected, proposed) |
| `proposals/202612042212TW/.claude/settings.json` | live settings plus the `SubagentStop` wiring (protected, proposed) |
| `observability/grafana/dashboards/build.json` | new dashboard |
| `scripts/build_session.sh` | new launcher |
| `proposals/202612042212TW/.claude/hooks/governance_gate.sh` | the marker check (protected, proposed) |
| `proposals/202612042212TW/.claude/hooks/branch_guard.sh` | `build_session` joins the paid pattern (protected, proposed) |
| `proposals/202612042212TW/docs/bootstrap-implementation/agent_governance.md` | start sessions with the launcher (protected, proposed) |
| `README.md` | start sessions with the launcher |
| `tests/governance/test_build_session.py` | new launcher tests |
| `tests/governance/test_hooks.py` | gate marker tests |
| `observability/README.md` | new section, requirement 7 |
| `tests/governance/test_build_phase.py` | new hook tests |
| `tests/governance/test_settings.py` | wiring and no-OTEL tests; `HOOKS_DIR` in `test_every_hook_script_exists` |
| `tests/governance/test_observability.py` | parametrize the dashboard test over both dashboards |
| `tests/fixtures/build_phase/` | fixture transcripts |
| `docs/records/governance_activation.md` | row for the deferred owner check |
| `docs/execution-plans/**` | the plan |

## Out of scope

- Turning `agent_governance.md` into a skill. That is the next intent, after a baseline
  run.
- Making the baseline run.
- Alerts on build cost or duration.
- Traces, and per-tool timing beyond `tool_result.duration_ms`.
- Telemetry from CI or from `scripts/agent_evals.py`, which already reports its own cost.
- Any change to the product agent, its spans or OBS-001.

## Policies checked

### spec-security

Run on this draft, against `.claude/skills/spec-security/checklist.md`:

- **DATA-001.** Finding: two new senders, Claude Code's exporter and `build_phase.sh`,
  send session data to the collector. The collector is the existing sink, and its
  exporters stay matched to `telemetry_exporters`. The repo enforces that through the
  active S08 control, in `test_observability.py`. The launcher unsets the
  content-logging variables (requirement 2), and the tests check it. The finding: the
  owner's `~/.claude/settings.json` `env` is applied after launch, so an
  `OTEL_LOG_*` set there would still turn content logging on. No repo test can see that
  file. The events also carry `user.email` or an account ID and `session.id`. Fix:
  state in the README and in Concerns that `~/.claude/settings.json` must not set
  them. Don't rely on the planned ORR data-handling sign-off for it.
- **SEC-002.** No finding. No credential is introduced: the collector needs no auth, and
  the spec sets no `OTEL_EXPORTER_OTLP_HEADERS`. The hook passes on only a regex-matched
  label or part ID from the transcript. The label is at most 40 characters from a
  narrow set, on its own line after `Phase: `, so any secret elsewhere in a prompt
  doesn't reach the record.
  Requirement 16's "no prompt text" test covers this.
- **DEP-001.** Minor finding: the hook uses `curl`, which isn't a stated prerequisite in
  `initial_install.md` (`jq` is). `curl` ships with macOS and most Linux, and
  requirement 12 skips the post if it fails. Fix: no new package. The README section
  names `curl` next to `jq`.
- **SEC-001.** No finding. Nothing reads a `.env`.

Not touched: TOOL-001, FS-001 and SBX-001. No product-agent tool, write path or
sandbox changes.

### governance/rules.yaml

- **GOV-002.** The hook and the settings are protected, so they go to
  `proposals/202612042212TW/` and the owner applies them. Nothing is written to a
  protected path.
- **GOV-006.** `governance/` doesn't change, so the hash doesn't change and no session
  break is needed.
- **GOV-007.** One plan on `governance/build-telemetry`, which carries a protected
  change.
- **GOV-004.** Commits carry the trailers. No `--no-verify`.
- **SCOPE-001 and SCOPE-002.** The plan's `scope_paths` are the files table.
- **SEC-001.** No `.env` is read. No credential is in the settings or the telemetry.
  The collector needs no auth header.
- **DATA-001.** It applies to the product agent at runtime. The design meets its intent
  anyway:
  - Build telemetry goes only to the local collector, whose ports are bound to
    `127.0.0.1`.
  - Prompt and tool content are off.
  - The hook sends only the phase label from the prompt.
- **COST-001.** The instrumentation makes no paid call. The tests use fixtures and
  stubs, with no model and no network. The launcher starts a paid session, so it joins
  `branch_guard.sh`'s paid pattern and gets an `ask` rule, `Bash(*build_session*)`.
  Both go through the proposal, so an agent can't start one outside manual mode. The end-to-end check needs a real session, which spends
  credits, so it goes to the owner as `deferred`, in manual mode.
- **EVID-001.** The test output goes in the plan's Proof. The phase log lives under
  `output/`. Loki and Prometheus keep their current retention.
- **OBS-001.** It isn't touched. This adds a separate `service.name`, and the product
  agent's spans don't change.

### docs/records/security.md

- **Data the change touches.**
  - Claude Code's event attributes include `session.id` and the user's identity
    (`user.email` or account ID, depending on sign-in). Requirement 1 turns off the
    account ID on metrics. The events stay in local Loki only.
  - No prompts, code or tool inputs are exported.
- **Access.** The hook reads only the transcript path that Claude Code hands it.

### app/AGENTS.md

Not applicable: `app/` doesn't change.

## Concerns

1. **Some documentation was read only in summary.** The fetched monitoring and hooks
   pages came back partly verbatim and partly summarised. Three facts the design
   depends on came only from the summary:
   - `agent_id` on a subagent's `api_request` and `tool_result` events
   - the exact SubagentStop input fields
   - the transcript holding the prompt as its first user message

   The plan's first step checks each against the installed Claude Code (2.1.332),
   using a recorded hook input and a real transcript under `~/.claude/projects/`. Only
   requirement 18 can prove the `agent_id` on events, and it is the owner's. If the
   events don't carry it, the fallback is attribution by time window: a phase record's
   `started` to `started + duration_ms` in the same session. That would make the
   dashboard queries harder, and it would come back to you as a spec change.
2. **Metric names in Prometheus.** OTLP translation adds unit suffixes, so
   `claude_code.cost.usage` (USD) becomes something like
   `claude_code_cost_usage_USD_total`. The dashboard should use the names the stack
   actually produces, and only the owner's check sees them. The plan writes the
   expected names and records them as unconfirmed until requirement 18 runs.
3. **`cost_usd` is Claude Code's estimate.** On a subscription plan it doesn't match a
   bill. It's fine for comparing phases and runs, which is the intent. It isn't an
   accounting record.
4. **Joining in Grafana.** Joining two Loki queries on `agent_id` uses Grafana
   transformations, which are fiddly to test offline. The free tests check only that
   the dashboard parses and has its variable. Whether the panels are right is part of
   requirement 18.
5. **The hook reads transcripts.** They hold full prompts and code. The hook reads the
   first user message only to extract a phase label, and the tests check that no other
   text reaches the record. That is still a hook reading sensitive local data, so it is
   for your review.
6. **The gate is a convenience control, not a tamper-proof one.** It proves the session
   started with the marker, not that telemetry reached the collector. Anyone can run
   `BUILD_TELEMETRY_RUN=x claude` to get past it. A design session that starts with
   other words also gets past it until the branch `governance/agent-purpose` exists,
   because before that only the start phrase identifies it. That's acceptable, because
   it guards against forgetting, not against you. An agent can't set its own session's
   environment, and COST-001's guard stops it starting the launcher.
7. **A blocking control with no rule ID.** The gate blocks prompts in design and build
   sessions, but it serves measurement, not safety, so it gets no entry in `rules.yaml`.
   Adding a rule would change `governance/` and force a session break (GOV-006). If you
   want it in the catalogue, that's a separate governance change.
8. **Your user settings can still turn content logging on.** The launcher unsets the
   content-logging variables. But an `OTEL_LOG_*` in your `~/.claude/settings.json`
   `env` is applied after launch and would win. Then full prompts and commands would go
   to local Loki (spec-security, DATA-001).
9. **The gate condition reads names that `agent_governance.md` defines.** These are the
   branch `governance/agent-purpose`, the plan file `A00-agent-purpose.md` and the design
   start phrase. If a later change renames any of them, such as the planned
   agent-builder skill, the gate stops requiring the launcher for that session. The gate
   tests pin the current names, and that intent must keep them or change the gate with
   them.
10. **`test_every_hook_script_exists` changes.** It changes so that it reads
   `HOOKS_DIR`. Under AGENTS.md that change goes in its own commit with the reason:
   this spec changes where the test looks, so the plan names it.
