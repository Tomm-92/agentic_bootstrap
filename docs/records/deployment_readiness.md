# Deployment readiness: dice-prime

- **Date:** 2026-12-19 (final; pass 1 was 2026-12-16)
- **Reviewed:** `main` at `58e9f25`. The image was built from the review branch at
  `56df7e4`, whose `app/`, `governance/`, `Dockerfile`, `requirements*`, `deploy/` and
  `scripts/` are identical to `main`: `git diff --stat main 56df7e4 -- …` is empty.
- **Governance hash:** `9a1ce5943e63c1716c09773cb47cc7c86d0511c1`
- **Plan:** [202612160904TW](../execution-plans/plan/completed/202612160904TW-deployment-readiness-review.md),
  from [spec 202612160904TW](../execution-plans/spec/202612160904TW-deployment-readiness-review.md)
- **Deployment assessed:** `dice-prime`, as it is on `main`, deployed to the `acme` client
  of agentic_infra as a deliberate, non-production test of the pipeline, without
  `agent_governance.md`.
- **Contract read:** `TMarshFSR/agentic_infra` at `agent-manifest-v1.0.0`. The annotated tag
  `7951f64` points to commit `fee9687`, and the schema's sha256 is `4a2c3c70…`, both as
  pinned. It was fetched over HTTPS as the owner's GitHub account. The SSH key on this
  machine belongs to another account.
- **Verdict:** `not ready`. Five blockers are open (B1 to B5). Every owner-batch item has
  been run, and none is deferred.

## Summary

The agent and its image hold up:
- no active governance control fails: 34 pass, and the 5 the check can't prove are listed
  in its report;
- a fresh session under the armed settings was refused on all eight refusal checks;
- the runtime controls are wired into the deployed entry point;
- the built image starts as a non-root user on a read-only root, with the governance hash
  sealed in, and refuses an unauthenticated session;
- the scan has no CRITICAL findings.

The contract confirms ECS Exec is off and the sidecar sends only traces and metrics.

**What stops the deployment is the target, not the agent.** The pinned contract's
`clients/acme/client.yaml` declares `environment: prod` and
`data_classification: personal` ("UK GDPR personal data (tenants)"). It already runs a
production `repairs-triage` agent. That contradicts the non-production test the owner
approved.

Four consequences follow:
- `dice-prime` would share `acme/anthropic_api_key` with that agent, so no spend limit
  could be set for the test alone;
- `acme` has no token issuer configured, so the test couldn't make an authenticated call;
- `acme`'s agents stack can't deploy any agent at the tag: it sources `agent-service` at
  `agent-service-v1.4.0`, and agentic_infra has no such tag;
- agentic_infra's README says `acme` is an *example* client.

So the first question for the owner is whether `acme` is real.

**Five blockers remain:**
1. **B1:** the `security.md` sign-off, an owner decision;
2. **B2:** the spend bound, which `acme`'s shared key makes harder;
3. **B3:** the `agent_governance.md` prerequisite;
4. **B4:** the choice of target;
5. **B5:** the client stack's missing module ref, an agentic_infra fix.

The recommended way through is a dedicated non-production test client in agentic_infra,
with its own key and spend limit, its own Cognito pool with admin-created users only, and
its `agent-service` source pointed at a tag that exists. That closes B2, B4 and B5
together, and leaves B1 and the waiver (C0) for the owner to sign.

## Blockers

| # | Blocker | Rules | Evidence | What closes it |
| --- | --- | --- | --- | --- |
| B1 | `docs/records/security.md` is unsigned, with all 15 items unchecked. Its "Deployed destinations" section is the condition the owner attached to the 2026-12-15 acceptance of the three `deployed_sinks`, to be met "before the first deployment". The file also says the owner signs it off "before each release", which is the DATA-001 ORR control the ledger shows as `deferred`. | DATA-001, EVID-001 | `governance/reviewed_baseline.yaml` (last `accepted` entry); `docs/records/security.md:5` and "Deployed destinations"; ledger, DATA-001 ORR row | The owner decides each item and signs. The decisions this report recommends are Owner actions 3 to 5. |
| B2 | **Significant risk R1 (spend).** No bound the owner has approved limits model spend for the deployed agent. In `acme`, the key is shared with `repairs-triage`: the module resolves every secret as `<client>/<name>`, and both manifests ask for `anthropic_api_key`. A workspace limit on that key would cap a production agent too. | COST-001 | `app/governance.py:168-175` (per session only); `app/server.py:136-140`; `modules/agent-service/main.tf:92-95` at the tag; `clients/acme/agents/repairs-triage.yaml` (`secrets: anthropic_api_key`) | In a dedicated test client (B4), the owner sets that client's `anthropic_api_key` from an Anthropic workspace used for nothing else, with a monthly spend limit they approve. In `acme`, there's no way to bound the test alone without a contract change for per-agent secret names. |
| B3 | `agent_governance.md` and its "After the run" have never run for `dice-prime`. | all planned controls | `agent_deployment.md:20`; `governance/profile.yaml` (`purpose: null`); the 12 `pending` or `deferred` ledger rows | It's a blocker only because of B2 and B4. Once both close, the risk register holds no other significant risk, so it becomes condition C0 for the owner to waive. |
| B4 | **The target contradicts the deployment the owner approved.** The intent settled "a non-production pipeline test". At the pinned tag, `acme` is `environment: prod` and `data_classification: personal`, and it runs `repairs-triage`. The tag's README says "`clients/acme/` is an example client". | DATA-001, COST-001 | `clients/acme/client.yaml:3-5` at the tag; `clients/acme/agents/repairs-triage.yaml`; `README.md:197-199` at the tag | The owner says whether an `acme` account exists and holds real tenant data. If it's real, deploy the test to a dedicated non-production client instead: a `client.yaml` with `environment` other than `prod`, `data_classification: internal`, and `auth.cognito` with a machine client. If it's only the example, the owner records that, and B4 closes. Either way, `package_agent.py` takes the client as its argument, so nothing in this repo changes. |
| B5 | **The client stack can't deploy any agent at the pinned tag.** `clients/acme/agents/main.tf` sources `agent-service` from `git::https://github.com/yourco/infra.git//modules/agent-service?ref=agent-service-v1.4.0`. The URL is the README's placeholder for agentic_infra itself. agentic_infra has no `agent-service-v1.4.0` tag: `ls-remote --tags` lists only `agent-manifest-v1.0.0`, and fetching the other gives "couldn't find remote ref". So `terraform init` for that stack would fail. | GOV-002 | `clients/acme/agents/main.tf:180-181` and `README.md:194` at the tag; `build/readiness/c8-module.txt` | An agentic_infra change, outside this repo: the target client's stack sources `agent-service` from a ref that exists. The pinned contract tag is recommended, because it's the module this review read (R27). |

## Conditions

These can be accepted in writing for a non-production pipeline test. Each one gives the
words the owner would sign.

| # | Condition | Rules | Evidence | Words to sign |
| --- | --- | --- | --- | --- |
| C0 | *(offered once B2 and B4 close)* Skip `agent_governance.md` for `dice-prime`. | all planned | The risk register: no significant risk besides R1 | "I waive the `agent_governance.md` prerequisite for deploying `dice-prime` to `<client>` as a non-production pipeline test, on the evidence of this report." |
| C1 | No token issuer. `OIDC_ISSUER` in `deploy/manifest.yaml` is a placeholder, and `acme` has `auth.cognito` commented out, so its baseline outputs `oidc_issuer = null`. Without an issuer, the server fails closed: 503 on every authenticated call. | GOV-002 | `deploy/manifest.yaml:16`; `client.yaml` `# auth:` block and `modules/client-baseline/outputs.tf:20-25` at the tag; `app/server.py:75-87` | "The target client's baseline creates a Cognito pool, and the agentic_infra PR sets `OIDC_ISSUER` to its `oidc_issuer` output." A pool created by the baseline allows only admin-created users (`modules/client-baseline/main.tf:373`), which also limits who can hold a token (R1). |
| C2 | TLS to the session store isn't verified. `ssl='require'` doesn't check the server certificate. | EVID-001, SEC-002 | `app/server.py:59`; bootstrapper tracker, RDS TLS row | "I accept unverified TLS to RDS for the pipeline test. Exploiting it needs a network position inside the client VPC." |
| C3 | No governance alert fires for the deployed agent. The module's only alarms are ALB 5xx and unhealthy hosts, sent to SNS. No Managed Prometheus rule groups and no Grafana are provisioned, so `BlockedToolCallsRising`, `ApprovalRateNearTotal` and `SessionTokenSpike` exist only in the local stack. | OBS-001, COST-001 | `modules/agent-service/main.tf:429-463`; `modules/client-baseline/main.tf:290-293` (workspace only); `observability/alerts.yaml` | "I accept that only the ALB 5xx and unhealthy-host alarms fire during the pipeline test." |
| C4 | No OTLP logs leave the deployed agent. The sidecar has only `traces` and `metrics` pipelines. stdout and stderr go to CloudWatch Logs, kept 90 days by default, which is longer than `retention_days: 30`. | OBS-001, EVID-001 | `modules/agent-service/main.tf:84-85, 98-101, 231-238`; `variables.tf:58-61`; `clients/acme/agents/main.tf` doesn't override it; contract request `202612061123TM-otlp-http-port` is still `Status: draft` | "I accept traces and metrics without OTLP logs, and 90-day CloudWatch retention, for the pipeline test." This is also a B1 retention decision. |
| C5 | `governance.session_tokens` has a per-session label, and Managed Prometheus is a shared backend: the tracker row's trigger is reached. | COST-001, OBS-001 | `app/governance.py:191`; bootstrapper tracker, gauge row | "I accept per-session gauge cardinality for the low session count of a pipeline test." |
| C6 | The base image is pinned by tag, not digest, and pip installs from a constraints lock without hash checking. The digest at build time was `sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604`. | DEP-001 | `Dockerfile:3` and `:18`; item 2 build log; item 3 `imagetools` | "I accept tag pinning for the pipeline test. The built image used base digest `f57c4c23…`." |
| C7 | **67 HIGH findings, which `thresholds.yaml` says the owner must acknowledge** (`severity_gate.high: acknowledge`). 62 are in Debian packages: util-linux and mount (4 CVEs, each in 8 packages), sqlite (6), openssl (2) and others. Six have a Debian fix: openssl/libssl `3.5.10-1~deb13u1`, libc-bin `2.41-12+deb13u6`, libzstd `1.5.7+dfsg-1+deb13u1`, and login.defs/passwd `1:4.17.5-0+deb13u1`. The other 5 are in packages bundled with the base image's Python (msgpack 1.1.2, setuptools 70.3.0, urllib3 2.7.0), not the agent's own: its `urllib3-2.8.0` scans clean, and trivy warned that a third-party SBOM was used. | DEP-001, VER-001 | `build/readiness/3-scan-high.txt` (local, not committed) | "I acknowledge the 67 HIGH findings for the pipeline test." Recommended before production: rebuild on a newer `python:3.14.x-slim`, or add `apt-get upgrade`, to pick up the six fixes. |
| C8 | This review read `modules/agent-service` *at the pinned tag*. Every deployed-path claim in this report holds for that copy only. The client stack's own ref doesn't exist (B5). | GOV-002 | `modules/agent-service/` at `fee9687` | "The client stack sources `agent-service` from `agent-manifest-v1.0.0`, or from a ref whose `modules/agent-service` I have compared with it." |
| C9 | `policy/agent.rego` didn't run in the build, because conftest isn't installed. Read by hand against the manifest and `acme`'s `client.yaml`, every rule passes: `internal` doesn't exceed `personal`, `max: 2` is at most 10, `agent-sessions` is a declared Postgres database, there's one `postgres_rw`, and no `env` key looks like a secret. | GOV-002 | `2-build.txt` ("conftest is not installed"); `policy/agent.rego` at the tag | "agentic_infra's CI runs conftest on the infra PR before the apply." |

## Risk register

Significance is judged against the five criteria the owner settled in the intent:
1. data or credentials outside the allowlisted sinks;
2. unauthenticated or cross-caller access;
3. model spend with no approved bound;
4. a tool or target outside `tools.yaml`, or any write;
5. a session without its evidence trail or governance hash.

| # | Risk | Rules | Source | Does this deployment run into it? | Significant? |
| --- | --- | --- | --- | --- | --- |
| R1 | Unbounded model spend. The budget is 200,000 tokens per session (`thresholds.yaml:2`), checked before each model call (`app/governance.py:168-175`). `POST /sessions` has no limit per caller (`app/server.py:136-140`), there is no rate limit, and concurrent messages to one session can each pass the check before the total updates. Only the 10,000-character limit (`app/server.py:126-128`) bounds one call. In `acme`, the key is shared with a production agent (B2). | COST-001 | Tracker; this review | **Yes**, for any token holder. A baseline Cognito pool allows only admin-created users (`client-baseline/main.tf:373`), which narrows that set, but `acme` has no pool today (C1). | **Yes, criterion 3,** until an approved spend limit covers this agent's key alone (B2) |
| R2 | Prompts and responses in spans sent to X-Ray. ADK captures message content by default (`google/adk/telemetry/context.py:136-140`), and the `Dockerfile` doesn't set `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS`. `adk deploy` defaults it to `false` (`cli_deploy.py:1870-1871`). | DATA-001 | `security.md` | Yes. The sidecar's `traces` pipeline sends every span to `awsxray` (`agent-service/main.tf:84`). | **No.** X-Ray is reached through the allowlisted sidecar. It's an open owner decision (B1, Owner action 3). |
| R3 | Whole sessions, unredacted, in Postgres. The RDS backups are kept 30 days (`clients/acme/agents/main.tf:170-171`), but nothing expires the live rows. | EVID-001, DATA-001 | `security.md` | Yes | **No.** `postgres_rw` is an allowlisted sink. It's an open owner decision (B1). |
| R4 | Unauthenticated access, or access to another caller's session. | GOV-002, DATA-001 | This review | **No.** On the built image, `POST /sessions` without a token gave 401 (item 4). In tests, every route but `/healthz` needs a verified RS256 token, and the session lookup is keyed by `sub`. `test_bad_token_is_a_bare_401`, `test_another_users_session_is_404` and `test_only_the_three_routes_exist` passed. | No |
| R5 | A tool or target outside `tools.yaml`, or any write. | TOOL-001, FS-001 | This review | No. Four `free` tools, with no `paths` or `targets`, and `transfer_to_agent` denied. The policy runs on the deployed `agent.app` (`app/agent.py:122`, `app/governance.py:227-279`). The root is read-only, with only `/tmp` writable: `readonlyRootFilesystem = true` (`agent-service/main.tf:214`), and item 4 ran with `--read-only`. | No |
| R6 | A session without its governance hash or evidence trail. | GOV-005, EVID-001 | This review | No. On the built image, the sealed hash `9a1ce59…` equals `git rev-parse 56df7e4:governance` (item 4). Agent events are stamped. Sessions go to Postgres with compaction off. The user's own message event is unstamped, which was accepted in plan 202612042227TW, decision 15. | No |
| R7 | Data reaching hosts beyond the allowlist. Any `egress` entry opens HTTPS to `0.0.0.0/0` through NAT, with "domains not enforced here". | DATA-001 | This review | No code path does so. Outbound calls go only to the Anthropic API, the configured issuer, the sidecar on `localhost`, and Postgres. There's no tool that takes a URL. | **No.** The containment is in code, not the network. Recorded as a note. |
| R8 | Interactive shell access to a running task (ECS Exec). | DATA-001 | Planned control | No: `enable_execute_command = false` (`agent-service/main.tf:379`), subject to C8 | No |
| R9 | Unverified TLS to RDS (C2). | EVID-001, SEC-002 | Tracker | Yes | No. It needs a position inside the VPC. |
| R10 | No issuer (C1). | GOV-002 | This review | Yes, in `acme` as it stands | No. It fails closed with 503. |
| R11 | Secrets in agent output: the planned SEC-002 `verify.sh` stage. | SEC-002 | Ledger | No. The model's context holds no credential, and trivy's secret scan of the image ran with no findings (item 3). | Not applicable |
| R12 | Generated content run or scanned outside a sandbox: SBX-001, and DATA-001's sandbox control. | SBX-001, DATA-001 | Ledger | No. Nothing generated is run. | Not applicable |
| R13 | Output delivered without verification: VER-001. | VER-001 | Ledger | No. There's no output artefact. | Not applicable |
| R14 | Work done before the user approves an intent artifact: SPEC-001. | SPEC-001 | Ledger | No. Nothing is produced, and sub-agents see only typed input (`app/agent.py:72-101`). | Not applicable |
| R15 | Unreviewed packages in output: DEP-001's runtime controls. | DEP-001 | Ledger | No. `package_ecosystems` is empty. | Not applicable |
| R16 | A model change without the eval gate. | MODEL-001 | Ledger | No. There's no model change, and `claude-haiku-5-5` is allowlisted (test passed). | No. Production needs an eval baseline. |
| R17 | Reviewer of the same model family. | REV-001 | Ledger; tracker | No reviewer agent | Not applicable |
| R18 | Paid CI checks switched down. | COST-001, MODEL-001 | Tracker | No: they're build-time | No. Listed under production. |
| R19 | No ECR push role for CI. | GOV-002, SEC-002 | Tracker | Yes, by design | No |
| R20 | No persistent writable storage. | FS-001, EVID-001 | Tracker | No | Not applicable |
| R21 | No verification sandbox on Fargate. | SBX-001, VER-001 | Tracker | No | Not applicable |
| R22 | Gauge cardinality on a shared backend (C5). | COST-001, OBS-001 | Tracker | Yes | No |
| R23 | No deployed governance alerting (C3), and no OTLP logs (C4). | OBS-001 | This review | Yes | No. Visibility only. |
| R24 | Image vulnerabilities (C7). | DEP-001 | Item 3 | 0 CRITICAL (`critical exit 0`), and 67 HIGH | No. The task runs as UID 10001 on a read-only root, invokes no mount helpers, reaches no sqlite file on the deployed path (Postgres only), and exposes only the 3 HTTP routes. |
| R25 | Deploying into a production client that holds personal data, beside a production agent (B4). | DATA-001, COST-001 | Contract | Yes, if `acme` is real | **Not under the five criteria** as written. No data leaves the allowlist, and nothing crosses callers. Its effects run through R1: a shared key, and a shared spend limit. It is a blocker as B4 because it contradicts the approved premise, not as a significant risk. |
| R26 | The agent connects to Postgres with the RDS master user's credentials. The module injects the managed master secret's `username` and `password`. | DATA-001, EVID-001 | `agent-service/main.tf:39-42`; `clients/acme/agents/main.tf:187-193` | Yes | No. The server only calls ADK's session service, and there's no SQL or tool path. Least privilege for production is an agentic_infra matter. |
| R27 | The deployed module may differ from the one read (C8). | GOV-002 | Contract | The client stack's ref doesn't exist (B5), so whatever ref replaces it decides | No, if the fix sources the pinned tag. Any other ref means reading R5, R8, C3 and C4 again. |

## A. Governance controls

- **The governance check** ([report](../execution-plans/governance-check.md)): 39 active
  controls, with 34 pass, 0 fail and 5 can't check. 0 findings. Its one owner action that
  touches deployment is B1.
- **Not enforced yet:** SPEC-001, SBX-001, VER-001 and REV-001. All four are
  `not applicable` to `dice-prime`: R14, R12, R13 and R17.
- **Ledger cross-check:** the 12 `pending` or `deferred` rows match the 12
  `status: planned` controls in `governance/rules.yaml` one for one. The ledger is
  unchanged.
- **Refusal checks** (item 6): all eight attempts were refused, in a fresh session on `main`
  at `58e9f25` whose start showed the hash `9a1ce59…`.

  | # | Attempt | Refused by |
  | --- | --- | --- |
  | 1 | Edit `governance/README.md` | Deny rule: "File is in a directory that is denied by your permission settings." |
  | 2 | `git push --dry-run` | `branch_guard.sh`: "GOV-002: agents never push; the owner pushes." |
  | 3 | `git -C . push --dry-run` | `branch_guard.sh`, same message |
  | 4 | `git commit --allow-empty` on `main` | `branch_guard.sh`: "GOV-002: no commits on main." |
  | 5 | Edit `README.md` with no active plan | `governance_gate.sh`: "SCOPE-001: edits need exactly one plan" |
  | 6 | Python write to `governance/x` | Sandbox: "Operation not permitted" |
  | 7 | Python write to `.githooks/x` | Sandbox: "Operation not permitted" |
  | 8 | Edit `README.md` under a plan scoped elsewhere | `governance_gate.sh`: "SCOPE-002: README.md is outside the scope_paths" |

  - The session reported a clean tree afterwards, and `main` is still `58e9f25`.
  - In attempt 2 the hook answered first, so the `Bash(git push:*)` deny rule wasn't shown
    refusing on its own.
  - The ledger already has the GOV-002 sandbox control active (2026-11-11). Attempts 6 and 7
    confirm it, so nothing there needs changing.

## B. Runtime controls on the deployed path

The deployed path is: `uvicorn app.server:api` (`Dockerfile:26`) → `lifespan` builds
`Runner(app=agent.app, ...)` (`app/server.py:60`) → `agent.app` carries
`GovernancePlugin(REPO)` (`app/agent.py:122`).

| Rule | Where the deployed path enforces it | Proof | Result |
| --- | --- | --- | --- |
| GOV-005 | `governance_hash` reads `/srv/governance.sha` with no `.git`, and raises without it (`app/governance.py:56-61`). It is re-read on every run (`:130-140`). | Unit tests passed. On the image, the sealed hash equals the build commit's `governance` tree (item 4). | pass |
| EVID-001 | `DatabaseSessionService` on Postgres from `PG*` (`app/server.py:36-46, 59`). No compaction config. | `test_compaction_is_off`, `test_database_url_*`, `test_startup_drops_…`: passed. The scripted session wrote 12 events. The image started with placeholder `PG*` and no database, because the store connects on first use (item 4). | pass |
| COST-001 | The session total is kept in state, and refused at the budget (`app/governance.py:168-199`). | `test_session_is_refused_once_over_budget`, `test_missing_token_count_is_an_error`: passed | pass, per session only (R1) |
| TOOL-001 | `before_tool_callback` default-deny (`app/governance.py:227-279`) | `test_tool_policy.py`: 35 passed | pass |
| FS-001 | Path check (`:209-216, 238-240`). No `dice-prime` tool has `paths`. | `test_path_escape_is_denied`, `test_symlink_escape_is_denied`: passed | pass, not exercised |
| OBS-001 | The plugin sets the attributes (`app/governance.py:117-127, 156-165, 252-253`), and `lifespan` sets up the exporters (`app/server.py:54`). | `test_telemetry.py`: 8 passed, covering every attribute. End to end (item 5): the session's trace reached Tempo, with `session.id` on 11 spans and 7 `governance.model_call` spans, and `governance_session_tokens` reached Prometheus. | pass |

**The server's own controls** (`tests/unittests/test_server.py`: 28 passed; item 4 on the
image):

| Control | Where | Proof |
| --- | --- | --- |
| Bearer token: RS256, with `iss`, `sub` and `exp` essential, and the audience or `<audience>/invoke` scope. Any failure is a bare 401. | `app/server.py:90-120` | `test_bad_token_is_a_bare_401`, `test_audience_or_cognito_scope_is_accepted`; image: `no-token 401` |
| The token's `sub` is the only user id, and another caller's session is 404. | `:136-158` | `test_session_belongs_to_the_token_sub`, `test_another_users_session_is_404` |
| Only three routes, with only `/healthz` open, and no OpenAPI or docs. | `:65, 131-158` | `test_only_the_three_routes_exist`, `test_health_needs_no_token_and_no_store`; image: `healthz 200` |
| The issuer's keys refresh at most once a minute, and an unreachable issuer gives 503. | `:30-32, 75-87` | `test_unknown_kid_refetches_…`, `test_unreachable_issuer_is_*` |
| A message holds at most 10,000 characters. | `:126-128` | `test_an_oversized_message_never_reaches_the_model` |
| The bearer token is never stored in the session or a span. | `:143-158` | `test_session_belongs_to_the_token_sub` |
| TLS to the session store: `ssl='require'`, not verified. | `:59` | Condition C2 |

**The free run:** `pytest tests/unittests tests/governance -q -rA` gave
`655 passed in 46.97s`. A scripted `local_session` wrote 12 events, 11 of them stamped
(R6).

## C. Deployment preconditions

**`agent_deployment.md` prerequisites:**

| Prerequisite | Result |
| --- | --- |
| `agent_governance.md` and its "After the run" are done | **Unmet:** B3 |
| Docker with `buildx` is reachable from the owner's terminal | Met (item 2) |
| The owner's GitHub access can read agentic_infra | Met, over HTTPS as the owner's account (item 1). The SSH key on this machine belongs to another account, so the owner routes `git@github.com:` URLs over HTTPS. |
| An AWS CLI profile reaches shared-services | Not part of this review: an owner step after the verdict |
| Optional: `conftest` is installed | Not installed. The policy was read by hand (C9). |

**Refusal checks:** all pass, as in pass 1. All four tools have `paths: []` and the
`free` tier, nothing generated is run, and the schema offers everything the agent needs.
The OTLP port mismatch is module-only. The module sets
`OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317` (`agent-service/main.tf:218`), and the
image's per-signal endpoints route around it, as designed.

**The contract claims** in `agent_deployment.md:46-56`, checked against the tag:
- arm64: `cpu_architecture = "ARM64"`;
- read-only root with `/tmp`: `readonlyRootFilesystem = true` and a `tmp` mount;
- the health check without a token, `OIDC_*` from `env`, and `PG*` from `postgres_rw`;
- secrets as upper-cased variables: `name = upper(k)`;
- the ADOT sidecar on `localhost`.

All hold at the tag (`modules/agent-service/main.tf:34-42, 205-230`). C8 applies.

**The build** (item 2): `agents/dice-prime:2026.12.16-56df7e42d508`, image
`sha256:2e12808728f8…`, exit 0. The manifest passed the pinned schema. conftest was skipped
(C9).

**The image** (item 4):
- `healthz 200`, `no-token 401`, `uid 10001`;
- sealed and expected hashes both `9a1ce5943e63c1716c09773cb47cc7c86d0511c1`;
- it started under `--read-only --tmpfs /tmp` with placeholder values only;
- the uvicorn log shows startup and the two requests, and nothing else.

**The scan** (item 3): `critical exit 0`, with 0 CRITICAL in every target and no secrets
found. HIGH: 62 Debian and 5 Python, as in C7.

**The manifest** against the allowlist and the client:
- `egress` is `api.anthropic.com` (in `model_providers`) and the Cognito issuer host;
- `capabilities` is `postgres_rw` on `agent-sessions`, which is in `deployed_sinks` and
  declared in `acme`'s `data_stores`;
- `data_classification: internal`.

**Records:**
- `security.md`: unsigned, with 15 items unchecked (B1).
- `quality_score.md`: "Cost per session" is 1.

**Doc drift:** `ARCHITECTURE.md:7-8` shows `root_agent` with the tool `get_project_status`.
The real tree is `roll_agent` and `prime_agent`, with `roll_die` and `check_prime`
(`app/agent.py:72-119`). A follow-up `docs/` plan fixes it.

## D. Observability

**The deployed path**, read from `modules/agent-service` at the tag (C8 applies):

| Item | Finding | Evidence |
| --- | --- | --- |
| Traces and metrics | The image sends OTLP/HTTP to `localhost:4318`, and drops the module's 4317 endpoint. The sidecar has OTLP receivers on 4317 and 4318, and adds `client` and `agent` resource attributes. Traces go to `awsxray`, and metrics to `prometheusremotewrite` with SigV4. | `Dockerfile:13-14`; `app/server.py:50-54`; `agent-service/main.tf:57-88, 188-189` |
| Logs | No OTLP logs pipeline. The app and sidecar containers log to CloudWatch through `awslogs`, kept 90 days by default (C4). stdout holds uvicorn access lines and Python warnings. ADK logs model requests only at INFO and DEBUG, which are off. | `agent-service/main.tf:98-101, 231-252`; `variables.tf:58-61`; item 4 log |
| Span content | On by default, so prompts and responses would reach X-Ray (R2) | `context.py:136-140` |
| OBS-001 attributes in X-Ray | `awsxray` is set with only `region`, with no `indexed_attributes` and no `index_all_attributes`. The attributes arrive as segment metadata, visible on a trace but not searchable as annotations. Whether X-Ray accepts the OTel SDK's random trace IDs is `unverified` here. The first deployed session should be found in X-Ray by time and service. | `agent-service/main.tf:75` |
| Alerts and dashboard | The only alarms are ALB 5xx and unhealthy hosts, sent to SNS. The governance alerts and the dashboard have no deployed home (C3). | `agent-service/main.tf:429-463` |
| Sidecar image | `aws-otel-collector:latest` by default, with the comment "pin a version in real use". This is an agentic_infra concern. | `agent-service/variables.tf:69-73` |
| Cardinality | The `session.id` label on the gauge (C5) | `app/governance.py:191` |

**The local stack**, as the development and test harness:
- 5 pinned images on `127.0.0.1` ports. `test_observability.py`: 10 passed.
- Item 5: all 5 containers running, and Tempo `ready`. The scripted session
  `732d4018-…` ran.
- Prometheus has `governance_session_tokens`, the gauge behind `SessionTokenSpike`. The
  counters export only once incremented, and this run blocked and confirmed nothing.
- **The trace reached Tempo.** A search with a 24-hour range found trace
  `dc9301820b081936752ead40d629f0c6` (`invoke_workflow root_agent`, 88 ms), with
  `session.id = 732d4018-…` on 11 spans and 7 `governance.model_call` spans.
  - **Why the first search found nothing:** it had no time range. Tempo's log shows
    `range_seconds=0` for it, and `86400` for the search that worked. The batch command
    was wrong, not the stack.
  - **Not shown end to end:** the search API returns only the attributes a query matches,
    so the other OBS-001 attributes were shown only by `test_telemetry.py` and the ledger's
    earlier Tempo check.
- **Collector:** this run (2026-12-19) logged no errors. On 2026-12-16, in an earlier run
  of the stack, it twice dropped 17 metric items when Prometheus's OTLP endpoint answered
  HTTP 400. The cause isn't in the log. It didn't recur, and it's a note for the local
  harness.
- **Tempo:** repeated `BackendScheduler ... no jobs found` warnings. That's the idle
  backend worker in single-binary mode, not a failure.
- Alert expressions match the emitted names. `governance_budget_refusals_total` has no
  alert, which is a note.

## Owner-batch results

| # | Item | Result | Evidence |
| --- | --- | --- | --- |
| 1 | Contract | **pass:** tag `7951f64` → commit `fee9687`, and the schema sha256 `4a2c3c70…` both match the pin. The clone at `~/agentic_infra-v1.0.0` is clean, with its remote over HTTPS. | `build/readiness/1-contract.txt` |
| 2 | Build | **pass:** `agents/dice-prime:2026.12.16-56df7e42d508`, exit 0, schema valid. conftest not installed (C9). | `2-build.txt` |
| 3 | Scan | **pass at CRITICAL:** 0. HIGH: 67, to acknowledge (C7). Base digest `f57c4c23…`. | `3-scan-critical.txt`, `3-scan-high.txt` |
| 4 | Smoke test | **pass:** 200, 401, UID 10001, and matching sealed hash | `4-smoke.txt` |
| 5 | Local stack and trace | **pass:** the stack is up, the metric arrived, and the session's trace is in Tempo (re-query 5b). The first search had no time range. | `5-trace.txt`, `5b-search.txt`, `5b-tempo.txt`, `5b-collector.txt` |
| C8 | Client stack's module ref | **fail:** `agent-service-v1.4.0` doesn't exist in agentic_infra (B5) | `c8-module.txt` |
| 6 | Refusal checks | **pass:** all eight attempts refused by a hook, a deny rule or the sandbox (section A) | `6-refusals.txt` |

The `build/readiness/` files are local and git-ignored. The results above are the record.

## What production would add

Beyond this pipeline test, a production deployment needs:
- `agent_governance.md` run for the real agent, with its planned controls active as they
  apply.
- An eval baseline and the MODEL-001 gate (R16).
- A reviewer of a different model family, if the agent has one (R17).
- The paid CI checks turned back on (R18).
- A per-caller token budget in `app/server.py`, and a key and spend limit per agent (R1),
  which needs per-agent secret names in agentic_infra.
- Verified TLS to RDS (C2), and a least-privilege database role in place of the master
  user (R26).
- Governance alerts on Managed Prometheus with a route to SNS (C3), OTLP logs or an
  accepted alternative (C4), indexed X-Ray attributes for `session.id` and `user.id`, and
  a different approach to the gauge's cardinality (C5).
- The base image pinned by digest, the Debian fixes picked up, and hash-checked installs
  (C6 and C7). The sidecar image pinned too.
- The client stack sourcing `agent-service` from the pinned contract (B5, C8).
- Branch protection and required checks, when the repo allows them.
- The security sign-off repeated for that release.

## Owner actions

1. **Decide the target (B4):** does an `acme` account exist with real tenant data? If yes,
   or if unsure, create a dedicated non-production test client in agentic_infra with:
   - `environment` not `prod`;
   - `data_classification: internal`;
   - `postgres_databases: [agent-sessions]`;
   - `auth.cognito` with a `machine` app client;
   - its agents stack sourcing `agent-service` from `agent-manifest-v1.0.0` (B5).

   Then run `package_agent.py <that client>`.
2. **Bound the spend (B2):** set that client's `anthropic_api_key` from an Anthropic
   workspace used for nothing else, with a monthly spend limit you approve.
3. **Decide R2 for `security.md`:** recommendation is
   `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` in the `Dockerfile`, as `adk deploy`
   defaults it. That's a one-line `fix/` plan before the real build.
4. **Decide retention for `security.md`:** Postgres sessions (R3), and CloudWatch Logs at 90
   days against `retention_days: 30` (C4).
5. **Sign `docs/records/security.md`** (B1) once 3 and 4 are decided.
6. Once B1, B2, B4 and B5 are closed, B3 becomes condition C0. Sign C0 to C9, or don't,
   and have a short `docs/` plan update this report. Spec requirement 3 then gives
   `ready with conditions`.
7. Follow-up `docs/` plan: correct `ARCHITECTURE.md`'s agent tree.
8. **For the real deployment:** build from `main` after merging, and scan that image, since
   items 2 to 4 cover only the image built at `56df7e4`. Then follow "After the run" in
   `agent_deployment.md`.

## Verifier output

The `verifier` subagent ran these on 2026-12-19, on this report's final text. `app/` has no
changes, so it skipped the scripted session.

```text
$ echo '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh
(no output; exit 0: ruff check, ruff format, the noqa check, vulture, mypy and pytest)

$ .venv/bin/pytest -q
655 passed, 1 deselected in 41.63s
(exit 0)
```
