---
id: '202612222024TW'
rules: [SCOPE-001, SCOPE-002, GOV-002, GOV-004, GOV-006, GOV-007, EVID-001, DATA-001, SEC-001]
scope_paths:
  - docs/records/build-baseline/**
  - docs/execution-plans/**
---

# Plan 202612222024TW: build-baseline

## Context

The baseline run of `agent_governance.md` (run label `baseline`, 2026-12-11) was made
only to measure the current process before it becomes the agent-builder skill. The
agent it built (A00, the CSV-report agent) will never merge, and is being discarded.
But the run's evidence lives only in places that can disappear:

- `governance/agent-purpose`, which was never pushed: the A00 handoff with the figures
  and queries, the handover update, and intent, spec and plan A00.
- `output/build-telemetry/` (gitignored): `phases.jsonl`, `runs.jsonl`, and the Loki
  and Prometheus exports made on 2026-12-22. Prometheus's default 15-day retention
  drops the run's samples from about 2026-12-26.

The exports also corrected the recorded figures. The build session ran on after A05
finished, still under the `baseline` label: $1.63 for writing the handoff at
18:00–18:08, and $5.07 for relaunches at 20:11–20:52. The true baseline is design $5.69
plus build $18.27, which is **$23.96**, not the $25.60 recorded. The per-part figures
are unchanged.

This plan commits the evidence to `main`, with the personal fields stripped, so the
skill's intent can be based on it.

## Goal

Intent: none (archives the A00 baseline run's evidence; docs only, no code, governance or protected paths)

Delivered on branch `docs/build-baseline`, from `main` after build-telemetry and plan
202612222048TW (the dashboard and collector fix) have both merged:

- a baseline record with the corrected figures, the method and the caveats
- the raw telemetry exports, with `user_email`, `user_id` and `organization_id`
  removed
- a purpose-inputs file for the skill's run
- the A00 documents, archived verbatim
- the handover brought up to date

## Files that change

All are new, apart from the last one.

- `docs/records/build-baseline/README.md`: the record.
  - The run: dates, session IDs, the starting commit `29bbb94`, governance `9c99874`,
    and Claude Code versions 2.1.345 and 2.1.346.
  - Cost and time by session and by phase, joining `phases.jsonl` on `agent_id`.
  - The build-session split by time window (above), and the reason the
    $25.60/$19.90 in the handoff differ.
  - The method: the exact Loki and Prometheus queries and the jq used, so the skill's
    run is measured the same way. Loki events are the source of truth. Prometheus's
    `max_over_time` runs low after the 20:33/20:36 relaunches reset the counters
    ($22.89 against $24.97).
  - Caveats:
    - The dashboard's cost panels were wrong for a two-session run until plan
      202612222048TW fixed them. Before that fix, the collector also passed
      `user_email`, `user_id` and `organization_id` through, which is why the exports
      need stripping.
    - The design session included a live interview.
    - Cost figures are Claude Code's estimate, not billing.
    - The skill's run will start from a newer `main` (governance `9a1ce59`), not
      `29bbb94`.
    - One run each is noisy: trust only large differences.
    - End the skill run's measurement when its last part's verifier finishes, or put
      post-build work under another label.
- `docs/records/build-baseline/telemetry/`:
  - `loki-baseline-{16..21}.json` and `prometheus-baseline.json`: the exports, compacted
    by `jq -c`, with the three personal fields deleted. About 3.5–4 MB.
  - `loki-cost-by-agent.json`, from step 4 of the export.
  - `phases.jsonl` and `runs.jsonl`, copied as they are. They hold no personal fields.
  - Content fields (`prompt`, `prompt_text`, `response`) are already `<REDACTED>` at
    source.
- `docs/records/build-baseline/purpose-inputs.md`: one line per row of
  `agent_governance.md` "1. Purpose interview", holding the accepted answer from intent
  and spec A00. It's the file the skill's run is started with ("The purpose inputs are
  in …").
- `docs/records/build-baseline/A00/`: archived byte for byte from
  `governance/agent-purpose`:
  - `intent.md`, `spec.md` and `plan.md` (Decisions 1–32, verifier proof per part)
  - `build-session-handoff.md`

  A short header line in the README says these describe a discarded agent, and are not
  live intents or specs.
- `docs/execution-plans/handover-agent-gov.md`: bring in `5feeb21`'s update, with these
  changes:
  - corrected figures, pointing to the record
  - the stale "local `main` vs `origin/main`" and merge-order notes dropped
  - open decision 2 settled: the agent is discarded
  - decision 1 settled: use `purpose-inputs.md`
  - under step 7, the A00 loose ends that affect the skill: the README still describes
    dice/prime after a build, and there's no durable handoff location

## Order of work

Steps 1–3 are for the owner, before the build session.

1. **Owner:** merge the build-telemetry pull request (done 2026-12-22), then plan
   202612222048TW's pull request. Then run `git checkout main && git pull`.
2. **Owner:** start a **new** Claude Code session at the repo root with plain `claude`
   (one plan per session, GOV-006). Optionally push or tag `governance/agent-purpose`
   as an off-machine archive before deleting it locally.
3. In that session:
   - `git checkout -b docs/build-baseline`
   - move this plan from `docs/execution-plans/plan/queued/` to
     `docs/execution-plans/plan/active/202612222024TW-build-baseline.md`
   - commit it
4. Copy the A00 files with `git show governance/agent-purpose:<path> > <dest>`. Check
   that each one matches with `cmp` against `git show`. Commit.
5. Strip and copy the telemetry. For each Loki file:
   `jq -c 'del(.data.result[].stream.user_email, .data.result[].stream.user_id, .data.result[].stream.organization_id)'`
   Do the same with `.metric.` for Prometheus. Then check:
   - With jq: no key named `user_email`, `user_id` or `organization_id` remains.
   - A grep for the owner's email, and for every `user_id` and `organization_id` value
     read from the originals, finds 0 matches.
   - `gitleaks dir docs/records/build-baseline` is clean.

   Commit.
6. Write `README.md` and `purpose-inputs.md`, recomputing every figure from the
   committed files with the jq in the README's method section. Commit.
7. Update `handover-agent-gov.md`. Commit.
8. Run the checks: ruff, mypy, vulture, unit and governance tests. Use the `verifier`
   subagent and paste its output into Proof.
9. Move this plan to `completed/` and commit. The owner pushes and opens the pull
   request.

Every commit carries the `Governance:` and `Plan: 202612222024TW` trailers.

## Risks

- **gitleaks flags a high-entropy ID** (`client_request_id`, `request_id`) as a secret.
  It would show in step 5's local run, or in CI. If it does, stop and ask. Don't add a
  `.gitleaksignore` without the owner.
- **A personal value survives under another field.** The grep in step 5 uses the actual
  values from the originals, not just the field names.
- **Repo size.** About 4 MB of JSON in one commit. It's fine for git, but it's
  permanent.

## Proof

**Step 4, `cmp` of each A00 copy** against `git show governance/agent-purpose:<path>`,
before the commit and again against the committed blobs:

```text
committed ok: intent.md
committed ok: spec.md
committed ok: plan.md
committed ok: build-session-handoff.md
```

**Step 5, the strip checks** on `docs/records/build-baseline/`:

- **jq:** a recursive search for keys named `user_email`, `user_id` or
  `organization_id` finds 0 in every file, `phases.jsonl` and `runs.jsonl` included.
- **grep:** the three distinct personal values, read from the originals (the owner's
  email, the `user_id` and the `organization_id`), held in a scratch file so they
  aren't printed. `grep -rF -f` gives 0 matches in the copies, against 5 files in the
  originals.
- **gitleaks 8.30.1:** `gitleaks dir docs/records/build-baseline` reports
  `no leaks found` (3.56 MB), and again after step 6's files were added.
- **Nothing else changed:** each copy, after `jq -S`, equals its original with the three
  fields deleted. The stream counts are 524, 2111, 128, 0, 353 and 0, which is 3,116
  events. `loki-cost-by-agent.json` is the same under `jq -S`, and the two `.jsonl`
  files are byte-identical.

**Step 6, the figures recomputed** from the committed files, with the README's jq:

```text
build	380	18.27	109894	267752	39338800	945349	17:02	17:55
design	88	5.69	6261	80892	12004424	213607	16:35	17:01
handoff	20	1.63	44	21569	3971822	51102	18:00	18:08
relaunch	47	5.07	6029	27032	11983187	263214	20:11	20:52
```

- Design $5.69 and build window $18.27, so the baseline is $23.96.
- Parts A01–A05 are $0.48 / $3.44 / $5.11 / $3.34 / $1.91, each matching
  `loki-cost-by-agent.json`.
- Prometheus gives build $22.89 and design $5.69. Loki's build session total is
  $24.97.
- The four windows sum to $30.66, and their tokens to 122,228 input, 397,245 output,
  67,298,233 cache read and 1,473,272 cache creation. Plan 202612222048TW's live-Loki
  check gives the same figures.

**Step 8, the verifier,** at `11511c0`:

```text
All checks passed.

1. Command, run from /Users/thomaswilkinson/Projects/agentic_bootstrap:
   `echo '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh`
   Exit code: 0
   Output: none. The hook prints nothing when every check passes, so I can't give separate results for ruff (lint and format), vulture, mypy, the unit tests and the governance tests. The 0 exit with no output covers all of them.

2. Commands: `git status --porcelain -- app` and `git diff HEAD --name-only -- app`
   Output: both printed nothing. That means nothing in app/ has changed, so I did not run `scripts.local_session`. I passed no `--real` and ran no integration tests.
```

The hook prints nothing on success, so its five commands were also run one by one, for
visible output:

```text
$ .venv/bin/ruff check --config ruff.toml --output-format concise .
All checks passed!
$ .venv/bin/ruff format --check --config ruff.toml .
39 files already formatted
$ .venv/bin/vulture app tests scripts --min-confidence 80
(no output, exit 0)
$ .venv/bin/mypy
Success: no issues found in 39 source files
$ .venv/bin/pytest -q -x
708 passed, 1 deselected in 50.44s
```

## Decisions

1. **No intent or spec.** Docs only, and the owner chose it (2026-12-22).
2. **Full exports, stripped**, rather than a slim file. The owner chose it (2026-12-22).
   The field list comes from every key in the exports: only `user_email`, `user_id` and
   `organization_id` are personal, and the content fields are already redacted.
3. **Branch from `main` after build-telemetry merges.** The owner chose it. The handover
   exists only there.
4. **The A00 files go under `docs/records/`, not `intent/`, `spec/` or `plan/`.** That
   keeps them out of the chain check, and stops them reading as live intents or specs.
5. **The copies are shell writes (`git show >`, `jq >`) inside `scope_paths`.** They are
   byte-exact and verified, where the Write tool would retype 1,500 lines. No acceptance
   line is added: the A00 files keep their own, set by the owner on 2026-12-11.
6. **Agent-specific loose ends from A00 are dropped with the agent:**
   - the CodeGuard tracker row
   - `eval_pass_rate.py`
   - the alert PromQL
   - `ARCHITECTURE.md`'s `sandbox` source

   Bootstrap gaps that affect the skill go to the handover.
7. **The two gaps found in the run are fixed, not tracked** (owner, 2026-12-22). Plan
   202612222048TW fixes the dashboard's two-session cost join and the identity fields
   reaching the collector, before this plan. Neither gets a tracker row.

Made during the build (2026-12-22):

8. **The export commands in the README are the ones the owner ran,** pasted into the
   planning session (`1aa0e0bf-…`). They were taken from that session's transcript, not
   reconstructed. No repo session ran them.
9. **The build window ends at the owner's handoff prompt (18:00:06).** It includes
   $0.21 for the orchestrator's final report after A05's verifier returned (17:54:57 to
   17:55:23), which is build work. So the caveat says to end the skill run's
   measurement at the orchestrator's report after the last verifier, not at the
   verifier itself.
10. **Two session IDs beyond design and build carry `baseline`** (`e6bbf675-…`,
    `1af4fe0e-…`, the relaunches). They made no API requests, so they cost nothing. The
    README names them.
11. **`phases.jsonl` is copied as it is,** as planned, so it holds non-baseline rows (the
    `e2e-check` run, and a verifier on 2026-12-22). The README says so, and the
    `agent_id` join ignores them.
12. **`purpose-inputs.md` has one bullet per interview row,** wrapped at the repo's line
    width rather than literally one line each.
13. **The handover drops one stale note the plan didn't list:** the "other untracked
    files on `main`" paragraph. Both governance-check files are now tracked.
14. **The handover adds one owner step:** delete the old local `governance/agent-purpose`
    branch before the skill's run, because its design session creates that branch again.
    This is the plan's optional push or tag, plus the reason it matters.
15. **No tech-debt row is added.** The A00 loose ends that affect the skill are in the
    handover's step 7, which plans the stage that resolves them (AGENTS.md).
16. **Reopened 2026-12-22 at the owner's request** to add one loose end to the
    handover's step 7: the fixed branch and plan names (`governance/agent-purpose`,
    `A00`). They allow one agent build at a time, so the skill's intent should name
    each agent's branch. Reopened rather than given a new plan, because a second plan
    can't share this branch (GOV-007), as plan 202612042212TW was reopened before. The
    edit is docs only, so no protected path changes.

## Owner actions

- Merge plan 202612222048TW, pull `main`, and start a new session (steps 1–2).
- Optional: push or tag `governance/agent-purpose` before deleting it.
- After the plan completes: push `docs/build-baseline` and open the pull request.

## Verification

- Step 5's checks: jq, grep and gitleaks.
- The figures recomputed from the committed files match the table above.
- `cmp` shows each A00 copy is byte-identical.
- The verifier's run of the repo checks passes, and the output is pasted into Proof.
