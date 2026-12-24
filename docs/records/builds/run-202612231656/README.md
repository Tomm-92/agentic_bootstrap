# Build record: run `run-202612231656`, the `csv-report` agent

**Outcome: discarded.** The first run of the agent-builder skill, made on 2026-12-23 and
2026-12-24 to test the skill and record its telemetry. The agent was never meant to be
kept, so its branch, `governance/agent-build-csv-report`, isn't merged.

| | |
| --- | --- |
| Plan | `202612231702TW` (archived in `design/`) |
| Code | Tag `build/run-202612231656`, at `d5271b8` |
| Governance | `af2e2c4` after the first proposal was applied |
| Cost | $26.05: design $5.20, build $20.85, over 312 API requests |
| Work after the build | $12.71 up to about 10:45 UTC on 2026-12-24, under the label `run-202612231656-post` |

**These documents are evidence, not live intents, specs or plans.** Links inside them point
to paths on the tagged commit.

## Against the baseline

The baseline (`docs/records/build-baseline/`) cost $23.96: design $5.69, build $18.27. This
run's design cost $0.49 less and its build $2.58 more. Read that with care:

- One run of each is noisy, and the baseline's figure leaves out its handoff ($1.63).
- The build stopped for hours twice, so its elapsed times include waiting.
- `slice-read_report` shows 217.4 minutes in the report for the same reason.

## What the run taught us

- **The final proposal failed a unit test once applied.** The build had tested only the live
  rules. A review in a later session found it.
- **No step reviewed the code.** One review after the build found six bugs that every check
  had passed. Five were reproduced with a scripted model, and one was read in the code:
  1. After any confirmation, the analyst sees the user's latest chat, not the approved
     request (SPEC-001).
  2. An old confirmation accepts newer high findings it never showed (VER-001).
  3. An empty second review is recorded with the first one's verdict (EVID-001, REV-001).
  4. Phone numbers with brackets, and card numbers followed by more digits, aren't found.
  5. Card numbers from a numeric column, which end in `.0`, aren't found.
  6. `run_verify` has no time limit, so a sandbox that hangs stops the agent.
- **The bugs weren't fixed.** Commit `f567b39` holds a test for each, marked `xfail`.
- **Never run:** the verification sandbox in a real container, and a real model.

The changes these call for are in `docs/bootstrapper_tech_debt_tracker.md`, in the rows
that name plan 202612231702TW, and in the draft intent `202612240818TW`.

## Files

- `report.md`: the report `scripts/build_report.py` wrote.
- `design/`: the intent, spec, plan and two handoffs, byte for byte.
- `telemetry/loki-<run>-<day>-<hour>.json.gz`: every Loki event, one file for each UTC hour
  that had any. The `-post` run was still going, so its export stops at about 10:45.
- `telemetry/prometheus-<run>.json.gz`: every Claude Code series, raw samples.
- `telemetry/{files,phases,runs}.jsonl`: these runs' rows from `output/build-telemetry/`.

Prompts and responses were already `<REDACTED>` at source. A search for the owner's name,
email address, home folder and account fields found none, and gitleaks found no secrets.

## Method

Exported on 2026-12-24 with the two queries in the baseline's "Method", for the labels
`run-202612231656` and `run-202612231656-post`. To check the totals, run this in
`telemetry/`:

```bash
gzip -dc loki-run-202612231656-2*.json.gz | jq -n -r '
  [inputs.data.result[].stream | select(.event_name == "api_request")]
  | group_by(.build_session)[]
  | [.[0].build_session, length, (map(.cost_usd | tonumber) | add * 100 | round / 100)] | @tsv'
```

```text
build	268	20.85
design	44	5.2
```
