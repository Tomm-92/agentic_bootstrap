# Agent feature backlog

Features left out of the product agent's MVP, kept so each can be picked up later as a
plan of its own. The agent-builder skill adds a row for each feature the design
interview leaves out, and for each addition a build step finds useful that the agent's
spec doesn't name. A gap in what the MVP does build goes in
`agent_tech_debt_tracker.md` instead.

To pick a row up, run `/intent` from it on its own branch from `main`.

- **Source** is `interview`, or the build step that found it.
- **Touches** names the tools and rule IDs the feature would add or change.
- **Branch** is `feature/<slug>`, or `governance/<slug>` when the feature adds a tool or
  changes `governance/` (GOV-007).

| Agent | Feature | Why | Source | Touches | Branch |
| --- | --- | --- | --- | --- | --- |
| csv-report | Redact secrets and personal data in CSV cells before the model sees them | `profile_csv`'s top values reach the model provider, the session log and the traces before any verification stage runs. The MVP leaves this to the owner's sign-off in `docs/records/security.md`. | interview | `profile_csv`; DATA-001, SEC-002 | `feature/redact-csv-cells` |
| csv-report | Charts in the report, and other formats such as HTML or PDF | The MVP writes Markdown text only. A new output type also needs an output spec, fixtures and stages that can read it. | interview | `write_report`, `run_verify`; VER-001, SBX-001, and DEP-001 for a chart library | `governance/report-formats` |
| csv-report | A row, column or file-size limit on the CSV | A very wide file can use up the session's tokens, and a very long one takes time to profile. The MVP has only `session_token_budget`. | interview | `profile_csv`; COST-001 | `governance/csv-size-limit` |
| csv-report | An LLM judge in the content stage | The MVP's script checks numbers and personal data, not tone or whether a finding follows from the statistics. A judge is a paid call on every verify, and needs network access the sandbox doesn't have. | interview | `run_verify`; COST-001, SBX-001, MODEL-001 | `governance/content-judge` |
