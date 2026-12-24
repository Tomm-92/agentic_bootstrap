# Build report: run-202612231656

Written by `scripts/build_report.py`. Cost is Claude Code's estimate, from Loki's `api_request` events, not billing.

## By session

| Session | Requests | Cost | Input | Output | Cache read | Cache creation 5m | Cache creation 1h | First (UTC) | Last (UTC) |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| design | 44 | $5.20 | 4,523 | 60,006 | 8,298,246 | 0 | 292,120 | 2026-12-23 16:56 | 2026-12-23 18:44 |
| build | 268 | $20.85 | 118,358 | 258,169 | 21,757,937 | 1,484,869 | 529,977 | 2026-12-23 18:46 | 2026-12-24 07:37 |
| **All** | 312 | $26.05 |  |  |  |  |  |  |  |

## By phase

| Session | Phase | Agent type | Subagents | Requests | Cost | Minutes |
| --- | --- | --- | --- | --- | --- | --- |
| design | design | main thread | 0 | 44 | $5.20 | - |
| build | orchestration | main thread | 0 | 90 | $7.31 | - |
| build | skeleton | general-purpose | 1 | 27 | $2.20 | 8.0 |
| build | skeleton | verifier | 1 | 4 | $0.12 | 1.3 |
| build | A02 | general-purpose | 1 | 26 | $2.58 | 10.1 |
| build | A02 | verifier | 1 | 5 | $0.13 | 1.2 |
| build | slice-profile_csv | general-purpose | 1 | 13 | $0.97 | 3.3 |
| build | slice-profile_csv | verifier | 1 | 4 | $0.10 | 1.2 |
| build | slice-write_report | general-purpose | 1 | 15 | $0.89 | 3.7 |
| build | slice-write_report | verifier | 1 | 4 | $0.10 | 1.2 |
| build | slice-read_report | general-purpose | 1 | 19 | $1.55 | 217.4 |
| build | slice-read_report | verifier | 1 | 4 | $0.12 | 1.4 |
| build | A04 | general-purpose | 1 | 27 | $3.24 | 35.8 |
| build | A04 | verifier | 1 | 5 | $0.12 | 1.2 |
| build | A05 | general-purpose | 1 | 21 | $1.30 | 5.3 |
| build | A05 | verifier | 1 | 4 | $0.12 | 1.3 |

## By file: the 20 with the most bytes read

| Path | Reads | Writes | Bytes read | Phases |
| --- | --- | --- | --- | --- |
| `docs/execution-plans/spec/202612231702TW-agent-csv-report.md` | 3 | 1 | 97,482 | A04, A05, design, slice-write_report |
| `docs/execution-plans/plan/active/202612231702TW-agent-csv-report.md` | 8 | 19 | 79,224 | A04, A05, design, orchestration |
| `<outside>` | 2 | 3 | 40,413 | design, orchestration, slice-profile_csv |
| `docs/records/build-baseline/A00/spec.md` | 1 | 0 | 35,549 | design |
| `app/agent.py` | 1 | 0 | 22,544 | A05 |
| `docs/bootstrap-implementation/agent_governance.md` | 2 | 0 | 20,815 | A05, design |
| `.claude/skills/agent-builder/SKILL.md` | 1 | 0 | 17,565 | orchestration |
| `docs/execution-plans/handover-agent-gov.md` | 1 | 0 | 16,611 | design |
| `governance/rules.yaml` | 1 | 0 | 14,065 | design |
| `docs/records/build-baseline/README.md` | 1 | 0 | 12,025 | design |
| `docs/records/build-baseline/A00/build-session-handoff.md` | 1 | 0 | 11,082 | design |
| `docs/records/build-baseline/A00/intent.md` | 1 | 0 | 9,593 | design |
| `app/server.py` | 1 | 0 | 6,510 | A05 |
| `scripts/eval_pass_rate.py` | 1 | 1 | 6,012 | A04, orchestration |
| `docs/bootstrapper_tech_debt_tracker.md` | 1 | 3 | 5,653 | A05 |
| `scripts/check_activation.py` | 1 | 0 | 5,027 | A05 |
| `docs/records/security.md` | 1 | 2 | 3,554 | A05 |
| `README.md` | 1 | 2 | 3,252 | skeleton |
| `.claude/skills/agent-builder/step.md` | 1 | 0 | 2,495 | A04 |
| `docs/records/build-baseline/purpose-inputs.md` | 1 | 0 | 2,477 | design |

## Design milestones

| Milestone | First written (UTC) |
| --- | --- |
| Intent | 2026-12-23 17:03 |
| Spec | 2026-12-23 18:02 |
| Plan | 2026-12-23 18:41 |

## Waits

| Session | Your prompts | Permission prompts you answered |
| --- | --- | --- |
| build | 22 | 7 |
| design | 6 | 5 |

## Commits by phase

| Phase | Commits | Files changed | Lines added | Lines removed |
| --- | --- | --- | --- | --- |
| orchestration | 8 | 9 | 160 | 24 |
| A05 | 1 | 9 | 329 | 18 |
| A04 | 1 | 15 | 504 | 15 |
| slice-read_report | 1 | 4 | 98 | 8 |
| slice-write_report | 1 | 5 | 129 | 5 |
| slice-profile_csv | 1 | 3 | 208 | 2 |
| A02 | 1 | 25 | 1254 | 12 |
| skeleton | 1 | 16 | 785 | 191 |
| (none) | 1 | 9 | 92 | 227 |
| design | 1 | 9 | 1093 | 0 |

## Tool failures

| Tool | Failures | Calls |
| --- | --- | --- |
| `Bash` | 6 | 250 |
