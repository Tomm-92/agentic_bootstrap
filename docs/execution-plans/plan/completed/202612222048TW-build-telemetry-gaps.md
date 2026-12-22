---
id: '202612222048TW'
rules: [SCOPE-001, SCOPE-002, GOV-004, GOV-006, GOV-007, DATA-001, EVID-001, COST-001]
scope_paths:
  - observability/collector.yaml
  - observability/grafana/dashboards/build.json
  - observability/README.md
  - tests/governance/test_observability.py
  - docs/execution-plans/**
---

# Plan 202612222048TW: build-telemetry-gaps

## Context

The baseline run on 2026-12-11 exposed two gaps in the build telemetry from plan
202612042212TW. Both were found after that plan had finished. The owner wants them
fixed rather than tracked, before the baseline record (plan 202612222024TW, waiting in
`plan/queued/`) is written.

1. **The "Total cost (USD) and tokens per run" panel is wrong for a run with two
   sessions.** It joins `* on (job, instance) group_left (build_run) target_info{…}`.
   - Every session has its own `target_info` series with the same `job` and an empty
     `instance`. With two fresh sessions the join fails with "duplicate series".
   - Once one session goes stale, that session's cost is dropped: $22.01 shown, against
     $30.66 for run `baseline`.
   - The premise of Decision 9 was wrong: the metrics do carry `build_run` themselves,
     even for `e2e-check`. The one-session end-to-end check couldn't show the failure.
2. **Claude Code sends the user's identity to the stack.** Spec requirement 1 meant to
   keep account identity off the metrics with `OTEL_METRICS_INCLUDE_ACCOUNT_UUID=false`.
   But every Prometheus series and Loki event still carries `user_email`, `user_id`
   and `organization_id`.
   - These are record attributes (`user.email`, `user.id`, `organization.id`), not
     resource attributes: `target_info` has none of them.

Both restore behaviour that spec 202612042212TW documents: a correct per-run total, and
no account identity on the telemetry. So this is a fix with no intent or spec.

## Goal

Intent: none (fix: restores build-telemetry behaviour spec 202612042212TW documents)

On branch `fix/build-telemetry-gaps`, from `main`:

- The run-total panel shows every session of a run. For `baseline`: $30.66, 122,228
  input, 397,245 output, 67,298,233 cache-read and 1,473,272 cache-creation tokens,
  checked against live Loki on 2026-12-22.
- The collector drops the identity attributes from every signal before export.

## Files that change

- `tests/governance/test_observability.py`: two tests that reproduce the bugs, first
  committed as `xfail(strict=True)`.
  - `test_collector_drops_user_identity`: an `attributes/identity` processor deletes
    `user.email`, `user.id`, `organization.id` and `user.account_uuid`, and is in every
    pipeline before `batch`.
    - `user.account_uuid` is the documented attribute the launcher already turns off.
      This keeps it off if someone's settings turn it back on.
  - `test_build_dashboard_totals_do_not_join_target_info`: no panel target in
    `build.json` contains `target_info`.
    - The `run` variable's `label_values(target_info, build_run)` stays: listing runs
      doesn't join.
- `observability/collector.yaml`: add the processor below, and use it as
  `processors: [attributes/identity, batch]` in the traces, metrics and logs pipelines.
  - The product agent sends none of these keys (`grep` of `app/` finds none), so its
    telemetry doesn't change. The build-telemetry intent requires that.
  - The exporters are unchanged, so `test_collector_exporters_match_the_allowlist`
    still holds.

  ```yaml
  attributes/identity:   # DATA-001: Claude Code tags every signal with the user's identity
    actions:
      - {key: user.email, action: delete}
      - {key: user.id, action: delete}
      - {key: organization.id, action: delete}
      - {key: user.account_uuid, action: delete}
  ```

- `observability/grafana/dashboards/build.json`: change the stat panel "Total cost
  (USD) and tokens per run" to Loki. Use the same source and filter as every other
  panel, without the `agent_id` filter:

  ```text
  sum(sum_over_time({service_name="claude-code"} | build_run="$run" | event_name="api_request" | unwrap <field> [$__range]))
  ```

  - One instant target for each of `cost_usd`, `input_tokens`, `output_tokens`,
    `cache_read_tokens` and `cache_creation_tokens`, with a `legendFormat` for each.
  - Panel and target `datasource` change to `{type: loki, uid: loki}`.
- `observability/README.md`, "Telemetry from build sessions": add two sentences.
  - The collector drops `user.email`, `user.id`, `organization.id` and
    `user.account_uuid`. Data stored before the fix still has them.
  - The run totals come from Loki events. Prometheus's counters reset when a session
    is relaunched.

## Order of work

1. **Owner:** `git checkout main && git pull`. Check that `git rev-parse HEAD:governance`
   gives `9a1ce59…`. Start a **new** session with plain `claude` (GOV-006, because the
   hash changed).
2. In the new session:
   - `git checkout -b fix/build-telemetry-gaps`
   - commit this plan, at `docs/execution-plans/plan/active/202612222048TW-build-telemetry-gaps.md`

   Don't stage `docs/execution-plans/plan/queued/`. That belongs to plan 202612222024TW.
3. Commit the two `xfail(strict=True)` tests on their own. Each reason names its bug. The
   message says why.
4. Collector fix, the README's identity sentence, and the first marker removed. Commit.
5. Dashboard fix, the README's totals sentence, and the second marker removed. Commit.
6. Check the new panel queries against live Loki, through
   `curl --noproxy '' … 127.0.0.1:3100`, with `127.0.0.1:3100` in `allowed_domains`.
   They must match the Goal's figures for `baseline`.
7. **Owner:** `docker compose -f observability/compose.yaml up -d --force-recreate collector`,
   then `docker compose -f observability/compose.yaml logs collector | tail`. Check for
   no config error.
8. Then the agent posts a synthetic OTLP log and gauge to `127.0.0.1:4318`. Both have
   `service.name=identity-check` and `user.email=check@example.invalid`. The agent then
   checks that Loki and Prometheus hold them without `user_email`. This is free, and
   `service.name` keeps it apart from `claude-code` data.
9. **Owner:** open Dashboards → Build telemetry on run `baseline`, and confirm the totals
   show $30.66.
10. Run the checks with the `verifier` subagent and paste them into Proof. Move this plan
    to `completed/` and commit. The owner pushes and opens the pull request.

Every commit carries `Governance: <git rev-parse HEAD:governance>` and
`Plan: 202612222048TW`.

## Risks

- **The core collector image might lack the `attributes` processor.** I expect it's in
  the `otelcol` core distribution, but haven't checked. It would show as a config error
  at step 7. If so, stop and ask: the fallback is the `-contrib` image, which changes
  `compose.yaml`.
- **Loki's `[$__range]` sums over the dashboard's time window.** A run partly outside
  the window shows a partial total. Every other panel has the same limitation already,
  so it's no regression.
- **Only new data is cleaned.** Loki and Prometheus keep the identity on data from before
  the fix. Plan 202612222024TW strips its exports separately.

## Proof

**Step 3, the `xfail` run** (`.venv/bin/pytest tests/governance/test_observability.py -q`):

```text
............xx                                                           [100%]
12 passed, 2 xfailed in 0.04s
```

**After step 4:** `13 passed, 1 xfailed in 0.04s`. **After step 5:**

```text
..............                                                           [100%]
14 passed in 0.02s
```

**Step 6, live Loki, 2026-12-22.** Each panel query with `$run=baseline` and `[14d]` for
`$__range`, through `curl --noproxy '' -G http://127.0.0.1:3100/loki/api/v1/query`:

```text
cost_usd: ["success","30.656900599999993"]
input_tokens: ["success","122228"]
output_tokens: ["success","397245"]
cache_read_tokens: ["success","67298233"]
cache_creation_tokens: ["success","1473272"]
```

All five match the Goal's figures.

**Step 7.** The owner recreated the collector. The `logs | tail` output wasn't in the
paste, but the collector accepted step 8's posts, so it started with the new config.

**Step 8, synthetic records, 2026-12-22.** One OTLP/HTTP log and one gauge went to
`127.0.0.1:4318`. Each had resource `service.name=identity-check`, plus record attributes
`user.email=check@example.invalid` and `check=202612222048TW`. Both returned
`HTTP 200 {"partialSuccess":{}}`. What was stored:

```text
--- Loki {service_name="identity-check"}
[{"check":"202612222048TW","detected_level":"unknown","service_name":"identity-check"}]
--- Prometheus {__name__=~"identity_check.*"}
[{"__name__":"identity_check","check":"202612222048TW","job":"identity-check"}]
--- Prometheus, same selector with user_email!="": 0 series
--- Loki {service_name="identity-check"} | user_email!="": 0 streams
```

`check` came through and `user_email` didn't, so the processor drops only the identity.

**Step 9, the owner's dashboard check, 2026-12-22.** Run `baseline`, last 14 days. The
dashboard's default 7 days showed no data, because the run was on 2026-12-11 (Risks). The
owner pasted the panel as it was before Decisions 6 and 7:

```text
Total cost (USD) and tokens per run

Value #A
30.7
Value #B
122228
Value #C
397245
Value #D
67298233
Value #E
1473272
```

The figures match the Goal. 30.7 is $30.6569, shown at one decimal place. The owner then
checked the named, formatted values at 16 px title size.

**Step 10, the `verifier` subagent, 2026-12-22, at `ac77fe1`.** It ran the same checks as
CI, which are ruff, vulture, mypy and the unit tests:

```text
$ echo '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh
Exit code: 0
Output: none
```

`app/` is unchanged (`git status --porcelain -- app` and `git diff HEAD --name-only -- app`
print nothing), so it ran no scripted session. It ran no integration tests (COST-001).

## Decisions

1. **No intent or spec.** The README exempts fixes that restore documented behaviour,
   and the owner chose to fix rather than track (2026-12-22).
2. **The totals come from Loki, not Prometheus.** That departs from spec requirement
   14's wording, "from Prometheus". Filtering Prometheus on the metric's own `build_run`
   would remove the join, but its counters reset when a session is relaunched:
   `max_over_time` gave $22.89 for the baseline build session, against $24.97 from
   Loki. Loki's per-event `cost_usd` is exact, and it's what every other panel uses.
3. **Drop the identity in the collector, not the launcher.** Claude Code has no setting
   that removes `user.email`, `user.id` or `organization.id`. The collector covers
   every session, launched or not.
4. **The processor goes in every pipeline**, traces included. Claude Code may send
   traces. Deleting absent keys is a no-op for the product agent.
5. **The dashboard description loses its note that Prometheus metric names are
   unconfirmed** (2026-12-22, during step 5). No panel reads Prometheus metrics after
   this fix, so the note was stale. Only the `run` variable still uses Prometheus.
6. **The totals are named with field overrides, not `legendFormat`** (2026-12-22, at
   step 9). Grafana names a Loki instant query's value `Value #<refId>` and ignores
   `legendFormat`, so the owner saw `Value #A` to `Value #E`. Each target gets a
   `byFrameRefID` override with a `displayName`. Cost uses the `currencyUSD` unit with
   2 decimals, and the tokens use `locale`. The unused `legendFormat`s are deleted.
   - The phase panels also have `Value #…` fields, but their transformations work on
     those names, so they never reach the screen. They're unchanged.
7. **The panel's titles are fixed at 16 px** (2026-12-22, at step 9). Grafana sizes stat
   titles from the panel's height, and "Cache-creation tokens" wrapped onto two lines.
   The owner approved the size.

## Owner actions

- Step 1: pull `main` and start a new session.
- Step 7: recreate the collector container.
- Step 9: confirm the dashboard.
- After completion: push, and open the pull request.
- Then plan 202612222024TW: move it from `plan/queued/` to `plan/active/` in its own
  new session.

## Verification

- `.venv/bin/pytest tests/governance/test_observability.py`: the new tests are `xfail`
  at step 3, and pass after steps 4 and 5.
- Step 6: the Loki figures match the Goal's.
- Step 8: the synthetic records arrive without `user_email`.
- Step 9: the dashboard shows $30.66.
- The verifier's full checks pass.
