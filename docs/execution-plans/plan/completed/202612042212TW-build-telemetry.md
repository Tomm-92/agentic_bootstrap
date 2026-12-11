---
id: '202612042212TW'
rules: [GOV-002, GOV-004, GOV-006, GOV-007, SCOPE-001, SCOPE-002, SEC-002, DATA-001, COST-001, EVID-001]
scope_paths:
  - scripts/build_session.sh
  - observability/grafana/dashboards/build.json
  - observability/README.md
  - README.md
  - tests/governance/test_build_session.py
  - tests/governance/test_build_phase.py
  - tests/governance/test_hooks.py
  - tests/governance/test_settings.py
  - tests/governance/test_observability.py
  - tests/fixtures/build_phase/**
  - proposals/202612042212TW/**
  - docs/execution-plans/**
---

# Plan 202612042212TW: build-telemetry

## Goal

Intent: [202612042212TW-build-telemetry](../../intent/202612042212TW-build-telemetry.md)
Spec: [202612042212TW-build-telemetry](../../spec/202612042212TW-build-telemetry.md)

Nobody can see where an `agent_governance.md` run spends tokens, money or time. This
plan instruments the build sessions so a baseline run can be measured before the
process becomes the agent-builder skill. It delivers:

- `scripts/build_session.sh`, a launcher that turns Claude Code's OpenTelemetry on for
  one process, with content logging off and a shared run label.
- A `SubagentStop` hook that writes one phase record per subagent, labelled by an
  explicit `Phase:` line, else a part ID, else the agent type.
- A narrowed session gate: only design and build sessions must use the launcher.
- A Grafana dashboard of cost, tokens, time, retries and failures by phase and run.

Every hook and settings change, and `agent_governance.md`, goes to
`proposals/202612042212TW/` for the owner to apply. `governance/` doesn't change, so
the hash stays `9c99874…` and no session break is needed (GOV-006).

## Files that change

- `scripts/build_session.sh` (new). Spec requirements 1–3: it exports the OTEL
  variables and `BUILD_TELEMETRY_RUN`, unsets the five content-logging variables,
  picks or reuses the run label through `output/build-telemetry/runs.jsonl`, probes
  the collector with `curl --max-time 2`, and accepts `--no-collector`. Then it
  `exec`s `claude "$@"`. It needs `curl` and `jq`.
- `proposals/202612042212TW/.claude/hooks/build_phase.sh` (new). Requirements 8–12:
  it reads the first user message of `agent_transcript_path` with `jq`, takes the
  phase from `Phase:`, else `A0[1-5]`, else `agent_type`, appends one JSON line to
  `output/build-telemetry/phases.jsonl`, and posts one OTLP/HTTP log record to
  `127.0.0.1:4318/v1/logs` with a 2 s timeout. It always exits 0 and prints nothing.
- `proposals/202612042212TW/.claude/hooks/governance_gate.sh`: live gate plus
  requirement 4. A design or build session (branch `governance/agent-purpose`, active
  plan `A00-*.md`, or the design start phrase) without `BUILD_TELEMETRY_RUN` is blocked
  at UserPromptSubmit, and its marker is reported at SessionStart. Nothing else
  changes.
- `proposals/202612042212TW/.claude/hooks/branch_guard.sh`: live guard, with
  `build_session` added to the paid pattern (COST-001).
- `proposals/202612042212TW/.claude/settings.json`: live settings, plus the
  `SubagentStop` wiring and the ask rule `Bash(*build_session*)`. Every existing rule
  and hook stays.
- `proposals/202612042212TW/docs/bootstrap-implementation/agent_governance.md`: "How
  to run" starts the design session with `scripts/build_session.sh design` and the
  build session with `scripts/build_session.sh build`.
- `observability/grafana/dashboards/build.json` (new). Requirement 14's panels, with
  the `build.run` variable.
- `README.md`: step 5 starts each session with the launcher.
- `observability/README.md`: new section, "Telemetry from build sessions"
  (requirement 7). It includes the warning that `~/.claude/settings.json` must not
  set `OTEL_LOG_*`, and names `curl` and `jq`.
- Tests (requirement 16), all free:
  - `tests/governance/test_build_phase.py` (new), with fixture transcripts in
    `tests/fixtures/build_phase/`. It runs the hook from `HOOKS_DIR`, with
    `CLAUDE_PROJECT_DIR` set to a temporary directory and the collector unreachable.
  - `tests/governance/test_build_session.py` (new). It puts stub `claude` and `curl`
    scripts on `PATH`.
  - `tests/governance/test_hooks.py`: gate cases on the existing `Repo` fixture, and
    `scripts/build_session.sh build` in the `PAID` list.
  - `tests/governance/test_settings.py`: `SubagentStop` wiring, the ask rule, no
    `OTEL_*` or `CLAUDE_CODE_ENABLE_TELEMETRY` in `env`, and
    `test_every_hook_script_exists` reading `HOOKS_DIR` (own commit).
  - `tests/governance/test_observability.py`: `test_dashboard_parses` parametrized
    over both dashboards, plus the `build.run` variable check.

## Order of work

- [x] Commit this plan to `plan/active/` on `governance/build-telemetry`, with the
      `Governance:` and `Plan: 202612042212TW` trailers.
- [x] Verify concern 1 against the installed Claude Code 2.1.332 (decision 4), and record the
      result in Decisions. Already seen while planning:
      - A subagent's transcript is
        `~/.claude/projects/<project>/<session>/subagents/agent-<id>.jsonl`. Its first
        entry is `type: user`, holding the prompt and a `timestamp`.
      - The 2.1.332 binary's SubagentStop input schema has `agent_transcript_path` and
        `agent_type`. Still to confirm: `agent_id` in the same schema.

      `agent_id` on `api_request` and `tool_result` events can only be proven by the
      owner's check (requirement 18). If the schema lacks `agent_id`, stop and ask:
      that is the spec's time-window fallback.
- [x] Change `test_every_hook_script_exists` to resolve hooks through `HOOKS_DIR`, in
      its own commit, citing spec requirement 17.
- [x] Phase hook proposal, fixtures and `test_build_phase.py`.
- [x] Gate and guard proposals, with their `test_hooks.py` cases.
- [x] Settings proposal, with its `test_settings.py` cases.
- [x] Launcher and `test_build_session.py`.
- [x] Dashboard and the `test_observability.py` change.
- [x] `agent_governance.md` proposal, `README.md` and `observability/README.md`.
- [x] Run the governance tests against the proposal, with
      `HOOKS_DIR=proposals/202612042212TW/.claude/hooks` and
      `SETTINGS_PATH=proposals/202612042212TW/.claude/settings.json`.
- [x] ruff, mypy, vulture, and the unit and governance tests pass.
- [x] Record requirement 18 as `deferred` in Proof and Owner actions.
- [x] Update `handover-agent-gov.md`'s "Where things stand", then stop for the owner
      to apply the proposal (Owner actions 1).
- [x] After the apply commit: remove the decision 3 skips in one commit, run the
      checks against the live files, and delete nothing else.
- [x] Move this plan to `completed/`.
- [x] Reopened 2026-12-11, after the owner ran the end-to-end check (Owner actions 2
      to 4). Move this plan back to `active/`. Commit.
- [x] Record requirement 18's results under Proof, and the `Phase:` finding as
      decision 10. Mark Owner actions 2 to 4 done. Update `handover-telemetry.md` and
      `handover-agent-gov.md` to point at the baseline run. Commit.
- [x] ruff, mypy, vulture, and the unit and governance tests pass (verifier subagent).
      Paste the output under Proof.
- [x] Move this plan to `completed/`, and commit.

## Risks

- **Concern 1 facts wrong.** If SubagentStop doesn't give `agent_id`, or events don't
  carry it, per-phase joins fail. It shows in step 2, or in the owner's check.
- **macOS tool differences.** BSD `date` has no `%N`. The hook takes time from `jq`'s
  `now`, and parses transcript timestamps in `jq`, so it doesn't depend on GNU tools.
  The tests run on this Mac, and CI runs on Linux.
- **The new tests fail against the live hooks until the proposal is applied.** The
  stop hook and CI read the live `.claude/`. Decision 3 handles it, following plan
  202612042015TW's `needs_check_branch` precedent.
- **Dashboard joins are untested offline** (concern 4). Only the owner's check shows
  whether the panels are right.
- **Prometheus metric names** are written as expected and recorded as unconfirmed
  (concern 2).

## Proof

- **Against the proposal:** `HOOKS_DIR=proposals/202612042212TW/.claude/hooks
  SETTINGS_PATH=proposals/202612042212TW/.claude/settings.json .venv/bin/pytest -q
  tests/governance` gave `519 passed in 37.55s`.
- **Against the live files:** `.venv/bin/pytest -q tests/governance` gave `481 passed,
  38 skipped in 33.86s`. The 38 skips are decision 3's.
- **The hook on a real transcript:** run on this session's verifier subagent
  transcript, with a stub `curl`, it wrote
  `{"time":"2026-12-08T20:13:39Z","session_id":"s1","agent_id":"a6ffc677b2d48ae5f","agent_type":"verifier","phase":"verifier","started":"2026-12-08T19:51:18.553Z","duration_ms":1341055}`
  and posted the same fields as OTLP attributes under `service.name=build-phase`.
- **shellcheck:** clean on `build_phase.sh`, `governance_gate.sh` and
  `build_session.sh`. On `branch_guard.sh` it reports only SC1087 on three lines that
  are unchanged from the live file.
- **Each proposal against its live file** (`diff`): each differs only as intended.
- **After the owner's apply commit (6b880eb):** each live file matched its proposal
  byte for byte (`cmp`), and `build_phase.sh` is executable. With decision 3's skips
  removed (5290afb), `.venv/bin/pytest -q` gave `590 passed, 1 deselected in 46.25s`
  against the live files.
- **Requirement 18, the end-to-end check:** passed 2026-12-11. The owner ran
  `scripts/build_session.sh build e2e-check` against this repo's stack, with one
  Explore subagent, and ran the queries below from their terminal, because the sandbox
  refuses connections to `127.0.0.1`. The first attempt measured nothing: the
  `agentic_tools_v2` project's own stack held every port, so the owner stopped it.
  - `runs.jsonl`: `{"run":"e2e-check","session":"build"}`. `phases.jsonl`: one record,
    `agent_id` `ac87ea6fe644c9c15`, `agent_type` and `phase` `Explore`,
    `duration_ms` 20212 (decision 10 explains the phase).
  - Prometheus `target_info`: `{job: "claude-code", instance: null, build_run:
    "e2e-check", build_session: "build"}`.
  - Concern 2 holds: Prometheus has `claude_code_cost_usage_USD_total` and
    `claude_code_token_usage_tokens_total`, plus `claude_code_active_time_seconds_total`
    and `claude_code_session_count_total`. The dashboard's run-total query, joined on
    `target_info`, gave `0.4980876`.
  - Loki `service_name` values: `build-phase` and `claude-code`. The `build-phase`
    stream for `ac87ea6fe644c9c15` has `agent_id`, `agent_type`, `phase`,
    `duration_ms`, `session_id`, `started` and `time` as fields.
  - Concern 4 holds: the dashboard's cost query shape, `sum by (agent_id)` over
    `api_request` events filtered on `build_run="e2e-check"` and unwrapping `cost_usd`,
    gave `0.2029302` for `ac87ea6fe644c9c15` and `0.2951574` for events with no
    `agent_id`. They sum to the Prometheus total exactly.
  - The owner opened the Build telemetry dashboard on run `e2e-check` and confirmed it
    shows the subagent's cost under its phase.
- **The full checks after the reopening (2026-12-11):** the verifier ran `echo
  '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh`, which
  exited 0 with no output. Nothing under `app/` changed, so it ran no scripted session.
  `.venv/bin/pytest -q` gave `590 passed, 1 deselected in 44.78s`.
- **The full checks:** the verifier ran `echo '{"force": true}' |
  CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh`, which exited 0 with no
  output, so ruff, ruff format, vulture, mypy and pytest all passed. No file under `app/`
  changed, so it ran no scripted session. `.venv/bin/pytest -q` gave `552 passed, 38
  skipped, 1 deselected in 41.64s`.

## Decisions

1. **No activation-ledger row.** The spec's files table lists a ledger row for the
   owner check. The ledger holds one row per catalogue control, and this check proves
   no catalogue control (spec concern 7). Adding one would break that rule. The owner
   check is recorded as `deferred` in this plan's Proof and Owner actions instead, and
   `docs/records/governance_activation.md` is out of `scope_paths`.
2. **The launcher is bash, like the hooks.** It needs only `jq`, `curl` and `date`,
   all of which the hooks already use.
3. **Skips until the proposal is applied.** Each new hook and settings test is
   skipped while the hooks or settings under test don't have the feature yet:
   - `test_build_phase.py`: no `build_phase.sh` in `HOOKS_DIR`
   - the gate cases: no `BUILD_TELEMETRY_RUN` in the gate
   - the guard's `build_session` case: no `build_session` in the guard
   - the settings cases: no `SubagentStop` in the settings

   They all run with `HOOKS_DIR` and `SETTINGS_PATH` pointed at the proposal. Once
   the owner has applied it, one commit removes the skips, changing no assertion, as
   commit 52fff3d did for plan 202612042015TW. The launcher and dashboard tests aren't
   protected, so they always run.
4. **Concern 1 holds in Claude Code 2.1.332**, read from the installed binary
   (`~/.local/share/claude/versions/2.1.332`) and this session's own subagent
   transcript:
   - The SubagentStop input schema is
     `{hook_event_name, stop_hook_active, agent_id, agent_transcript_path, agent_type,
     last_assistant_message?, background_tasks?}`, plus the common `session_id`.
   - The event emitter (`gd`) stamps every event, `api_request` and `tool_result`
     included, with `agent_id` and `parent_agent_id` from the agent context, for any
     agent but the main one.
   - A subagent transcript's first line is `{type: "user", timestamp, message: {role:
     "user", content}}`, where `content` is the prompt.

   So the design stands, and the time-window fallback isn't needed. Requirement 18
   still proves it on the wire.
5. **The paid pattern and the ask rules match `build_session.sh design|build`**, not
   the spec's `Bash(*build_session*)`. The broad form would deny or prompt for
   `git add scripts/build_session.sh` and for the launcher's own free tests. Every
   real launch has the session kind as its first argument, so the guard still
   catches it (COST-001).
6. **With `--no-collector`, the launcher sets only `BUILD_TELEMETRY_RUN=none`.** It
   exports no exporter variable, because there is nothing to export to, and appends
   nothing to `runs.jsonl`. Its usage is `build_session.sh <design|build> [<run> |
   --no-collector] [claude args...]`.
7. **Fixture transcripts are written by the tests**, not kept in
   `tests/fixtures/build_phase/`. Each case writes its own two-line transcript, which
   keeps the prompt next to the assertion.
8. **`test_every_hook_script_exists` looks in `HOOKS_DIR` and the live hooks.** The
   proposal holds only the hooks it changes, and applying it overlays them on the live
   ones. Pointed only at the proposal, the test failed on the unchanged
   `lint_on_edit.sh` and `checks_on_stop.sh`. Commit 082a0d3.
9. **The dashboard's run totals join `target_info`.** Prometheus doesn't promote
   resource attributes here, so `build_run` is only on `target_info`, and the
   `build.run` variable reads its values from there. Loki keeps `build.run` and
   `agent_id` as structured metadata, which the panels filter on.
10. **A `Phase:` label must be in the subagent's own prompt.** In the end-to-end check,
    the owner's prompt to the main session began `Phase: e2e-check.`, but the main
    agent wrote Explore a fresh prompt without it, so the hook fell back to the agent
    type, as designed. `agent_governance.md` doesn't ask for `Phase:` lines, so a
    baseline run labels phases by the first part ID in each subagent prompt, else the
    agent type. No code changes: the note goes in `handover-agent-gov.md` step 6.

## Owner actions

1. Done in 6b880eb. Review `proposals/202612042212TW/`, then apply it on this branch:
   `cp -R proposals/202612042212TW/. . && rm -rf proposals/202612042212TW`, and commit
   it with the trailers.
2. Done 2026-12-11. Start the stack: `docker compose -f observability/compose.yaml up -d`.
3. Done 2026-12-11, results under Proof. Requirement 18: in your terminal, start `scripts/build_session.sh build
   e2e-check`, run one short manual session that starts one subagent, then confirm:
   - Loki has its `api_request` events with `agent_id`
   - Loki has a `build-phase` record with the same `agent_id`
   - the build dashboard shows its cost under its phase
   - the Prometheus metric names match the dashboard's (concern 2)
4. Done 2026-12-11: `~/.claude/settings.json` sets no `OTEL_LOG_*` in `env`, and there
   is no `~/.claude/settings.local.json` (concern 8).
5. Then the baseline run, under handover step 6.
