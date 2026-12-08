# Intent 202612042212TW: build-telemetry

Author: Tom Wilkinson
Status: accepted
Accepted by: Tom Wilkinson, 2026-12-04

## Problem

Running `docs/bootstrap-implementation/agent_governance.md` takes two Claude Code
sessions: a design session, then a build session that runs subagents for A01 to A05.
Nobody can see where that run spends tokens, money or time. The telemetry stack in
`observability/` records only the product agent at runtime. It records nothing about
the Claude Code sessions that build it.

So the owner can't answer these questions:

- Which phase costs the most?
- Which phase takes longest?
- Where do retries, failed checks and stops to ask pile up?

A planned follow-up turns `agent_governance.md` into an agent-builder skill. Without a
baseline from the current process, nobody can show whether that skill is cheaper or
faster, or decide which parts of it to cut.

## Proposed outcome

- Every Claude Code session in an `agent_governance.md` run sends its own telemetry to
  the local collector that already exists: tokens, cost, request duration, and tool
  results with their success or failure.
- Every signal is tagged with the build phase that produced it: `design`, `A01` to
  `A05`, or `orchestration` for the build session's own work between parts.
- One Grafana dashboard shows cost, tokens, wall-clock time, tool failures and retries
  for each phase and each run, so runs can be compared side by side.
- Phase names stay the same when the process is later restructured. A run of the
  future skill can then be compared with a baseline run of the current file.
- The next `agent_governance.md` run records a baseline. This intent covers the
  instrumentation only. Making the run is the owner's call.

## Affected users and systems

- **Owner:** starts the stack before a run and reads the dashboard. Applies the
  proposal, because every file this change touches is protected.
- **Claude Code sessions in this repo:** turn telemetry on through `env` in
  `.claude/settings.json` (protected), and get a hook that records phase boundaries
  (`.claude/hooks/`, protected).
- **`agent_governance.md`'s build session:** each part's subagent must carry its phase
  tag. This may change how that file starts subagents (protected).
- **`observability/`:** a new dashboard, and possibly collector changes. The product
  agent's telemetry must not change.
- **Tests:** `tests/governance/test_settings.py`, `test_hooks.py` and
  `test_observability.py` gain cases for the new settings, hook and dashboard.
- **Not affected:** the product agent in `app/`, its spans and its OBS-001 attributes.

## Constraints

- **GOV-002.** Settings, hooks, `agent_governance.md` and `governance/` are protected.
  Every change to them goes under `proposals/<plan ID>/`, on a `governance/<slug>`
  branch (GOV-007), for the owner to apply.
- **GOV-006.** If the proposal changes `governance/` (for example the
  `telemetry_exporters` allowlist), the governance hash changes, and work after that
  needs a new session.
- **DATA-001.** Telemetry goes only to the collector and to the exporters in
  `governance/allowlists/services.yaml`. No third-party endpoint. Prompt text and tool
  inputs stay out of the telemetry unless the owner opts in.
- **SEC-001.** No `.env` file is read, and no API key appears in settings or telemetry.
- **COST-001.** Instrumentation makes no paid-model call. The tests use the fake model
  and no network.
- **Sandbox.** Sessions can't run Docker. The owner starts the stack and makes the
  end-to-end check. That check is `deferred` to the owner.
- **Telemetry never blocks a build.** If the collector is down, the session continues
  as it would with telemetry off.
- **Code style in `AGENTS.md`:** the smallest change that gives per-phase attribution.
  No new exporters or services that the outcome doesn't need.

## Open questions

1. **How is each signal attributed to a phase?** Claude Code sets
   `OTEL_RESOURCE_ATTRIBUTES` once per process, and subagents run inside that process.
   So a session-level tag can't tell A01 from A02.
   *Recommendation:* tag the session (`design` or `build`) through settings `env`. A
   SubagentStart/SubagentStop hook appends each part's start and end, with its subagent
   ID, to a local JSONL file, and the dashboard joins on time and session. The spec
   must check the installed Claude Code version for which hook events exist, and
   whether its events carry a subagent ID.
2. **Is telemetry always on, or only for builds?**
   *Recommendation:* always on in this repo's settings, with export pointed at
   `localhost`. That's cheap, and it also measures ordinary plans. With the collector
   down, export just fails quietly.
3. **Prompt text in logs?** Claude Code can log prompt content.
   *Recommendation:* off. The questions this intent answers need only counts, cost and
   timings.
4. **Does `localhost:4317` from the host need a `services.yaml` entry?**
   `telemetry_exporters` lists the collector's back ends, not where clients send.
   *Recommendation:* no change to `governance/`. The collector is already the
   allowlisted sink. The spec should confirm what `test_observability.py` checks.
5. **What counts as a retry?**
   *Recommendation:* count a part's subagent starts beyond the first, plus failed
   verifier and checks runs. Both are visible in the hook log and in tool results.
6. **Where does the phase-boundary log live, and is it committed?**
   *Recommendation:* under `output/build-telemetry/`, which is excluded from checks.
   Keep it out of git, because it is per-machine run data.
