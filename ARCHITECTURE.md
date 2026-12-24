# Architecture

## Agent tree

```text
App 'app' (app/agent.py), with GovernancePlugin attached
└── root_agent: the planner (claude-haiku-5-5)
    ├── propose_intent (free)
    ├── approve_intent (confirm)
    │
    ╞══ trust boundary: only ApprovedIntent crosses it ══
    ├── analyst_agent: the executor (inherits claude-haiku-5-5)
    │   ├── profile_csv (free)
    │   ├── write_report (confirm)
    │   └── run_verify (confirm, only to acknowledge high findings)
    │
    └── reviewer_agent: the reviewer (claude-sonnet-5-5)
        └── read_report (free)
```

The planner is the only agent that sees the conversation. Each sub-agent is a `single_turn`
agent, called as a tool, that sees only its validated input and can't transfer. The analyst
takes `ApprovedIntent`, `{request, work_item}`, and the reviewer takes `{work_item}`.

## Trust boundaries

| Boundary | What crosses it | How it's treated |
| --- | --- | --- |
| User input | Prompts | Data. It reaches the model, never a tool directly. Tools are limited by the before-tool policy. |
| Planner to executor | `ApprovedIntent` only | The user approves the whole request in `approve_intent`'s confirmation. `analyst_agent`'s `before_agent_callback` refuses any other request or work item (SPEC-001). It never gets the conversation. |
| CSV content | Column names and cell values, from `input/` | Untrusted input inside the executor: it can carry prompt injection past the planner. The analyst is told to treat it as data. |
| Model output | Tool calls and text | Untrusted. Every tool call passes the before-tool policy before it runs. |
| Produced output | Files under `<output_root>/<work item>/` | Written only inside the work item's folder (FS-001). `AGENT_OUTPUT_ROOT` can only narrow `<output_root>` to a folder inside it, or the agent doesn't start. `scripts/verify.sh` scans it in a container with no network, credentials or host variables (SBX-001). The reviewer is refused until the gate opens (VER-001). |

## Where each runtime rule is enforced

| Rule | Enforced by | State |
| --- | --- | --- |
| GOV-002 | Owner review, plus the build-time controls | Build-time |
| GOV-003 | `tests/governance/test_rules.py` | Commit |
| GOV-005 | `GovernancePlugin.__init__`, `before_run_callback`, `on_event_callback`; in the image, the hash sealed into `governance.sha` at build time | Built |
| EVID-001 | `DatabaseSessionService` in `scripts/local_session.py`, in Postgres in `app/server.py` when deployed, and `adk web`'s `SqliteSessionService` at `app/.adk/session.db`; compaction off through `app` | Built |
| SEC-002 | Gitleaks in CI, and the `secrets` stage of `scripts/verify.sh` | CI, built |
| DATA-001 | `tests/governance/test_observability.py`, ORR sign-off (S09); `scripts/verify.sh` gives the sandbox no TTY, and nothing calls `docker exec` | Commit, review, built |
| DEP-001 | Owner review, CI audit; no runtime check, because the agent has no package ecosystems | CI |
| COST-001 | `before_model_callback` and `after_model_callback` | Built |
| MODEL-001 | `tests/unittests/test_governance_plugin.py`; `scripts/eval_pass_rate.py` runs the eval cases against the real model | Commit, paid run |
| TOOL-001 | `GovernancePlugin.before_tool_callback` | Built |
| SPEC-001 | `approve_intent`'s confirmation, and `refuse_unapproved` in `app/agent.py` | Built |
| FS-001 | `GovernancePlugin.before_tool_callback` | Built |
| SBX-001 | The container flags in `scripts/verify.sh`, and `run_verify` in `app/agent.py`, its only caller | Built |
| VER-001 | The gate from `scripts/sandbox/run_stages.py`; `run_verify`'s confirmation of high findings, and `refuse_unverified`, in `app/agent.py` | Built |
| REV-001 | `tests/unittests/test_adk_conventions.py`; `ai-review.yml` applies it to pull requests | Commit |
| OBS-001 | `tests/unittests/test_telemetry.py` | Commit |
| QUAL-001 | Quality score test (S09) | Stage 9 |

## Telemetry invariants

| Span | Carries |
| --- | --- |
| Every model and tool span | `session.id`, `user.id`, `governance.sha`, `guardrail.result` |
| Every model and tool span, once a request is approved | `intent.sha`, `work_item`, `verify.gate`, `verify.findings.<severity>` for each severity in `thresholds.yaml` |
| `governance.model_call` | `model.id`, `tokens.input`, `tokens.output`, `latency.ms` |
| `execute_tool <name>` | `tool.name`, `tool.tier` |

The verify attributes hold the report's state when the call starts, so `run_verify`'s result
shows from the next span. `verify.gate` is `none`, and the counts are 0, before a verify and
after a write.

On errors, a span also carries `failure.source`:

| Value | Set when |
| --- | --- |
| `model` | `on_model_error_callback` runs |
| `harness` | The model's response has no token count |
| `tool` | `on_tool_error_callback` runs |
| `policy` | A tool is denied, or a session is over budget |
| `sandbox` | `run_verify` gets no gate, because `scripts/verify.sh` failed or left no readable summary |

The default ADK telemetry schema has no `call_llm` span, and its `generate_content` span
isn't current in plugin callbacks, so `GovernancePlugin` opens `governance.model_call`
itself. ADK's `execute_tool` span is current in tool callbacks, so the plugin sets its
attributes there.

Metrics: `governance.tool_calls.blocked`, `governance.confirmations` (`outcome`: asked,
approved or rejected), `governance.budget_refusals`, `governance.verify.runs` (`gate`, and
`first_pass`: whether it was the work item's first run) and the gauge
`governance.session_tokens`.

The local stack is in `observability/`. Run it from your own terminal, because the
sandbox blocks `docker`.
