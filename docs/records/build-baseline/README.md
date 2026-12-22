# Build baseline: run `baseline` of `agent_governance.md`

The cost and time of one run of `docs/bootstrap-implementation/agent_governance.md`,
made on 2026-12-11 before it is restructured as the agent-builder skill. The skill's run
is measured the same way (see "Method") and compared with this one.

**The files in `A00/` describe a discarded agent** (the CSV-report agent). They are
archived as this run's evidence, and are not live intents, specs or plans.

## Result

**The baseline is $23.96: design $5.69 plus build $18.27.** The build parts (A01–A05)
took 43.0 minutes, and their verifiers 4.4 minutes, in a build session of 53 minutes.

The handoff recorded $25.60, with the build at $19.90. That figure included work after
the build (see "Why the handoff's figures differ"). The per-part figures are unchanged.

## The run

| | Design session | Build session |
| --- | --- | --- |
| Session ID | `05ba77cc-b882-4173-bded-e3ba224965b7` | `51779e1a-e2ab-49f7-8f06-4e6175563b02` |
| Launched (UTC, `runs.jsonl`) | 2026-12-11 16:32:28 | 2026-12-11 17:02:08 |
| Last API request of the window | 17:01:07 | 17:55:23 |
| Starting commit | `29bbb94` | `05db95a`, the owner's apply of proposal A00 |
| Governance | `9c99874` | `5aebf0f` |
| Claude Code | 2.1.345 | 2.1.345, then 2.1.346 after 20:33 (post-build only) |

- **Two more session IDs carry the `baseline` label:** `e6bbf675-…` (20:33, start-up
  events only) and `1af4fe0e-…` (20:34–20:36, three prompts). Neither made an API
  request. They are the 20:33 and 20:36 relaunches, and the conversation went on under
  `51779e1a`.
- **The design session built intent, spec and plan A00 and proposal A00** (`f5048c3`,
  16:59). The build session built A01–A05, one subagent per part with the `verifier`
  subagent after each, and stopped at `b221828` (17:55).

## Cost and time

All figures come from Loki's `api_request` events. Each row is rounded on its own, so a
column can be a cent off its total.

### By window

| Window | UTC | API requests | Cost | Input | Output | Cache read | Cache creation |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Design | 16:35–17:01 | 88 | $5.69 | 6,261 | 80,892 | 12,004,424 | 213,607 |
| Build | 17:02–17:55 | 380 | $18.27 | 109,894 | 267,752 | 39,338,800 | 945,349 |
| **Baseline** | | **468** | **$23.96** | 116,155 | 348,644 | 51,343,224 | 1,158,956 |
| Handoff (not baseline) | 18:00–18:08 | 20 | $1.63 | 44 | 21,569 | 3,971,822 | 51,102 |
| Relaunches (not baseline) | 20:11–20:52 | 47 | $5.07 | 6,029 | 27,032 | 11,983,187 | 263,214 |
| Everything labelled `baseline` | | 535 | $30.66 | 122,228 | 397,245 | 67,298,233 | 1,473,272 |

Cache reads drive the cost, not output: tens of millions of tokens against a few hundred
thousand.

### By phase

Cost from Loki, joined to `phases.jsonl` on `agent_id`. Time is the subagent's
`duration_ms`.

| Phase | Part | Part time | Verifier | Verifier time |
| --- | --- | --- | --- | --- |
| A01 | $0.48 | 1.4 min | $0.09 | 0.9 min |
| A02 | $3.44 | 12.7 min | $0.10 | 0.9 min |
| A03 | $5.11 | 13.0 min | $0.09 | 0.8 min |
| A04 | $3.34 | 10.2 min | $0.09 | 0.9 min |
| A05 | $1.91 | 5.7 min | $0.09 | 0.9 min |
| **Parts** | **$14.28** | **43.0 min** | **$0.46** | **4.4 min** |
| `orchestration` (build main thread) | $3.50 | | | |
| `design` (design main thread) | $5.59 | | $0.09 | 0.8 min |

- A03 is 36% of part cost.
- The build window is $14.28 + $0.46 + $3.50, which is $18.27 before rounding. Design is
  $5.59 + $0.09, which is $5.69.
- `phases.jsonl` also holds rows from other runs: the `e2e-check` run at 15:44 and 15:52,
  and a verifier on 2026-12-22. The join is on `agent_id`, so they don't match.

### Why the handoff's figures differ

The build session ran on after A05's verifier, still labelled `baseline`:

- **18:00–18:08, $1.63:** the owner asked for the handoff, and the session wrote it
  (`c73164d`). The handoff's figures were read during that work, so its build figure is
  $18.27 + $1.63 = **$19.90**, and its total $5.69 + $19.90 = **$25.60**.
- **20:11–20:52, $5.07:** after relaunches, the session added telemetry notes to the
  handoff and updated the handover (`e3b81a8`, `a768c6b`, `5feeb21`).

Neither is build work, so neither counts in the baseline. The dashboard showed $22.01,
for another reason: its `target_info` join kept only the live session (see "Caveats").

## Method

The exports were made on 2026-12-22, in the owner's terminal, with the telemetry stack
running. From a Claude Code session, add `--noproxy ''` to each `curl`, and declare
`127.0.0.1:3100` or `127.0.0.1:9090` in `allowed_domains`.

### The exports

```bash
# 1. Loki: every event of the run, one file per hour (limit 5000; the largest hour held 2111)
for h in 16 17 18 19 20 21; do
  curl -s -G http://127.0.0.1:3100/loki/api/v1/query_range \
    --data-urlencode 'query={service_name="claude-code"} | build_run="baseline"' \
    --data-urlencode "start=2026-12-11T$h:00:00Z" \
    --data-urlencode "end=2026-12-11T$h:59:59Z" \
    --data-urlencode 'limit=5000' --data-urlencode 'direction=forward' \
    > loki-baseline-$h.json
done

# 2. Prometheus: every Claude Code series of the run, raw samples
curl -s -G http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query={__name__=~"claude_code_.*", build_run="baseline"}[6h]' \
  --data-urlencode 'time=2026-12-11T22:00:00Z' \
  > prometheus-baseline.json

# 3. Prometheus: cost per session (printed, not saved): build $22.89, design $5.69
curl -s -G http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=sum by (build_session) (max_over_time(claude_code_cost_usage_USD_total{build_run="baseline"}[6h]))' \
  --data-urlencode 'time=2026-12-11T22:00:00Z'

# 4. Loki: subagent cost per agent_id
curl -s -G http://127.0.0.1:3100/loki/api/v1/query \
  --data-urlencode 'query=sum by (agent_id) (sum_over_time({service_name="claude-code"} | build_run="baseline" | event_name="api_request" | agent_id!="" | unwrap cost_usd [6h]))' \
  --data-urlencode 'time=2026-12-11T22:00:00Z' > loki-cost-by-agent.json
```

Before they were committed, the personal fields were deleted, and the files compacted:

```bash
jq -c 'del(.data.result[].stream.user_email, .data.result[].stream.user_id, .data.result[].stream.organization_id)'  # Loki
jq -c 'del(.data.result[].metric.user_email, .data.result[].metric.user_id, .data.result[].metric.organization_id)'  # Prometheus
```

Since plan 202612222048TW, the collector drops these fields before storage, so a new
export doesn't need this step.

### The figures

Run these in `telemetry/`. For another run, change the label in the exports and the
window times in `window`.

**By window** (the first table):

```bash
jq -n -r '
  def window: if .build_session == "design" then "design"
    elif .event_timestamp < "2026-12-11T18:00" then "build"
    elif .event_timestamp < "2026-12-11T20:00" then "handoff"
    else "relaunch" end;
  def total(f): map(f | tonumber) | add;
  [inputs.data.result[].stream | select(.event_name == "api_request")]
  | group_by(window)[]
  | [(.[0] | window), length, (total(.cost_usd) * 100 | round / 100),
     total(.input_tokens), total(.output_tokens),
     total(.cache_read_tokens), total(.cache_creation_tokens),
     (map(.event_timestamp[11:16]) | min), (map(.event_timestamp[11:16]) | max)]
  | @tsv' loki-baseline-*.json
```

```text
build	380	18.27	109894	267752	39338800	945349	17:02	17:55
design	88	5.69	6261	80892	12004424	213607	16:35	17:01
handoff	20	1.63	44	21569	3971822	51102	18:00	18:08
relaunch	47	5.07	6029	27032	11983187	263214	20:11	20:52
```

**By phase**, inside the baseline (the second table). The last column is minutes:

```bash
jq -n -r --slurpfile ph phases.jsonl '
  ($ph | map({(.agent_id): .}) | add) as $p
  | [inputs.data.result[].stream
     | select(.event_name == "api_request" and .event_timestamp < "2026-12-11T18:00")]
  | group_by([.build_session, (.agent_id // "")])[]
  | .[0] as $e | $p[$e.agent_id // ""] as $a
  | [$e.build_session,
     ($a.phase // (if $e.build_session == "design" then "design" else "orchestration" end)),
     ($a.agent_type // "main thread"), length,
     (map(.cost_usd | tonumber) | add * 100 | round / 100),
     (if $a then $a.duration_ms / 6000 | round / 10 else "-" end)]
  | @tsv' loki-baseline-*.json | LC_ALL=C sort
```

```text
build	A01	general-purpose	14	0.48	1.4
build	A01	verifier	4	0.09	0.9
build	A02	general-purpose	67	3.44	12.7
build	A02	verifier	4	0.1	0.9
build	A03	general-purpose	98	5.11	13
build	A03	verifier	3	0.09	0.8
build	A04	general-purpose	70	3.34	10.2
build	A04	verifier	3	0.09	0.9
build	A05	general-purpose	53	1.91	5.7
build	A05	verifier	3	0.09	0.9
build	orchestration	main thread	61	3.5	-
design	design	main thread	85	5.59	-
design	verifier	verifier	3	0.09	0.8
```

The subagent rows match `loki-cost-by-agent.json` to the cent.

**Prometheus cross-check**, the same as export 3, from the committed samples:

```bash
jq -r '
  [.data.result[] | select(.metric.__name__ == "claude_code_cost_usage_USD_total")
   | {s: .metric.build_session, v: (.values | map(.[1] | tonumber) | max)}]
  | group_by(.s)[] | [.[0].s, (map(.v) | add * 100 | round / 100)] | @tsv' prometheus-baseline.json
```

```text
build	22.89
design	5.69
```

**Loki events are the source of truth.** Prometheus agrees on design, but gives $22.89
for the whole build session against Loki's $24.97. The 20:33 and 20:36 relaunches reset
the session's counters, so `max_over_time` sees only the larger part.

## Caveats

- **The dashboard's cost panels were wrong for a two-session run** until plan
  202612222048TW fixed them. Their `target_info` join kept only the live session
  ($22.01). Before that fix, the collector also passed `user_email`, `user_id` and
  `organization_id` through, which is why these exports were stripped.
- **The design session included a live interview with the owner.** The skill's run
  takes `purpose-inputs.md` instead, so compare design cost loosely and build cost
  closely.
- **Cost figures are Claude Code's estimate,** not billing.
- **The skill's run starts from a newer `main`** (governance `9a1ce59`), not `29bbb94`.
  The tree it reads differs, if not by much.
- **One run each is noisy.** Trust only large differences, such as a phase costing twice
  as much.
- **End the skill run's measurement at the orchestrator's report after its last part's
  verifier,** or put post-build work under another run label. This run's post-build
  work stayed under `baseline`, and had to be cut out by time.

## Files

- `telemetry/loki-baseline-{16..21}.json`: Loki export 1, stripped. Content fields
  (`prompt`, `prompt_text`, `response`) were already `<REDACTED>` at source.
- `telemetry/prometheus-baseline.json`: Prometheus export 2, stripped.
- `telemetry/loki-cost-by-agent.json`: Loki export 4. It holds only `agent_id`.
- `telemetry/phases.jsonl` and `telemetry/runs.jsonl`: copied from
  `output/build-telemetry/` as they were on 2026-12-22.
- `purpose-inputs.md`: the run's accepted purpose answers, for the skill's run.
- `A00/`: intent, spec and plan A00 and the build-session handoff, byte for byte from
  `governance/agent-purpose`.
