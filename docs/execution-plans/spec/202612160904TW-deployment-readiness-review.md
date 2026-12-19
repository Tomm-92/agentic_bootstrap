# Spec 202612160904TW: deployment-readiness-review

Intent: [202612160904TW-deployment-readiness-review](../intent/202612160904TW-deployment-readiness-review.md)
Status: accepted
Accepted by: Tom Wilkinson, 2026-12-16

This spec defines a review and its report. It changes no code, config, governance or
deploy file. "The deployment" means what the intent settled: `dice-prime`, as it is on
`main`, deployed to the `acme` client of agentic_infra as a deliberate, non-production
test of the pipeline.

## Requirements

### The report

1. **One file.** The review writes `docs/records/deployment_readiness.md`. A later review
   replaces it, and git keeps the earlier ones.
2. **Header.** The report starts with:
   - the date;
   - the reviewed commit on `main` and the governance hash at that commit;
   - this plan's ID;
   - the deployment being assessed, worded as above;
   - the verdict.
3. **Verdict.** The verdict is exactly one of `ready`, `ready with conditions` or
   `not ready`, decided by these rules, in order:
   - `not ready` if there is any blocker (requirement 4);
   - `ready with conditions` if there is any condition (requirement 5), or any
     owner-batch item is `deferred` (requirement 22);
   - `ready` otherwise.
4. **Blockers.** A blocker is any of these:
   - an unmet prerequisite or refusal check in `agent_deployment.md`. The exception is
     the `agent_governance.md` prerequisite, which requirement 6 covers;
   - an active control that the governance check reports as `fail`;
   - a planned control whose risk the deployment actually runs into, judged significant
     under requirement 7;
   - a condition the owner recorded as required "before the first deployment", while it
     is still unmet;
   - an owner-batch result that shows a failure.
5. **Conditions.** A condition is a gap the owner can accept in writing for this
   deployment, such as a tracker row due "before production". Each condition names the
   words the owner would sign. Anything that is neither a blocker nor a condition is a
   note.
6. **The `agent_governance.md` prerequisite.** The report states that it is unmet for
   `dice-prime`. It is a condition, worded as a waiver for the owner to sign, if the risk
   register (requirement 7) holds no significant risk. Otherwise it is a blocker, and the
   report says which risks keep it one.
7. **The risk register.** The report has a table of risks. Each row gives:
   - the risk, with its rule IDs;
   - its source: a planned control, a tracker row, a finding of this review, or an owner
     condition;
   - whether the deployment runs into the risk, with the evidence;
   - whether the risk is significant under the intent's settled definition, which
     criterion makes it so, and why.

   The register has a row for at least:
   - each of the 12 planned or deferred controls in the activation ledger;
   - each tracker row that touches a deployed agent: the TLS to the session store, the
     per-caller budget, the paid CI checks, the reviewer's model family, the gauge's
     cardinality, the ECR push role, the storage gap and the sandbox gap;
   - prompt and response content in spans sent to X-Ray;
   - the model spend limit behind the deployed API key;
   - the placeholder `OIDC_ISSUER`.

   A planned control whose risk `dice-prime` can't run into is marked `not applicable`,
   with the reason. SBX-001, VER-001 and SPEC-001 cover generated content and approved
   output, and `dice-prime` produces neither.
8. **Every blocker and condition** carries its rule IDs, its evidence and the action that
   closes it. That action is an owner action, a proposal path, or a contract change
   request.
9. **Evidence.** Each claim cites at least one of:
   - a file and line, on `main` or at the pinned agentic_infra tag;
   - a test node ID with its result from this review's run;
   - command output from this review, or from the owner batch.

   A claim with no evidence is marked `unverified`, and it can't clear a risk.
10. **Production.** A separate section lists what a production deployment would add on
    top of this one. It is drawn from tracker rows marked "before production", and from
    the planned controls marked `not applicable` here.
11. **Owner actions.** The report ends with owner actions, most important first. The
    first ones are those that would move the verdict.

### A. Governance controls

12. **The governance check.** The review runs `/governance-check` with no arguments, so
    its baseline comes from `governance/reviewed_baseline.yaml`. That writes
    `docs/execution-plans/governance-check.md`. The readiness report carries over:
    - the check's counts line;
    - every `fail` and every `can't check`;
    - its owner actions.

    It links the check's report for the per-control table rather than copying it.
13. **Planned controls.** The review cross-checks each `pending` or `deferred` row in
    `docs/records/governance_activation.md` against `governance/rules.yaml`. It reports
    any mismatch between the two. It never edits the ledger.

### B. Runtime controls on the deployed path

14. **Where each control is wired.** For GOV-005, EVID-001, COST-001, TOOL-001, FS-001
    and OBS-001, the report shows where the deployed entry point enforces the control:
    `app/server.py` building `Runner(app=agent.app)`, `GovernancePlugin` in `app/agent.py`,
    and the `Dockerfile`. Each shows the file and line, and the test that proves it. A
    control proven only through `scripts/local_session.py` is reported as unproven on the
    deployed path.
15. **The server's own controls.** The report covers each of these with its test:
    - the bearer token: signature, issuer, expiry, and the audience or Cognito scope;
    - `sub` as the only user id, with another user's session returning 404;
    - `/healthz` as the only route without a token, and the only three routes;
    - the limit on refreshing the issuer's keys;
    - the 10,000-character message limit;
    - TLS to the session store, which uses `ssl='require'` without certificate
      verification.
16. **The free run.** The review runs the unit and governance test suites, and one
    `scripts.local_session` run with the scripted model. It records the outcome of these
    test files: `test_server.py`, `test_governance_plugin.py`, `test_tool_policy.py`,
    `test_telemetry.py`, `test_package_agent.py` and `test_observability.py`.

### C. Deployment preconditions

17. **`agent_deployment.md`.** The report checks each prerequisite and each refusal check
    against `governance/tools.yaml` and the agent tree on `main`, and gives a result for
    each.
18. **The image and manifest.** The report covers:
    - the `Dockerfile`: the pinned base, the locked dependencies, the non-root user, the
      sealed governance hash, and the `/tmp`-only writes;
    - `deploy/manifest.yaml`: each field against the pinned schema, read from the owner's
      clone (requirement 22, item 1), and the placeholder `OIDC_ISSUER`;
    - that `egress` and `capabilities` send data only to the `deployed_sinks` and
      `model_providers` in `governance/allowlists/services.yaml` (DATA-001).
19. **Records.** The report covers:
    - each unchecked item in `docs/records/security.md`, including the "Deployed
      destinations" condition from the reviewed baseline;
    - the "Cost per session" score of 1 in `docs/records/quality_score.md`;
    - operator-facing doc drift, such as `ARCHITECTURE.md`'s agent tree against
      `app/agent.py`.

### D. Observability

20. **The deployed path.** The report states, with evidence, what each piece does:
    - **Traces and metrics:** the `Dockerfile` sends them over OTLP/HTTP to the sidecar's
      port 4318, after `lifespan` drops the gRPC endpoint. Contract request
      `202612061123TM-otlp-http-port` is still a draft.
    - **What the sidecar forwards:** traces to X-Ray and metrics to Managed Prometheus, as
      `modules/agent-service` sets them at the pinned tag.
    - **Logs:** no OTLP logs are exported. stdout and stderr go to CloudWatch Logs, with
      the retention the module sets.
    - **Span content:** whether prompts and responses appear in spans. The `Dockerfile`
      doesn't set `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS`.
    - **Attributes:** whether OBS-001's attributes survive into X-Ray. X-Ray limits
      annotation keys, so the report says which attributes are searchable and which are
      metadata, or marks the claim `unverified`.
    - **Alerts and dashboard:** whether the three rules in `observability/alerts.yaml`
      and the Governance dashboard have a deployed home. Without one, nothing alerts on a
      deployed agent.
    - **Cardinality:** the per-session label on `governance.session_tokens` in Managed
      Prometheus.
21. **The local stack.** As the development and test harness, the report covers:
    - images pinned and ports bound to 127.0.0.1, from `test_observability.py`;
    - each alert expression naming a metric `GovernancePlugin` emits, under the name
      Prometheus gives it;
    - the owner-run traced session (requirement 22, item 4).

### E. The owner batch

22. **One ordered batch.** The review hands the owner one block of commands to run from
    their terminal. None of them makes a paid model call. None prints a credential,
    `.env` or the API key. Each item says what to paste back:
    1. **Contract.** `git clone --depth 1 --branch agent-manifest-v1.0.0` of the pinned
       repo into a folder the owner names. Then `git -C <clone> rev-parse HEAD` and
       `shasum -a 256` of the schema, both compared with `deploy/infra-contract.yaml`.
       The session then reads the schema, `policy/agent.rego`, `modules/agent-service`
       and `clients/acme/client.yaml` from that clone.
    2. **Build.** `.venv/bin/python scripts/package_agent.py acme`, from a clean tree on
       this branch's `main` commit.
    3. **Scan.** The trivy command from `agent_deployment.md` at CRITICAL, plus a HIGH
       listing for review. Also `docker buildx imagetools inspect python:3.14.10-slim` for
       the base digest.
    4. **Image smoke test.** Run the built image with `--read-only --tmpfs /tmp`,
       placeholder `PG*`, `OIDC_*` and `ANTHROPIC_API_KEY` values, and no network to the
       model. Then:
       - `curl` `/healthz`, expecting 200;
       - `POST /sessions` with no token, expecting 401;
       - `id -u` in the container, expecting 10001;
       - `cat governance.sha`, expecting the hash of the built commit.

       This proves GOV-005, the read-only root and auth on the built image, not only in
       tests. If startup needs a reachable Postgres, the item says so, and the report
       records that instead.
    5. **Local stack and trace.** `docker compose -f observability/compose.yaml up -d`,
       then one `scripts.local_session` run with the scripted model and
       `OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318`. Then a Tempo search for its
       session ID, showing the OBS-001 attributes, and a Prometheus query for the
       `governance_` series.
    6. **Refusal checks.** A fresh Claude Code session runs the eight attempts in "After
       the run" step 3 of `project_governance.md` and reports them in a table.

    A skipped item is recorded as `deferred`, with the reason. A deferred item makes the
    verdict at best `ready with conditions`. If it was needed to clear a significant risk,
    the verdict is `not ready`.
23. **Two passes.** The review first writes the report from the free checks, with each
    owner-batch item `pending` and the verdict marked `provisional`. After the owner
    pastes the results, it updates the report and removes `provisional`. Each pass is
    committed. The plan stays active until the second pass is done, or until the owner
    says to finish with items deferred.

### Limits

24. **Read-only.** No file changes except:
    - `docs/records/deployment_readiness.md`;
    - `docs/execution-plans/governance-check.md`;
    - this plan's own files;
    - a tracker row that passes the `AGENTS.md` test, in a tracker file.

    A fix to a protected path is named as `proposals/202612160904TW/<path>` and not
    written. The review never edits `governance_activation.md`, or the sign-off lines in
    `security.md`.
25. **Free.** The session makes no paid model call, and doesn't run
    `pytest -m integration` or a `--real` session (COST-001).
26. **No secrets.** The review never reads `.env` (SEC-001). If pasted owner output holds
    a credential, the report doesn't copy it, and the review tells the owner to rotate it.

## Design

**One review, two passes.** The session can't run Docker, SSH or AWS, and the owner
chose a batch and a report that waits for its results. So the review is in two passes:

1. **Free checks.**
   - the governance check;
   - the test suites and the scripted session;
   - reading the code and config on `main`;
   - the risk register, as far as `main` alone can settle it.
2. **The owner batch.** The contract clone (item 1) also settles the deployed half of the
   observability section, because it is the only place the session can read what the
   sidecar and the log driver really do.

The verdict is computed last, from the rules in requirement 3. It is never written
first and then justified.

**Report layout**, in this order:

1. The header, with the verdict.
2. Blockers.
3. Conditions, including the waiver wording for the `agent_governance.md` prerequisite.
4. The risk register.
5. Sections A to D, as tables of check, result and evidence.
6. The owner-batch results.
7. What production would add.
8. Owner actions.
9. The verifier output.

The risk register is the core: it is what the waiver depends on.

**Applying the significance definition.** Each register row is tested against the five
criteria the owner settled. Three of them need data the session can't see:
- **"No bound the owner has approved" (COST-001)** depends on whether the deployed API
  key's Console workspace has a spend limit. `security.md` has that as an unchecked item.
  The report asks the owner rather than assuming. Until it is answered, the per-caller
  budget row is significant: any holder of an `acme` token can open unlimited sessions.
- **"Outside the allowlisted sinks" (DATA-001)** is judged against `deployed_sinks`.
  X-Ray is reached through the allowlisted sidecar, so prompt content in spans isn't
  outside the allowlist. It is still the owner's open decision in `security.md`, and that
  decision is a "before the first deployment" condition. So it lands as a blocker under
  requirement 4 until the owner records the decision. It is not a significant risk.
- **TLS without certificate verification (EVID-001)** is judged on who could plausibly
  sit between the task and RDS inside the client's VPC. The report gives the reasoning
  and doesn't decide it by rule.

**Options rejected:**
- **A script that computes the verdict.** The judgement rows (significance, defensibility)
  can't be made deterministic, and the deterministic parts already exist as
  `scripts/check_governance.py` and the tests. A one-off review doesn't justify new code.
- **A new skill for the review.** `.claude/skills/` is protected. A skill would also need
  an owner-applied proposal, which the intent ruled out of scope.
- **Copying the governance check's per-control table into the report.** It would
  duplicate the check's own report and drift from it. Linking it keeps one source.
- **Assessing the CSV-report agent.** The owner ruled it out.
- **Paid checks in the batch.** The owner chose a free batch (intent question 4).

## Out of scope

- Fixing anything the review finds, including signing `security.md`, setting
  `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS`, replacing the `OIDC_ISSUER` placeholder or
  correcting `ARCHITECTURE.md`. The report lists each one as an owner action or a
  follow-up plan.
- Running `agent_governance.md`, or applying anything from `governance/agent-purpose`.
- Deploying, pushing an image, or opening the agentic_infra pull request.
- Paid model calls, the coding-agent evals and the product-agent eval gate.
- Making the review repeatable as a skill or a CI job.

## Policies checked

### spec-security report

Produced by `/spec-security` on this draft. Diffs are reviewed by the CI review, not here.

- **DEP-001: finding.** Concern 2 may add a throwaway Postgres container to the owner
  batch, and the spec names no image or version for it. The batch's other images are
  already named: `aquasec/trivy:0.77.0` comes from `agent_deployment.md`, and the stack's
  images are pinned in `observability/compose.yaml`. **Fix:** if item 4 needs Postgres,
  the batch names an exact, versioned image. Running the batch is then the owner's
  approval of it. The runtime allowlist and confirmation controls are `planned` (A01),
  and the spec doesn't rely on them. Applied to Concern 2.
- **SEC-002: no finding.** The only credentials in play are:
  - the placeholder `PG*`, `OIDC_*` and `ANTHROPIC_API_KEY` values in item 4, which
    requirement 22 says are never real;
  - the owner's SSH key and AWS session, which never reach the session.

  Requirement 26 keeps pasted output out of the report, and has the owner rotate any
  credential that leaks. The secrets stage of `verify.sh` is `planned` (A02), and the
  spec doesn't rely on it.
- **DATA-001: no finding.** No new exporter, endpoint or service receives prompts,
  sessions, traces or outputs:
  - item 5's trace goes to the local stack, through the allowlisted
    `telemetry_exporters`;
  - item 4's container exports only to its own `localhost:4318`, where nothing listens;
  - the contract clone and trivy's database download send no session data.

  Nobody gets a shell into a sandbox. The data-handling sign-off is `planned` (S09), and
  the spec treats it as unsigned rather than relying on it.
- **SEC-001: no finding.** Requirement 26 forbids reading `.env`. Neither
  `scripts/local_session.py` nor `app/` loads one: a grep for `dotenv` and `.env` found
  no loader.

Not touched:
- TOOL-001: no product-agent tool or target is added or changed;
- FS-001: the product agent writes nothing new;
- SBX-001: nothing generated is run or scanned.

The review judges all three for the risk register, but doesn't change them. No two rules
conflict.

### Rules that apply

- **SCOPE-001 and SCOPE-002.** One active plan, whose `scope_paths` are
  `docs/records/deployment_readiness.md` and the two tracker files.
  `docs/execution-plans/` is exempt from scope already.
- **GOV-002.** No protected path is written. Fixes to protected paths are only named
  (requirement 24).
- **GOV-004 and GOV-007.** The work is on `docs/deployment-readiness-review`, with one
  plan, and every commit carries the trailers. No protected path changes, so a `docs/`
  branch is right.
- **GOV-005 and GOV-006.** The governance hash doesn't change, so one session can finish
  the work. The owner batch's refusal checks (item 6) run in a separate, fresh session,
  as `project_governance.md` requires.
- **EVID-001.** The report and the governance check's report are committed, so the
  review is itself evidence. The ledger stays the owner's record (requirement 24).
- **COST-001.** Free only (requirement 25).
- **SEC-001 and SEC-002.** Requirement 26. The smoke test (item 4) uses placeholder
  values, never the real key.
- **DATA-001.** The review checks it (requirements 18 and 20) and sends no data anywhere.
  The owner batch talks only to GitHub over SSH, the Docker registry for the base image
  and trivy's database, and localhost.
- **QUAL-001.** `docs/records/quality_score.md` is unchanged. The report recommends
  score changes and doesn't make them.

### `docs/records/security.md`

Read, not changed. Its unchecked items feed requirement 19 and the risk register.

### `app/AGENTS.md`

Not applicable: `app/` doesn't change.

## Concerns

1. **The verdict depends on the owner batch.** Without items 1 and 4, the deployed
   observability claims and the image-level GOV-005 proof stay `unverified`. The best
   verdict is then `ready with conditions`, by requirement 22.
2. **The smoke test may not start without Postgres.** `lifespan` builds
   `DatabaseSessionService` at startup. If that connects eagerly, item 4 needs a
   throwaway local Postgres container, pinned to an exact version (DEP-001). The batch
   then says so, at the cost of one more command. It never points at the `acme`
   database.
3. **Spend is likely the deciding risk.** Unless the owner confirms a spend limit on the
   workspace behind the `acme` key, the per-caller budget gap is significant under the
   agreed definition, and the waiver can't be offered. The cheapest fix is a Console
   spend limit, which needs no code.
4. **A blocker from an owner condition, not a risk.** The `security.md` "Deployed
   destinations" sign-off is a blocker only because the owner made it a condition on
   2026-12-15. The report keeps that distinct from a significant risk, so the owner can
   see that signing it off is a decision, not a fix.
5. **X-Ray attribute handling is outside this repo.** Whether OBS-001's attributes are
   searchable in X-Ray depends on the ADOT exporter's config at the pinned tag. If the
   module doesn't say, the claim stays `unverified`. It is a note, not a blocker, because
   losing searchability isn't a significant risk under the definition.
