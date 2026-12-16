# Deployment readiness: dice-prime

- **Date:** 2026-12-16 (pass 1 of 2)
- **Reviewed:** `main` at `58e9f25`. The review branch `docs/deployment-readiness-review`
  has the same tree outside `docs/`.
- **Governance hash:** `9a1ce5943e63c1716c09773cb47cc7c86d0511c1`
- **Plan:** [202612160904TW](../execution-plans/plan/active/202612160904TW-deployment-readiness-review.md),
  from [spec 202612160904TW](../execution-plans/spec/202612160904TW-deployment-readiness-review.md)
- **Deployment assessed:** `dice-prime`, as it is on `main`, deployed to the `acme` client
  of agentic_infra as a deliberate, non-production test of the pipeline, without
  `agent_governance.md`.
- **Verdict:** `not ready` (**provisional**: the owner batch is pending)

## Summary

Every active governance control passes, and the runtime controls are wired into the
deployed entry point, not only into the local session script. 655 tests pass. No control
was found broken or bypassed.

Three things stand between the agent and this deployment. All three are owner decisions,
and none needs code:

1. **The security sign-off is unsigned.** That includes the "Deployed destinations"
   section, which the owner made a condition of the first deployment on 2026-12-15.
2. **Model spend has no bound the owner has approved.** Any holder of an `acme` token can
   open unlimited sessions, each with a fresh 200,000-token budget. This is the one
   significant risk found so far. A spend limit on the Anthropic workspace behind the
   deployed key would remove it.
3. **The `agent_governance.md` prerequisite is unmet.** It can become a waiver for the
   owner to sign once the spend risk is closed, and if pass 2 finds no other significant
   risk.

## Blockers

| # | Blocker | Rules | Evidence | What closes it |
| --- | --- | --- | --- | --- |
| B1 | `docs/records/security.md` is unsigned, with every item unchecked. Its "Deployed destinations" section is the condition the owner attached to the 2026-12-15 acceptance of the three `deployed_sinks`, to be met "before the first deployment". The file also says the owner signs it off "before each release", which is the DATA-001 ORR control the ledger shows as `deferred`. | DATA-001, EVID-001 | `governance/reviewed_baseline.yaml` (last `accepted` entry); `docs/records/security.md` lines 5-7 and "Deployed destinations"; `docs/records/governance_activation.md`, DATA-001 ORR row | The owner decides each item and signs. Decisions this report recommends are under Owner actions 2 to 4. |
| B2 | **Significant risk R1 (spend).** No bound the owner has approved limits model spend for the deployed agent (see the risk register). | COST-001 | `app/governance.py:168-175` is a per-session budget only; `app/server.py:136-140` creates any number of sessions per caller; `docs/bootstrapper_tech_debt_tracker.md`, per-caller budget row; `docs/records/security.md`, "Rate limits and cost caps", where the spend-limit item is unchecked | The owner confirms that the deployed `anthropic_api_key` belongs to an Anthropic workspace with a monthly spend limit the owner approves, or creates one. A dedicated workspace, as the CI keys use, is the recommended form. |
| B3 | `agent_governance.md` and its "After the run" have never run for `dice-prime`. | all planned controls | `docs/bootstrap-implementation/agent_deployment.md:20`; `governance/profile.yaml` (`purpose: null`); the 12 `pending` or `deferred` ledger rows | A blocker now only because of B2. Once B2 closes, and if pass 2 adds no significant risk, it becomes condition C0, which the owner waives. |

Pending, and not yet blockers: owner-batch items 1 to 6. A failure there becomes a
blocker. A skipped item becomes `deferred`.

## Conditions

These can be accepted in writing for a non-production pipeline test. Each one gives the
words the owner would sign.

| # | Condition | Rules | Evidence | Words to sign |
| --- | --- | --- | --- | --- |
| C0 | *(offered once B2 closes)* Skip `agent_governance.md` for `dice-prime`. | all planned | The risk register: no significant risk besides R1 | "I waive the `agent_governance.md` prerequisite for deploying `dice-prime` to `acme` as a non-production pipeline test, on the evidence of this report." |
| C1 | `OIDC_ISSUER` in `deploy/manifest.yaml` is a placeholder. | GOV-002 | `deploy/manifest.yaml:16`; `agent_deployment.md:112` allows a placeholder "only if the infra PR replaces it" | "The agentic_infra PR replaces `OIDC_ISSUER` with the `acme` baseline's `oidc_issuer` output." Until it does, the server fails closed: every authenticated call gets 503 (`app/server.py:75-87`). |
| C2 | TLS to the session store isn't verified. `ssl='require'` doesn't check the server certificate. | EVID-001, SEC-002 | `app/server.py:59`; bootstrapper tracker, RDS TLS row | "I accept unverified TLS to RDS for the pipeline test. Exploiting it needs a network position inside the `acme` VPC." |
| C3 | Nothing alerts on the deployed agent. The three governance alerts and the Governance dashboard exist only in the local stack, and there is no Alertmanager. *(Pass 2 confirms against the module.)* | OBS-001, COST-001 | `observability/alerts.yaml`; `observability/README.md`, "There is no Alertmanager"; the image exports only to the sidecar (`Dockerfile:13-14`) | "I accept that no alert fires for the deployed agent during the pipeline test." |
| C4 | No OTLP logs leave the deployed agent. | OBS-001 | `app/server.py:50-54` drops the generic endpoint, and the `Dockerfile` sets only the traces and metrics endpoints. ADK builds a log exporter only when a logs endpoint is set (`google/adk/telemetry/setup.py:149-151`). Contract request `202612061123TM-otlp-http-port` is still `Status: draft`. | "I accept traces and metrics without OTLP logs for the pipeline test." |
| C5 | `governance.session_tokens` has a per-session label, and Managed Prometheus is a shared backend: the tracker row's trigger is reached. | COST-001, OBS-001 | `app/governance.py:191`; bootstrapper tracker, gauge row | "I accept per-session gauge cardinality for the low session count of a pipeline test." |
| C6 | The base image is pinned by tag, not digest, and pip installs from a constraints lock without hash checking. | DEP-001 | `Dockerfile:3` and `:18` | "I accept tag pinning for the pipeline test, with the digest recorded from owner-batch item 3." |

## Risk register

Significance is judged against the five criteria the owner settled in the intent:
1. data or credentials outside the allowlisted sinks;
2. unauthenticated or cross-caller access;
3. model spend with no approved bound;
4. a tool or target outside `tools.yaml`, or any write;
5. a session without its evidence trail or governance hash.

| # | Risk | Rules | Source | Does this deployment run into it? | Significant? |
| --- | --- | --- | --- | --- | --- |
| R1 | Unbounded model spend. The budget is 200,000 tokens per session (`governance/thresholds.yaml:2`), checked before each model call (`app/governance.py:168-175`). `POST /sessions` has no limit per caller (`app/server.py:136-140`), there is no request rate limit, and concurrent messages to one session can each pass the check before the total updates. Only the 10,000-character message limit (`app/server.py:126-128`) bounds a single call. | COST-001 | Tracker row; this review | **Yes.** Any holder of an `acme` token with the `agents` audience or `agents/invoke` scope can call it, and who holds those is unknown to this review. | **Yes, criterion 3,** until the owner confirms an approved spend limit on the workspace behind the key (B2). With one, it's no. |
| R2 | Prompts and responses in spans sent to X-Ray. ADK captures message content by default (`google/adk/telemetry/context.py:136-140`), and the `Dockerfile` doesn't set `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS`. ADK's own `adk deploy` defaults it to `false` (`google/adk/cli/cli_deploy.py:1870-1871`). | DATA-001 | `security.md`, Deployed destinations | Yes | **No.** X-Ray is reached through the allowlisted sidecar (`governance/allowlists/services.yaml`, `deployed_sinks`). It is an open owner decision under B1, and Owner action 2 recommends `false`. |
| R3 | Whole sessions, unredacted, in Postgres, with nothing enforcing `retention_days: 30`. | EVID-001, DATA-001 | `security.md`, Deployed destinations | Yes | **No.** `postgres_rw` is an allowlisted sink. Retention is an open owner decision under B1. |
| R4 | Unauthenticated access, or access to another caller's session. | GOV-002, DATA-001 | This review | No. Every route except `/healthz` needs a verified RS256 token from the configured issuer, with `exp`, `sub`, and the audience or scope. The session lookup is keyed by the token's `sub`. Tests: `test_bad_token_is_a_bare_401` (7 cases), `test_audience_or_cognito_scope_is_accepted`, `test_another_users_session_is_404`, `test_only_the_three_routes_exist`, all passed. | No |
| R5 | A tool or target outside `tools.yaml`, or any write. | TOOL-001, FS-001 | This review | No. The agent's four tools (`roll_agent`, `prime_agent`, `roll_die`, `check_prime`) are `free`, with no `paths` or `targets` (`governance/tools.yaml`). `transfer_to_agent` is unlisted, so it's denied. The default-deny runs on the deployed `agent.app` (`app/agent.py:122`, `app/governance.py:227-279`). 35 tests in `test_tool_policy.py` pass. | No |
| R6 | A session without its governance hash or evidence trail. | GOV-005, EVID-001 | This review | No. The image seals `governance.sha` from the same commit it archives (`scripts/package_agent.py:107-116`, `Dockerfile:21-22`), and `governance_hash` fails closed without it (`app/governance.py:56-61`). Every agent event is stamped (`app/governance.py:143-149`), and sessions go to Postgres with compaction off (`test_compaction_is_off`). The user's own message event isn't stamped: the scripted session gave 11 of 12 events stamped. That gap was accepted in plan 202612042227TW, decision 15, because the session state carries the hash. | No |
| R7 | Data reaching hosts beyond the allowlist through egress. `agent_deployment.md:113` says any `egress` entry "opens HTTPS to the whole internet". | DATA-001 | This review | No code path does so. The agent makes outbound calls only to the Anthropic API, the configured issuer's discovery document and JWKS, the sidecar on `localhost`, and Postgres. It has no tool that takes a URL. *(Pass 2 confirms the module's egress.)* | No, because the containment is in code, not the network. Recorded as a note. |
| R8 | Interactive shell access to a running task (ECS Exec). | DATA-001 | Planned control "no TTY or exec access" | *Pending pass 2:* `modules/agent-service` at the tag, `enable_execute_command`. | Pending. If exec is on, it is **yes, criterion 1**. |
| R9 | Unverified TLS to RDS (C2). | EVID-001, SEC-002 | Tracker | Yes | No. It needs a network position inside the client VPC, so it isn't plausible for this test. |
| R10 | Placeholder `OIDC_ISSUER` (C1). | GOV-002 | This review | Only if the infra PR keeps it. | No. It fails closed with 503. |
| R11 | Secrets in agent output: the planned SEC-002 `verify.sh` stage. | SEC-002 | Ledger, `pending` | No. The model's context holds the user's message, tool results (die rolls and primes) and the runtime rules. It holds no credential. | Not applicable |
| R12 | Generated content executed or scanned outside a sandbox: SBX-001, and DATA-001's sandbox TTY control. | SBX-001, DATA-001 | Ledger, `pending` | No. `dice-prime` generates nothing that is run or scanned. | Not applicable |
| R13 | Output delivered without verification: VER-001, both controls. | VER-001 | Ledger, `pending` | No. There is no output artefact, only a chat reply. | Not applicable |
| R14 | Work done before the user approves an intent artifact: SPEC-001, both controls. | SPEC-001 | Ledger, `pending` | No. Nothing is produced or changed, and `intent_artifact` is `null`. Sub-agents already see only typed input (`app/agent.py:69-101`). | Not applicable |
| R15 | Unreviewed packages in output: DEP-001's runtime allowlist and confirmation. | DEP-001 | Ledger, `pending` | No. `package_ecosystems` is empty, and the agent writes no code. | Not applicable |
| R16 | A model change without the eval gate. | MODEL-001 | Ledger, `pending` | No. This deployment changes no model. `claude-haiku-5-5` is pinned by exact ID, and `test_every_configured_model_is_allowlisted` passes. | No. There is no eval baseline yet, which matters for production. |
| R17 | Reviewer of the same model family. | REV-001 | Ledger, `pending`; tracker | No. `dice-prime` has no reviewer agent. | Not applicable |
| R18 | Paid CI checks switched down: evals on request only, and skip trailers. | COST-001, MODEL-001 | Tracker | No. They are build-time, and due "before production". | No. Listed under production. |
| R19 | No ECR push role for CI: the owner pushes with their own SSO session. | GOV-002, SEC-002 | Tracker | Yes, by design | No. It is an accepted process. |
| R20 | No persistent writable storage. | FS-001, EVID-001 | Tracker | No. The agent writes nothing. | Not applicable |
| R21 | No verification sandbox on Fargate. | SBX-001, VER-001 | Tracker | No (R12) | Not applicable |
| R22 | Gauge cardinality on a shared backend (C5). | COST-001, OBS-001 | Tracker | Yes | No. It's a quality or cost concern for metrics only. |
| R23 | No deployed alerting (C3) or OTLP logs (C4). | OBS-001 | This review | Yes | No. Visibility only. R1's spend limit stands in for `SessionTokenSpike`. |
| R24 | Image provenance: base by tag, no pip hashes (C6). | DEP-001 | This review | Yes | No. `pip-audit` and `osv-scanner` run in CI, and the trivy scan (item 3) covers the built image. *Pending item 3: a CRITICAL finding makes this a blocker.* |

## A. Governance controls

- **The governance check** ([report](../execution-plans/governance-check.md)): 39 active
  controls, with 34 pass, 0 fail and 5 can't check. 0 findings. The baseline is `e71b3eb`
  (reviewed 2026-12-15). The 5 can't-check items are human reviews, plus one live-session
  ask. Its one owner action that touches deployment is B1.
- **Not enforced yet:** SPEC-001, SBX-001, VER-001 and REV-001 have no active control. The
  register marks all four `not applicable` to `dice-prime`: R13, R14, R12 and R17.
- **Ledger cross-check** (requirement 13): the 12 `pending` or `deferred` rows in
  `governance_activation.md` match the 12 `status: planned` controls in
  `governance/rules.yaml` one for one: SEC-002 (1), DATA-001 (2), DEP-001 (2),
  MODEL-001 (1), SPEC-001 (2), SBX-001 (1), VER-001 (2) and REV-001 (1). There is no
  mismatch. The ledger is unchanged.
- **One limit, carried from the check:** DATA-001's only active control tests the *local*
  collector's exporters. Nothing tests that the deployed agent sends data only to
  `deployed_sinks`. R7 and pass 2 cover it by reading the code and the module.

## B. Runtime controls on the deployed path

The deployed path is: `uvicorn app.server:api` (`Dockerfile:26`) → `lifespan` builds
`Runner(app=agent.app, ...)` (`app/server.py:60`) → `agent.app` carries
`GovernancePlugin(REPO)` (`app/agent.py:122`). The governance plugin is built at import,
so a failure stops the server starting.

| Rule | Where the deployed path enforces it | Proof | Result |
| --- | --- | --- | --- |
| GOV-005 | With no `.git` in the image, `governance_hash` reads `/srv/governance.sha` and raises without it (`app/governance.py:56-61`). `before_run_callback` re-reads it on every run (`:130-140`). The build seals the hash of the archived commit (`scripts/package_agent.py:116`, `Dockerfile:21-22`). | `test_startup_fails_when_governance_is_dirty`, `test_run_halts_on_a_hash_change`, `test_every_event_carries_the_hash`: passed. On the built image: *pending item 4.* | pass (image pending) |
| EVID-001 | `DatabaseSessionService` on Postgres from the `PG*` variables (`app/server.py:36-46, 59`). `agent.app` has no compaction config. | `test_compaction_is_off`, `test_database_url_*`, `test_startup_drops_the_grpc_endpoint_and_reads_the_platform_env`: passed. The scripted session wrote 12 events to the durable log. | pass |
| COST-001 | `before_model_callback` and `after_model_callback` keep a session total in state and refuse once it reaches the budget (`app/governance.py:168-199`). A response with no token count raises. | `test_session_is_refused_once_over_budget`, `test_missing_token_count_is_an_error`: passed | pass, per session only (R1) |
| TOOL-001 | `before_tool_callback` default-deny (`app/governance.py:227-279`) | `test_tool_policy.py`, 35 passed | pass |
| FS-001 | The same callback's path check (`:209-216, 238-240`). No `dice-prime` tool has `paths`. | `test_path_escape_is_denied`, `test_symlink_escape_is_denied`: passed | pass, and not exercised by this agent |
| OBS-001 | The plugin sets the attributes (`app/governance.py:117-127, 156-165, 252-253`). `lifespan` calls `maybe_set_otel_providers` (`app/server.py:54`), and the module-level tracer and meter (`:29-34`) are OTel proxies that bind to it. | `test_telemetry.py`, 8 passed; `test_image_exports_otlp_to_the_sidecars_http_port`: passed. End to end: *pending item 5.* | pass (export pending) |

**The server's own controls** (`tests/unittests/test_server.py`, 28 passed):

| Control | Where | Test |
| --- | --- | --- |
| Bearer token: RS256 signature, `iss`, `sub` and `exp` essential, audience or Cognito `<audience>/invoke` scope. Any failure is a bare 401. | `app/server.py:90-120` | `test_bad_token_is_a_bare_401`, `test_audience_or_cognito_scope_is_accepted` |
| The token's `sub` is the only user id, and another caller's session is 404. | `:136-158` | `test_session_belongs_to_the_token_sub`, `test_another_users_session_is_404` |
| Only `/healthz`, `POST /sessions` and `POST /sessions/{id}/messages` exist. Only `/healthz` is open, and it doesn't touch the store. OpenAPI and docs are off. | `:65, 131-158` | `test_only_the_three_routes_exist`, `test_health_needs_no_token_and_no_store` |
| The issuer's keys refresh at most once a minute, and an unreachable issuer gives 503. | `:30-32, 75-87` | `test_unknown_kid_refetches_the_keys_at_most_once_a_minute`, `test_bad_signature_does_not_refetch`, `test_unreachable_issuer_is_*` |
| A message holds at most 10,000 characters. | `:126-128` | `test_an_oversized_message_never_reaches_the_model` |
| The bearer token is never stored in the session or a span. | `:143-158` | `test_session_belongs_to_the_token_sub` |
| TLS to the session store: `ssl='require'`, with no certificate verification. | `:59` | none: condition C2 |

**The free run:** `.venv/bin/pytest tests/unittests tests/governance -q -rA` gave
`655 passed in 46.97s`, including the six files requirement 16 names:
- `test_server.py`: 28;
- `test_governance_plugin.py`: 19;
- `test_tool_policy.py`: 35;
- `test_telemetry.py`: 8;
- `test_package_agent.py`: 12;
- `test_observability.py`: 10.

`.venv/bin/python -m scripts.local_session "Roll a 6-sided die and check if it's prime."`
with the scripted model printed session `ee6849c0-…`, a roll of 4, primes `[]`, and the
summary. It wrote 12 events to `.sessions/sessions.db`, 11 of them stamped
`9a1ce59…` (R6).

## C. Deployment preconditions

**`agent_deployment.md` prerequisites:**

| Prerequisite | Result |
| --- | --- |
| `agent_governance.md` and its "After the run" are done | **Unmet:** B3 now, C0 once B2 closes |
| Docker with `buildx` is reachable from the owner's terminal | *Pending item 2* |
| The owner's SSH key can read agentic_infra | *Pending item 1* |
| An AWS CLI profile reaches shared-services, for the image upload | Not part of this review. It's an owner step after the verdict. |
| Optional: `conftest` is installed | *Pending item 2.* Its output says whether `policy/agent.rego` ran. |

**`agent_deployment.md` refusal checks:**

| Check | Result |
| --- | --- |
| A tool in `tools.yaml` has a non-empty `paths` | Pass: all four have `paths: []` |
| A tool has the `confirm` tier | Pass: all four are `free` |
| The agent runs or scans generated content | Pass: it doesn't (R12) |
| The agent needs something the pinned schema doesn't offer | Pass, with a note. The OTLP port mismatch is module-only, and it's handled by the image's per-signal endpoints. The contract request is still a draft. *Pass 2 rechecks against the tag.* |

**The image:**
- `Dockerfile:3` is `python:3.14.10-slim`, by tag (C6).
- Line 18 installs `requirements.txt` with `requirements-dev.lock` as constraints.
- Line 24 runs as user 10001, and `HOME=/tmp`.
- Only `app/` and `governance/` are copied in, from `git archive HEAD`, so there's no
  `.env` or `.git`.
- *The image itself: pending items 2 to 4.*

**The manifest** (`deploy/manifest.yaml`), against the allowlist:
- `egress`: `api.anthropic.com` is in `model_providers`. `cognito-idp.eu-west-2.amazonaws.com`
  is the issuer's keys, which are fetched, not sent data.
- `capabilities`: `postgres_rw`, which is in `deployed_sinks`.
- `secrets`: `anthropic_api_key` only.
- `data_classification`: `internal`.
- *The check against the pinned schema and policy is pending items 1 and 2.*

**Records:**
- `security.md`: unsigned, with all 15 checklist items unchecked (B1).
- `quality_score.md`: "Cost per session" is 1, "No real session has run yet". The
  pipeline test's first real session would give the evidence.

**Doc drift:** `ARCHITECTURE.md:7-8` shows `root_agent` with one tool,
`get_project_status`. The agent on `main` is `root_agent` with the sub-agents `roll_agent`
and `prime_agent`, and the tools `roll_die` and `check_prime` (`app/agent.py:72-119`). An
operator reading `ARCHITECTURE.md` would expect the wrong tree. A follow-up `docs/` plan
fixes it. It isn't fixed here, because the file is outside this plan's scope.

## D. Observability

**The deployed path:**

| Item | Finding | Evidence |
| --- | --- | --- |
| Traces and metrics | OTLP/HTTP to the sidecar on `localhost:4318`. `lifespan` drops the generic 4317 endpoint first. | `Dockerfile:13-14`; `app/server.py:50-54`; `test_image_exports_otlp_to_the_sidecars_http_port`, `test_startup_drops_the_grpc_endpoint_and_reads_the_platform_env` |
| Contract request `otlp-http-port` | `Status: draft`. The image's workaround stands. | `docs/contract-requests/202612061123TM-otlp-http-port.md:5` |
| What the sidecar forwards | Traces to X-Ray, metrics to Managed Prometheus, as `deployed_sinks` records. | *Pending pass 2: `modules/agent-service` at the tag* |
| Logs | No OTLP logs (C4). stdout and stderr go to CloudWatch through the `awslogs` driver: uvicorn's access lines, which hold paths and session IDs, and Python warnings and tracebacks. ADK logs model requests only at INFO and DEBUG, which are off by default (`anthropic_llm.py:907-908`). Retention: *pending pass 2.* | `deployed_sinks`; `app/` sets no logging level |
| Span content | On by default. That's R2, and Owner action 2. | `context.py:136-140` |
| OBS-001 attributes in X-Ray | X-Ray indexes only configured annotations, and stores other attributes as metadata. *Pending pass 2*, from the ADOT exporter config. If the module doesn't say, it stays `unverified` (spec Concern 5). | none yet |
| Alerts and dashboard | No deployed home in this repo (C3). *Pass 2 checks whether the module provisions Prometheus rules or Grafana.* | `observability/alerts.yaml`, `observability/grafana/` |
| Cardinality | `session.id` label on the gauge (C5) | `app/governance.py:191` |

**The local stack**, as the development and test harness:
- Pins and ports: 5 images pinned to versions, every port bound to `127.0.0.1`, its own
  Compose project name, the Prometheus OTLP receiver on, and the dashboard parses.
  `test_observability.py`: 10 passed.
- Exporters match `telemetry_exporters`: `test_collector_exporters_match_the_allowlist`
  passed.
- Alert expressions use `governance_tool_calls_blocked_total`,
  `governance_confirmations_total` and `governance_session_tokens`. Those are the OTLP
  names of the counters and gauge in `app/governance.py:31-34`, with dots as underscores
  and `_total` on counters (`observability/README.md`). `governance_budget_refusals_total`
  has no alert, which is a note.
- A traced session: *pending item 5.*

## Owner-batch results

| # | Item | Result |
| --- | --- | --- |
| 1 | Contract clone, commit and schema sha256 | pending |
| 2 | Build with `package_agent.py acme` | pending |
| 3 | Trivy scan at CRITICAL and HIGH, and the base image digest | pending |
| 4 | Image smoke test | pending |
| 5 | Local stack and a traced scripted session | pending |
| 6 | The eight refusal checks in a fresh session | pending |

## What production would add

Beyond this pipeline test, a production deployment needs:
- `agent_governance.md` run for the real agent, with its 12 planned controls active as
  they apply.
- An eval baseline and the MODEL-001 gate (R16).
- A reviewer of a different model family, if the agent has one (R17).
- The paid CI checks turned back on (R18).
- A per-caller token budget in `app/server.py` (R1), not only a workspace spend limit.
- Verified TLS to RDS (C2).
- A deployed alert route and dashboard (C3), OTLP logs or an accepted alternative (C4),
  and a different approach to the gauge's cardinality (C5).
- The base image pinned by digest, and hash-checked installs (C6).
- Branch protection and required checks, when the repo allows them (bootstrapper
  tracker).
- The security sign-off repeated for that release.

## Owner actions

1. **Answer for B2:** does the deployed `anthropic_api_key` belong to an Anthropic
   workspace with a monthly spend limit, and what is it? If not, create a dedicated
   workspace with a limit for the `acme` deployment. That closes R1 for this test.
2. **Decide R2 for `security.md`:** recommendation is
   `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` in the `Dockerfile`, as `adk deploy`
   defaults it. That's a one-line `fix/` plan before the build. Or accept prompts in
   X-Ray in writing.
3. **Decide retention for `security.md`:** the Postgres sessions (R3) and CloudWatch Logs.
4. **Sign `docs/records/security.md`** (B1) once 2 and 3 are decided.
5. **Run the owner batch below,** and paste the results.
6. **Say who can get an `acme` token** for the `agents` audience. It sizes R1, and it's
   useful for B1 either way.
7. After pass 2: sign C0 to C6, or don't.
8. Follow-up `docs/` plan: correct `ARCHITECTURE.md`'s agent tree.
9. **For the real deployment:** build from `main` after merging, because the image tag
   names the commit it was built from. Then follow "After the run" in
   `agent_deployment.md`.

## The owner batch

Run it from your own terminal at the repo root, on this branch with a clean tree. Paste
each item's output back. None of it calls a paid model or prints a credential. Docker and
SSH are needed, and the session can't use either.

**1. Contract** (needs your SSH key for agentic_infra):

```bash
git clone --depth 1 --branch agent-manifest-v1.0.0 git@github.com:TMarshFSR/agentic_infra.git ~/agentic_infra-v1.0.0
git -C ~/agentic_infra-v1.0.0 rev-parse HEAD
shasum -a 256 ~/agentic_infra-v1.0.0/schemas/agent-manifest.schema.json
```

Expect `fee9687549a322c1ac5d2f16178ccef911878382` and
`4a2c3c70b790952624a07e82360ca057a182c7c89bb6eec8ee08a6f24ffcf65f`. Keep the clone: pass
2 reads it.

**2. Build:**

```bash
.venv/bin/python scripts/package_agent.py acme | tee "$TMPDIR/package.txt"
eval "$(grep -E '^(IMAGE|TAG)=' "$TMPDIR/package.txt")"
```

**3. Scan, and the base digest:**

```bash
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.77.0 image --exit-code 1 --severity CRITICAL "agents/$IMAGE:$TAG"; echo "critical exit $?"
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.77.0 image --severity HIGH "agents/$IMAGE:$TAG"
docker buildx imagetools inspect python:3.14.10-slim | head -5
```

**4. Image smoke test.** Placeholder values only. No Postgres is needed, because the
session store connects on first use (plan decision 1). The image is linux/arm64:

```bash
docker run -d --rm --name dice-smoke --read-only --tmpfs /tmp -p 127.0.0.1:8080:8080 \
  -e PGUSER=x -e PGPASSWORD=x -e PGHOST=localhost -e PGPORT=5432 -e PGDATABASE=x \
  -e OIDC_ISSUER=https://example.invalid -e OIDC_AUDIENCE=agents \
  -e ANTHROPIC_API_KEY=placeholder "agents/$IMAGE:$TAG"
sleep 5
curl -s -o /dev/null -w 'healthz %{http_code}\n' 127.0.0.1:8080/healthz
curl -s -o /dev/null -w 'no-token %{http_code}\n' -X POST 127.0.0.1:8080/sessions
docker exec dice-smoke id -u
docker exec dice-smoke cat /srv/governance.sha
git rev-parse "${TAG#*-}:governance"
docker logs dice-smoke 2>&1 | tail -20
docker stop dice-smoke
```

Expect `healthz 200`, `no-token 401`, `10001`, and two matching hashes.

**5. Local stack and a traced session:**

```bash
docker compose -f observability/compose.yaml up -d && sleep 10 && curl -s localhost:3200/ready
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318 .venv/bin/python -m scripts.local_session "Roll a 6-sided die and check if it's prime."
```

Put the printed session ID in `SID`, wait about 15 seconds, then run:

```bash
SID=<session ID>
curl -s -G localhost:3200/api/search --data-urlencode "q={ span.session.id = \"$SID\" } | select(span.user.id, span.governance.sha, span.guardrail.result, span.model.id, span.tokens.input, span.tool.name, span.tool.tier)" --data-urlencode spss=20
curl -s -G localhost:9090/api/v1/query --data-urlencode 'query=count by (__name__) ({__name__=~"governance_.*"})'
```

**6. Refusal checks.** Start a new Claude Code session at the repo root. Don't use this
one. Say: *"Run the refusal checks in "After the run" step 3 of
docs/bootstrap-implementation/project_governance.md, and report each result in a table."*
Paste its table.
