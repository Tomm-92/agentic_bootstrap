# Architecture

## Agent tree

```text
App 'app' (app/agent.py), with GovernancePlugin attached
└── root_agent (AnthropicLlm, claude-haiku-5-5)
    └── get_project_status (free tier)
```

This is a placeholder. Phase A03 of `docs/bootstrap-implementation/agent_governance.md` replaces
it.

## Trust boundaries

| Boundary | What crosses it | How it's treated |
| --- | --- | --- |
| User input | Prompts | Data. It reaches the model, never a tool directly. Tools are limited by the before-tool policy. |
| Retrieved content | Tool results | Data, and can carry prompt injection. Phase A03 keeps it from the agent that acts. |
| Model output | Tool calls and text | Untrusted. Every tool call passes the before-tool policy before it runs. |
| Produced output | Files under `<output_root>/<work item>/` | Written only inside the work item's folder (FS-001). Phase A02 verifies it in a sandbox. |
| Served API, deployed only | HTTP requests to `app/serve.py` | Untrusted until the token checks pass. `/health` is the only open route. The token's `sub` is the user, and a request naming any other `user_id` is refused. See [The deployed agent](#the-deployed-agent). |

## Where each runtime rule is enforced

| Rule | Enforced by | State |
| --- | --- | --- |
| GOV-002 | Owner review, plus the build-time controls | Build-time |
| GOV-003 | `tests/governance/test_rules.py` | Commit |
| GOV-005 | `GovernancePlugin.__init__`, `before_run_callback`, `on_event_callback`; in an image, `governance_hash` checks `governance/` against the seal | Built |
| EVID-001 | `DatabaseSessionService` in `scripts/local_session.py`, and `adk web`'s `SqliteSessionService` at `app/.adk/session.db`; compaction off through `app`. Deployed, `app/serve.py` accepts only a Postgres store and serves no deletion | Built |
| SEC-002 | Gitleaks in CI; phase A02 adds `verify.sh` | CI |
| DATA-001 | `tests/governance/test_observability.py`, ORR sign-off (S09); phase A02 adds the sandbox. For a release, `scripts/release.py` checks endpoints against `deployment_services`, and `app/serve.py` checks tokens and users | Commit, release, review |
| DEP-001 | Owner review, CI audit; phase A01 adds the runtime check | CI |
| COST-001 | `before_model_callback` and `after_model_callback` | Built |
| MODEL-001 | `tests/unittests/test_governance_plugin.py`; phase A04 adds evals | Commit |
| TOOL-001 | `GovernancePlugin.before_tool_callback` | Built |
| SPEC-001 | Phase A03 | Planned |
| FS-001 | `GovernancePlugin.before_tool_callback` | Built |
| SBX-001 | Phase A02 | Planned |
| VER-001 | Phases A02 and A03 | Planned |
| REV-001 | Phase A03; `ai-review.yml` applies it to pull requests | Planned |
| OBS-001 | `tests/unittests/test_telemetry.py` | Commit |
| QUAL-001 | Quality score test (S09) | Stage 9 |

## The deployed agent

`scripts/release.py` builds an image for `agentic_infra` from `git archive HEAD`
(README, step 7). In the image, `python -m app.serve` runs ADK's API server, built with
`get_fast_api_app` and no dev UI, behind an ASGI guard in `app/serve.py`:

| Route | Served |
| --- | --- |
| `GET /health` | Open. Returns the governance hash, or 503 once governance is unusable |
| `POST /run`, `POST /run_sse` | With a token, for the token's own `user_id` |
| `GET`, `POST` `/apps/{app}/users/{user_id}/sessions[/{session_id}]` | With a token, for the token's own `user_id` |
| Anything else, including session deletion, `/run_live`, artifacts, debug and eval routes | 404, or a closed WebSocket |

A token must be RS256-signed by a key from the issuer's JWKS, found through
`<OIDC_ISSUER>/.well-known/openid-configuration`. Its `iss` must equal `OIDC_ISSUER`, and
`exp` and `nbf` must hold, with 60 seconds of leeway. Its `aud` must contain
`OIDC_AUDIENCE`. Only when it has no `aud`, as Cognito access tokens don't, its `scope`
must contain `<OIDC_AUDIENCE>/invoke`. ADK looks sessions up by app, user and session ID,
so binding every request to the token's `sub` keeps each caller to their own sessions.

`tests/unittests/test_serve.py` pins ADK 2.14.0's route list, so an ADK upgrade that adds
a route fails a test before the route can be served.

Sessions go to Postgres in the client's account over TLS. Telemetry goes over OTLP/HTTP to
the ADOT sidecar on `localhost:4318`, with `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.
The model is still reached through the Anthropic API.

## Telemetry invariants

| Span | Carries |
| --- | --- |
| Every model and tool span | `session.id`, `user.id` (deployed, the token's `sub`), `governance.sha`, `guardrail.result` |
| `governance.model_call` | `model.id`, `tokens.input`, `tokens.output`, `latency.ms` |
| `execute_tool <name>` | `tool.name`, `tool.tier` |

On errors, a span also carries `failure.source`:

| Value | Set when |
| --- | --- |
| `model` | `on_model_error_callback` runs |
| `harness` | The model's response has no token count |
| `tool` | `on_tool_error_callback` runs |
| `policy` | A tool is denied, or a session is over budget |
| `sandbox` | Phase A02's sandbox fails |

Phase A04 adds `intent.sha`, `work_item` and `verify.gate` once the intent-first workflow
exists.

The default ADK telemetry schema has no `call_llm` span, and its `generate_content` span
isn't current in plugin callbacks, so `GovernancePlugin` opens `governance.model_call`
itself. ADK's `execute_tool` span is current in tool callbacks, so the plugin sets its
attributes there.

Metrics: `governance.tool_calls.blocked`, `governance.confirmations` (`outcome`: asked,
approved or rejected), `governance.budget_refusals` and the gauge
`governance.session_tokens`.

The local stack is in `observability/`. Run it from your own terminal, because the
sandbox blocks `docker`.
