# Handover: agent-governance build telemetry, then the agent-builder skill

Session ended 2026-12-04, with the governance hash at
`9c99874943468e8e866131985c3c80a664702b7c`.

**Updated 2026-12-22** by plan 202612222024TW, under governance
`9a1ce5943e63c1716c09773cb47cc7c86d0511c1`. Steps 1 to 6 are done: build telemetry is on
`main`, and the baseline run is recorded in `docs/records/build-baseline/`. Pick up at
step 7. Every claim was true then and may have moved on, so check the branches and pull
requests first.

## Goal

The owner wants `docs/bootstrap-implementation/agent_governance.md` to become an
**agent-builder skill**. The skill would design the MVP agent and build its governance
controls together, in vertical slices per tool, instead of in the current
phase-by-control order (A01 dependencies, A02 sandbox, A03 workflow, A04 evals, A05
activation).

It should also record **telemetry for the build itself**, so the owner can see where
spend and time go and refine the skill on later runs.

The work is split into two changes, in this order:

1. **Build telemetry**, intent `202612042212TW`. Measure a baseline run of the current
   `agent_governance.md` first.
2. **Agent-builder skill**, with no intent yet. Restructure using the baseline to decide
   what to cut.

## Settled in the discussion

- **Packaging as a skill: yes.** A short `SKILL.md` would load per-phase reference files
  only when needed, instead of the 643-line file.
- **Vertical slices: yes.** For each tool, one step writes the tool, its `tools.yaml`
  entry, its tests and its ledger row together, so the agent works end to end early.
- **These stay as they are:**
  - Owner acceptance of the intent and spec.
  - The governance proposal before any code: `GovernancePlugin` denies any tool with no
    `tools.yaml` entry.
  - The session break when the proposal changes `governance/` (GOV-006).
- **The skill must stay protected.** `.claude/skills/` can't be written from the
  sandbox, but it isn't on the protected-path list. Moving `agent_governance.md` into a
  skill must add the skill to:
  - `AGENTS.md`'s protected paths
  - the deny rules in `.claude/settings.json`
  - `.githooks/check_branch.sh`
  - `tests/governance/test_settings.py`

  Otherwise GOV-002 is weakened.
- **Measure before restructuring.** One baseline run of the current file, with telemetry
  on, using phase names that stay fixed: `design`, `orchestration`, `A01`–`A05`.

## Where things stand

| Item | Path | State |
| --- | --- | --- |
| Intent | `docs/execution-plans/intent/202612042212TW-build-telemetry.md` | **Accepted** by Tom Wilkinson, 2026-12-04 |
| Spec | `docs/execution-plans/spec/202612042212TW-build-telemetry.md` | **Accepted** 2026-12-08, after the gate was narrowed and explicit `Phase:` labels added |
| Plan | `docs/execution-plans/plan/completed/202612042212TW-build-telemetry.md` | **Completed** 2026-12-08. Proposal applied in 6b880eb. Reopened 2026-12-11 to record the owner's end-to-end check (requirement 18), which passed, and completed again |
| Branch | `governance/build-telemetry`, from `main`, created 2026-12-08 | **Merged into `main`** 2026-12-22 (`77489d5`) |
| Baseline run | Run label `baseline`: design session 2026-12-11 16:32 UTC, build session 17:02 UTC, for plan A00 on `governance/agent-purpose` | **Done.** Recorded in `docs/records/build-baseline/README.md` |
| Telemetry gaps | `docs/execution-plans/plan/completed/202612222048TW-build-telemetry-gaps.md` | **Merged** 2026-12-22 (`add0236`). The dashboard's run totals read Loki, and the collector drops the identity fields |
| Baseline record | Plan `202612222024TW`, branch `docs/build-baseline` | The evidence, corrected figures, method and purpose inputs. Pull request for the owner to open |
| Agent-builder skill | Intent and spec `202612230851TW-agent-builder-skill`, plan `docs/execution-plans/plan/active/202612230851TW-agent-builder-skill.md`, branch `governance/agent-builder-skill` | Intent and spec **accepted** 2026-12-23. **Built**, with the protected files in `proposals/202612230851TW/`, for the owner to apply. Covers step 7's A00 loose ends |

Steps 1 to 7 below are done. Next: the owner applies `proposals/202612230851TW/`, then a
new session follows the plan's "Next session".

## What the spec designs

- **Launcher, `scripts/build_session.sh <design|build> [run]`.**
  - Sets Claude Code's OpenTelemetry variables for that process only, and unsets the
    prompt and tool-content logging variables.
  - Sets `OTEL_RESOURCE_ATTRIBUTES=build.run=…,build.session=…`, and the marker
    `BUILD_TELEMETRY_RUN`.
  - Picks or reuses the run label automatically, through
    `output/build-telemetry/runs.jsonl`.
  - Refuses to start when the collector is down, unless given `--no-collector`.
  - Needed because Claude Code ignores OTEL exporter variables in a repo's
    `.claude/settings.json`.
- **Gate.** `governance_gate.sh` blocks prompts in a session without the marker.
- **Phase hook, `.claude/hooks/build_phase.sh`, on SubagentStop.**
  - Reads the part ID (`A0n`) from the first user message of the subagent's transcript,
    falling back to `agent_type`.
  - Writes `{time, session_id, agent_id, agent_type, phase, started, duration_ms}` to
    `output/build-telemetry/phases.jsonl`, and posts it as OTLP to `127.0.0.1:4318`.
  - Always exits 0.
- **Dashboard, `observability/grafana/dashboards/build.json`.** Cost, tokens, time,
  retries and failed tool calls by phase. It joins Claude Code's Loki events to the
  phase records on `agent_id`.
- **Cost guard.** `build_session` joins `branch_guard.sh`'s paid pattern, with an ask
  rule, under COST-001.
- **Protected changes.** The hooks, the settings and `agent_governance.md` go to
  `proposals/202612042212TW/` for the owner to apply. `governance/` doesn't change, so
  the hash doesn't either.

## Settled 2026-12-08: narrow the gate

The owner approved narrowing the gate. Spec requirement 4 now gates only the sessions
below, with no activation-ledger condition, and requirement 16, the design text, the
rejected options and concerns 6, 7 and 9 follow it. The original proposal:

As written, spec requirement 4 gates **every** session while the agent build is
unfinished. That would block unrelated work, such as the tech-debt review plan. The
owner was asked to approve narrowing it, and the session ended before an answer. The
proposed fix gates only:

- the **build session**: on branch `governance/agent-purpose`, or with A00 as the active
  plan
- the **design session**: a prompt that matches the documented start phrase, "Run the
  design session in …agent_governance.md". It starts on `main`, before that branch
  exists.

All other sessions use plain `claude`.

The rejected alternative was to measure every session, with the launcher label
defaulting to the active plan ID. It is out of the intent's scope, so it is deferred
unless the owner wants it.

## Concerns recorded in the spec

1. Three Claude Code facts came from a summarised doc fetch, not the verbatim docs:
   - `agent_id` on a subagent's `api_request` and `tool_result` events
   - the SubagentStop input fields
   - the transcript's first user message being the prompt

   The plan's first step verifies them against the installed Claude Code 2.1.332. The
   fallback is attribution by time window.
2. The Prometheus metric names are unconfirmed until the owner's end-to-end check.
3. `cost_usd` is Claude Code's estimate, not billing.
4. The Grafana joins can't be tested offline.
5. The hook reads transcripts, and only the part ID leaves it.
6. The gate stops you forgetting the launcher, but anyone can get past it on purpose.
7. The gate blocks prompts but has no rule ID. Adding one would change `governance/`.
8. An `OTEL_LOG_*` setting in `~/.claude/settings.json` `env` overrides the launcher and
   turns content logging back on.
9. The gate condition reads the activation ledger's format.
10. `test_every_hook_script_exists` changes to use `HOOKS_DIR`, in its own commit.

## Next steps

1. **The owner** decides on narrowing the gate, above.
2. **The next session** updates the spec: requirement 4, gate test requirement 16, the
   design text and concerns 6, 7 and 9. The owner then reviews it and sets
   `Status: accepted`.
3. **The next session** creates the branch `governance/build-telemetry` and commits the
   intent and spec with the trailers `Governance: <git rev-parse HEAD:governance>` and
   `Plan: 202612042212TW`.
4. **In plan mode,** write `docs/execution-plans/plan/active/202612042212TW-build-telemetry.md`
   from the template:
   - `scope_paths` = the spec's files table, plus `proposals/202612042212TW/**` and
     `docs/execution-plans/**`
   - first step: verify concern 1's facts
5. **Build it.** Run the free tests against the proposal with `HOOKS_DIR` and
   `SETTINGS_PATH`, and record the owner's end-to-end check as `deferred`.
6. **The owner** applies the proposal, starts the stack, runs the end-to-end check, then
   makes a baseline run of `agent_governance.md` through the launcher. Before the run,
   so that a later skill run can be compared with it:
   - Write the purpose inputs to a file, and start the design session with "The
     purpose inputs are in <path>." The skill's run uses the same file. Different
     inputs give a different agent, and that would swamp any effect of the restructure.
   - Decide whether the baseline's build is discarded afterwards (fresh clone or reset
     branch) or kept. The skill's run must start from the same pre-build state.
   - One run each is noisy. Trust only large differences, such as a phase costing
     twice as much.
   - A `Phase:` label counts only in the subagent's own prompt, which the orchestrator
     writes (plan 202612042212TW decision 10). `agent_governance.md` doesn't ask for
     one, so the baseline's subagents are labelled by the first part ID their prompt
     cites, else their agent type. That suits the phase-by-control order. Want other
     labels? Tell the orchestrator to begin each subagent prompt with `Phase: <label>`,
     and give the skill's run the same instruction.
   - Before starting, check that no other project's telemetry stack holds the ports.
     The `agentic_tools_v2` project's stack uses the same ones, and the launcher's
     collector probe can't tell the two apart.

   **Done 2026-12-11,** as run `baseline`. The record, with the method and caveats, is
   `docs/records/build-baseline/README.md`. Its results:
   - **Cost: $23.96,** Claude Code's estimate: design session $5.69, build session
     $18.27.
     - The A00 handoff's $25.60 (build $19.90) was read while the session wrote the
       handoff, so it includes that $1.63. A further $5.07 of post-build work, at
       20:11–20:52, is also under the `baseline` label. Neither counts.
   - **Build subagents by phase:** A01 $0.48, A02 $3.44, A03 $5.11, A04 $3.34 and
     A05 $1.91. Each verifier cost about $0.09, and the build session's main thread
     $3.50.
   - **Time:** the parts took 43 minutes and the verifiers 4.4 minutes, in a build
     session of about 53 minutes.
   - **What drives cost:** cache reads, at millions of tokens per part, not output. A03
     was 36% of part cost.

   Two points about this baseline:
   - **No purpose-inputs file was used.** The design session interviewed the owner
     live. The accepted answers are now in `docs/records/build-baseline/purpose-inputs.md`.
   - **Take figures from Loki events,** with the jq in the record's "Method". The
     dashboard's run totals were wrong for a two-session run until plan
     202612222048TW, and Prometheus's counters reset when a session is relaunched.

   **Settled 2026-12-22 by the owner:**
   - **Purpose inputs.** Start the skill's design session with "The purpose inputs are
     in docs/records/build-baseline/purpose-inputs.md." The baseline included a live
     interview, so compare design-session cost loosely and build-session cost closely.
   - **The baseline build is discarded.** The A00 agent never merges, and its evidence
     is archived in `docs/records/build-baseline/`. The skill's run starts from `main`
     at governance `9a1ce59` or later, not `29bbb94`. The record's caveats say what
     that changes.
7. **Then** draft the intent for the agent-builder skill (`/intent`), in a new session
   on a new branch from `main`, for example `governance/agent-builder-skill`, because the
   skill adds protected paths. Base it on `docs/records/build-baseline/`, not on the
   dashboard. Before the skill's run, the owner deletes the old local
   `governance/agent-purpose` branch, optionally pushing or tagging it first. The design
   session creates that branch again.

   **A00 loose ends that affect the skill.** The rest went with the agent:
   - **`README.md` still describes the dice/prime agent after a build.** No phase
     updates it when the agent tree is replaced. The skill should, in the step that
     replaces the tree, or in its last part.
   - **There's no durable place for a build-session handoff.** After the build's plan
     moves to `completed/`, the edit gate refuses every write outside
     `docs/execution-plans/` and `~/.claude/plans/` (SCOPE-001), and `/tmp` doesn't
     survive a restart. The A00 handoff went into `docs/execution-plans/handoffs/` on the
     branch, as a workaround. A fix changes `governance_gate.sh`, a protected path. See
     "Needed: a governance change" in `docs/records/build-baseline/A00/build-session-handoff.md`.
   - **The branch and plan names are fixed, so only one agent build can exist at a
     time.** `agent_governance.md` makes every run use the branch
     `governance/agent-purpose` and the plan ID `A00`. `governance_gate.sh` recognises
     the build session by them, and `tests/governance/test_hooks.py` tests that. A
     second run collides with the first's branch and its `A00-agent-purpose.md` files.
     The skill's intent should give each agent its own name, such as
     `governance/agent-<name>`, with the gate matching the prefix. The `governance/` type
     stays, because the run changes `governance/` (GOV-007). Both files are protected,
     so the change goes through the skill's proposal. The name has no effect on cost or
     time, so it doesn't spoil the comparison with the baseline.
   - **The measurement needs an end.** End the skill run's measurement at the
     orchestrator's report after its last part's verifier, or put post-build work under
     another run label. Otherwise it has to be cut out by time, as it was here.

   Notes from spec `202612042212TW`, which inform the design but don't constrain it:
   - **Attribution.** A subagent whose prompt carries `Phase: <label>` gets its own
     figures. Work done inline in the session shows under `orchestration`. Whether
     slices run in subagents or inline is a cost and quality decision for the skill,
     and the baseline should inform it. Don't let the dashboard decide it.
   - **The gate (optional).** It recognises the design session by the phrase "design
     session in …agent_governance.md". The launcher measures a session with or
     without the gate, which only guards against forgetting the launcher. Add the
     skill's start phrase or command to `governance_gate.sh` only if the skill will be
     run often enough to need that. The build session stays gated either way, as long
     as the skill keeps the branch `governance/agent-purpose` or the plan ID `A00`.

## How to resume

Start a new session at the repo root and say:

> Read docs/execution-plans/handover-agent-gov.md and continue from "Next steps".

Until plan `202612230851TW` is completed, say instead:

> Read docs/execution-plans/plan/active/202612230851TW-agent-builder-skill.md and continue
> from "Next session".
