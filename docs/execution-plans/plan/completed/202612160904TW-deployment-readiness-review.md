---
id: '202612160904TW'
rules: [SCOPE-001, SCOPE-002, GOV-002, GOV-004, GOV-007, EVID-001, COST-001, SEC-001, SEC-002, DATA-001, QUAL-001]
scope_paths:
  - docs/records/deployment_readiness.md
  - docs/records/deployment_readiness_fixes.md
  - docs/bootstrapper_tech_debt_tracker.md
  - docs/agent_tech_debt_tracker.md
---

# Plan 202612160904TW: deployment-readiness-review

## Goal

Intent: [202612160904TW-deployment-readiness-review](../../intent/202612160904TW-deployment-readiness-review.md)
Spec: [202612160904TW-deployment-readiness-review](../../spec/202612160904TW-deployment-readiness-review.md)

**Context.** The owner wants to deploy `dice-prime`, as it is on `main` (`58e9f25`), to
the `acme` client of agentic_infra, as a deliberate non-production test of the pipeline.
That means skipping `agent_governance.md`, provided this review finds no significant risk
under the definition the owner settled in the intent.

**What this plan delivers.** A review that produces `docs/records/deployment_readiness.md`:
- a verdict, computed by spec requirement 3;
- a risk register that decides whether the owner can waive the `agent_governance.md`
  prerequisite;
- the evidence behind both.

The review runs in two passes. The first is free and runs in this session. The second
adds the results of a batch the owner runs from their own terminal.

No code, config, governance or deploy file changes. Branch:
`docs/deployment-readiness-review`, from `main`. Everything under
`docs/execution-plans/` is exempt from scope, so `governance-check.md` and this plan
aren't listed.

## Files that change

- `docs/records/deployment_readiness.md` (new): the report, in the spec's layout:
  1. header and verdict;
  2. blockers;
  3. conditions, with the waiver wording;
  4. risk register;
  5. sections A to D;
  6. owner-batch results;
  7. what production would add;
  8. owner actions;
  9. verifier output.
- `docs/execution-plans/governance-check.md`: replaced by this review's
  `/governance-check` run.
- `docs/bootstrapper_tech_debt_tracker.md` or `docs/agent_tech_debt_tracker.md`: a row
  only for a new gap that passes the `AGENTS.md` test. Otherwise unchanged.

## Order of work

- [x] Write this plan to `docs/execution-plans/plan/active/`, and commit it.
- [x] **A. Governance check.** Run `/governance-check` with no arguments, following the
      skill. Commit `governance-check.md`.
- [x] **A. Ledger cross-check.** Compare each of the 12 `pending` or `deferred` ledger
      rows with its control's status in `governance/rules.yaml` (requirement 13).
- [x] **B. Free run.** Run:
      - `.venv/bin/pytest tests/unittests tests/governance -q -rA`, keeping the node
        results for the six files requirement 16 names;
      - `.venv/bin/python -m scripts.local_session "Roll a 6-sided die and check if it's prime."`
        with the scripted model.
- [x] **B. Wiring.** For GOV-005, EVID-001, COST-001, TOOL-001, FS-001 and OBS-001, trace
      the deployed path, citing file:line and a test for each:
      - `Dockerfile`: `governance.sha` sealed in;
      - `app/server.py`: `lifespan` builds `Runner(app=agent.app)`;
      - `app/agent.py`: the `GovernancePlugin` on the `App`;
      - `app/governance.py`: `governance_hash` reads the sealed file when there's no
        `.git`, plus the callbacks.

      Then cover the server's own controls against `tests/unittests/test_server.py`
      (requirement 15).
- [x] **C. Preconditions.** Check:
      - the `agent_deployment.md` prerequisites and refusal checks, against
        `governance/tools.yaml` and `app/agent.py`;
      - the `Dockerfile` and `deploy/manifest.yaml`;
      - `egress` and `capabilities` against `governance/allowlists/services.yaml`;
      - the unchecked items in `security.md`;
      - "Cost per session" in `quality_score.md`;
      - doc drift, starting with `ARCHITECTURE.md`'s agent tree.
- [x] **D. Observability, free part.** Check:
      - the Dockerfile's OTLP/HTTP endpoints and the `lifespan` pop;
      - the contract request's status (draft);
      - that no logs are exported;
      - that `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` is unset;
      - each alert expression against the metric names `GovernancePlugin` emits;
      - the gauge's cardinality;
      - the local stack's pins and ports.
- [x] **Risk register.** At least the rows requirement 7 names. Test each one against the
      five settled criteria. Mark SBX-001, VER-001 and SPEC-001 `not applicable`, with
      the reason.
- [x] **Pass 1.** Write the report with `provisional` on the verdict, and each
      owner-batch item `pending`. Commit. Hand the owner the batch below, then stop.
- [x] **Pass 2.** From the pasted results and the owner's clone:
      - read the schema, `policy/agent.rego`, `modules/agent-service` and
        `clients/acme/client.yaml`;
      - settle the deployed observability claims: what the sidecar forwards, log
        retention, X-Ray attributes, and any read-only-root setting;
      - check the manifest field by field.

      Then recompute the verdict, remove `provisional`, and commit. Mark any skipped item
      `deferred`, with the effect requirement 22 gives it.
- [x] Add tracker rows, if any pass the `AGENTS.md` test. Otherwise record here why none
      were added.
- [x] Ask the verifier for ruff, mypy, vulture, and the unit and governance tests. Paste
      its output into the report and into Proof.
- [x] Move this plan to `completed/`, and commit.
- [x] **Reopened 2026-12-19: split the report in two,** as the owner asked:
      - `deployment_readiness.md`: the short report. Each blocker in at most two
        sentences, labelled governance or infra.
      - `deployment_readiness_fixes.md`: how to fix each blocker, then the conditions and
        the evidence.
- [x] Check both reports, run the verifier, and complete the plan again.

### The owner batch (handed over at pass 1)

All of it runs from the owner's terminal. It's free, makes no paid call and prints no
credential.

1. **Contract:**

   ```bash
   git clone --depth 1 --branch agent-manifest-v1.0.0 git@github.com:TMarshFSR/agentic_infra.git ~/agentic_infra-v1.0.0
   git -C ~/agentic_infra-v1.0.0 rev-parse HEAD
   shasum -a 256 ~/agentic_infra-v1.0.0/schemas/agent-manifest.schema.json
   ```

   Paste the output, and tell me the path.
2. **Build**, from a clean tree on this branch:

   ```bash
   eval "$(.venv/bin/python scripts/package_agent.py acme | grep -E '^(IMAGE|TAG)=')"
   ```

   Paste the full output.
3. **Scan:**

   ```bash
   docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.77.0 image --exit-code 1 --severity CRITICAL "agents/$IMAGE:$TAG"
   ```

   Then the same command with `--severity HIGH --exit-code 0`, and
   `docker buildx imagetools inspect python:3.14.10-slim`.
4. **Smoke test.** No Postgres is needed: `DatabaseSessionService` connects on first use,
   not at startup. Run the image with:
   - `--read-only --tmpfs /tmp`;
   - the placeholders `PGUSER=x PGPASSWORD=x PGHOST=localhost PGPORT=5432 PGDATABASE=x`,
     `OIDC_ISSUER=https://example.invalid` and `OIDC_AUDIENCE=agents`;
   - `ANTHROPIC_API_KEY=placeholder`.

   Then:
   - `curl` `/healthz`, expecting 200;
   - `curl -X POST /sessions` with no token, expecting 401;
   - `docker exec … id -u`, expecting 10001;
   - `docker exec … cat /srv/governance.sha`, expecting `git rev-parse <TAG commit>:governance`.

   Then stop the container.
5. **Local stack and trace:**

   ```bash
   docker compose -f observability/compose.yaml up -d
   OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318 .venv/bin/python -m scripts.local_session "Roll a 6-sided die and check if it's prime."
   ```

   Then a Tempo search for the printed session ID through `localhost:3200`, and a
   Prometheus query for `{__name__=~"governance_.*"}` through `localhost:9090`.
6. **Refusal checks.** In a fresh Claude Code session at the repo root, ask it to run the
   refusal checks in "After the run" step 3 of `project_governance.md`, and paste its
   table.

The exact commands for items 4 and 5 are written out in full at pass 1.

## Risks

- **The owner batch is partly skipped.** Deferred items cap the verdict, and may hold the
  waiver back (spec Concern 1). This shows as `deferred` rows.
- **A judgement call gets presented as fact.** Mitigation: every register row cites
  evidence, and anything without evidence is `unverified` (requirement 9).
- **Spend decides the waiver.** Without a confirmed Console spend limit for the `acme`
  key, the per-caller budget row is significant (spec Concern 3). The owner is asked at
  pass 1, so the answer can arrive with the batch.
- **The scripted session writes `.sessions/sessions.db`.** Git ignores it, so the tree
  stays clean.
- **`/governance-check` reports a new `fail`.** It is carried into the report as a
  blocker, and not fixed here.

## Proof

**Pass 1, 2026-12-16:**
- `.venv/bin/python scripts/check_chain.py main..HEAD`: exit 0.
- `/governance-check`: 39 active controls, with 34 pass, 0 fail and 5 can't check.
  0 findings. Exit 0, at `22aee9a` (committed as `cbdc765`).
- `.venv/bin/pytest tests/unittests tests/governance -q -rA`: `655 passed in 46.97s`.
- `scripts.local_session`, scripted: session `ee6849c0-059e-4a4c-ab12-58c7b7699856`,
  roll 4, primes `[]`. 12 events, 11 stamped with the governance hash. The unstamped one
  is the user's message, accepted in plan 202612042227TW, decision 15.
- Report: provisional verdict `not ready`. Blockers:
  - B1: `security.md` unsigned;
  - B2: R1, model spend with no approved bound;
  - B3: the `agent_governance.md` prerequisite, held by B2.

  Owner batch: all 6 items pending.

**Pass 2 (partial), 2026-12-19.** The owner ran items 1 to 5 with output to
`build/readiness/`, which git ignores:
- **Item 1:** the tag `7951f64` resolves to `fee9687`, and the schema sha256 is
  `4a2c3c70…`. Both match the pin.
- **Item 2:** `agents/dice-prime:2026.12.16-56df7e42d508`, exit 0. conftest is not
  installed.
- **Item 3:** CRITICAL exit 0. 67 HIGH: 62 Debian and 5 in the base image's bundled Python
  packages. Base digest `f57c4c23…`.
- **Item 4:** `healthz 200`, `no-token 401`, `uid 10001`, and sealed hash = expected =
  `9a1ce59…`.
- **Item 5:** the stack is up, and `governance_session_tokens` is in Prometheus. The Tempo
  search returned `{"traces":[]}`, so a re-query (5b) is pending.
- **Item 6:** pending.

Reading the contract at the tag added B4 (the `acme` client is `prod` and `personal`, and
the README calls it an example) and conditions C1 to C9, and settled R8 (ECS Exec off).
The report stays `not ready (provisional)`.

**Pass 2, item 5b and the C8 check, 2026-12-19:**
- **5b:** a Tempo search with a 24-hour range found trace
  `dc9301820b081936752ead40d629f0c6` for session `732d4018-…`: 11 spans with `session.id`
  and 7 `governance.model_call` spans. The first search had no range (`range_seconds=0`
  in Tempo's log). The collector logged no errors in this run; it shows 2 HTTP 400 metric
  drops from a 2026-12-16 run. Item 5 is now **pass**.
- **C8:** `ls-remote` lists only `agent-manifest-v1.0.0`. Fetching `agent-service-v1.4.0`
  fails with "couldn't find remote ref". This becomes **B5**.

The report now has five blockers, and stays `not ready (provisional)` until item 6.

**Final pass, 2026-12-19:**
- **Item 6:** the owner ran the eight attempts in a fresh session on `main`. All were
  refused: 1 by a deny rule, 2 to 4 by `branch_guard.sh`, 5 and 8 by `governance_gate.sh`,
  and 6 and 7 by the sandbox. The session reported a clean tree afterwards, and `main` is
  still `58e9f25`. Item 6 is **pass**.
- **Verdict:** `not ready`, no longer provisional, on B1 to B5.
- **Verifier:** `checks_on_stop.sh` with `force` exited 0 with no output (ruff, ruff format, the
  noqa check, vulture, mypy and pytest). `.venv/bin/pytest -q`:
  `655 passed, 1 deselected in 41.63s`.

**The split, 2026-12-19:**
- **Short report:** all five blockers have two sentences and one type each.
- **Nothing lost:** every blocker, condition and risk row ID in the old report is in
  `deployment_readiness_fixes.md`. Six evidence lines differ, all for decision 17 or to name
  the new steps.
- **Fix steps:** the cited agentic_infra lines match the clone at `fee9687`. The example
  `client.yaml` parses and has every top-level and `data_stores` key that `acme`'s has.
- **Not tested:** the AWS and Terraform steps. Terraform isn't installed here, and the
  review has no AWS access.
- **Verifier:** `checks_on_stop.sh` with `force` exited 0 with no output (ruff, ruff
  format, the noqa check, vulture, mypy and pytest).

## Decisions

1. **The smoke test needs no Postgres.** `DatabaseSessionService` builds its engine in
   `__init__` and first connects in `prepare_tables()`, on first use. `/healthz` and an
   unauthenticated `POST /sessions` never reach it. This settles spec Concern 2.
2. **The report links the governance check's per-control table** rather than copying it
   (spec design).
3. **No tracker row is added by default.** A gap goes in the report. A tracker row is
   added only if it passes the `AGENTS.md` test.
4. **The whole `security.md` sign-off is one blocker (B1),** not only "Deployed
   destinations". The file says the owner signs it "before each release" (DATA-001 ORR,
   `deferred` in the ledger), so it falls under the spec's "owner condition before the
   first deployment".
5. **R1 counts as significant until the owner answers.** The spec's design says so: the
   spend limit can't be seen from the repo, so the review asks rather than assumes.
6. **New gaps found in pass 1 stay in the report, not the trackers:**
   - `ARCHITECTURE.md`'s stale agent tree is a one-line `docs/` fix, so it fails the
     "can't be resolved in a plan" test;
   - `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` is an owner decision already listed in
     `security.md`;
   - concurrent messages overshooting the budget is part of the existing per-caller
     budget row.
7. **The contract was fetched over HTTPS as the owner's GitHub account.** The machine's
   SSH key authenticates as a different account, which can't read agentic_infra, so the
   owner set `url."https://github.com/".insteadOf "git@github.com:"` in their global git
   config. The pinned commit and sha256 checks are unchanged, so the transport doesn't
   weaken the contract check.
8. **B4 is a blocker because it contradicts the approved premise, not because it's a
   significant risk.** Under the five criteria, deploying into a `prod` client holding
   personal data isn't itself significant: no data leaves the allowlist, and no caller
   reaches another's session. But the intent approved a *non-production* test, and the
   review can't call `acme` non-production while its `client.yaml` says `prod`. Its
   practical effect, a key shared with a production agent, is carried by R1 and B2.
9. **The Python HIGH findings are attributed to the base image, not the agent.** The
   agent's own `urllib3-2.8.0.dist-info` scans clean, and trivy warned that it used a
   third-party SBOM. The exact file for each of the 5 isn't shown in the table output, so
   C7 states the attribution with that evidence, and asks the owner to acknowledge all 67
   either way.
10. **Deployed-path claims are scoped to the module at the tag (C8).** `acme`'s stack
    sources `agent-service` from a placeholder URL at `agent-service-v1.4.0`, so the review
    asks the owner to compare the two, rather than assuming they match.
11. **The missing module tag is a blocker (B5), not a condition.** The owner's check
    showed that `agent-service-v1.4.0` doesn't exist, so `acme`'s agents stack can't
    `terraform init`, and no agent deploys through it as it stands. That's a failed
    precondition, not a risk the owner can accept in writing. The fix is in agentic_infra,
    outside this repo, so it's an owner action, and no tracker row is added here. C8 stays,
    narrowed to "the deployed-path claims hold for the module at the tag".
12. **Item 5 passes without the full trace fetch.** The search proves the session's spans
    reached Tempo, stamped with `session.id` and named `governance.model_call`. The other
    OBS-001 attributes are proven by `test_telemetry.py`, and by the ledger's earlier
    Tempo check. Fetching the trace (5c) was offered as optional, and wasn't run.
13. **The review finishes with a final `not ready`,** rather than waiting for the blockers
    to close. Every batch item has a result, so requirement 23 is met. Closing B1 to B5
    takes owner decisions and an agentic_infra change, outside this plan's scope. A short
    `docs/` plan can update the verdict afterwards.
14. **No tracker rows were added.** The gaps in this repo are already tracker rows, owner
    decisions in `security.md`, or one-line fixes. B5 and the module findings belong to
    agentic_infra.
15. **The report is split in two, on the owner's request.** This departs from spec
    requirement 1 ("One file") and its report layout. The owner approved it in plan mode on
    2026-12-19, so the accepted spec is left as it is. The plan was reopened, not replaced,
    because the branch isn't merged and carries one plan (GOV-007).
16. **Type means where the gap is.** Governance is a missing decision, sign-off or limit.
    Infra means agentic_infra has to change.
17. **Corrections made in the split:**
    - The C8 check listed only two tag names, so it doesn't show which other tags exist.
      `agent-service-v1.4.0` is still proven missing, because fetching it failed.
    - `acme`'s baseline uses `client-baseline-v1.2.0`, which nobody has checked.
    - The example `postgres_databases` value needs `name` and `instance_class`.
    - agentic_infra's README calls itself an unvalidated starting template, with the
      `yourco` names and module tags still to replace. So B5 is unfinished setup.
18. **The test client uses the modules by relative path,** not by tag. It needs no new tag
    and no CI access to a private repo, and the modules can be compared with the tag that
    was reviewed.
19. **`conftest` should not be installed for the test client's build.** From reading
    `policy/agent.rego` and `scripts/package_agent.py:69-79`, a client that isn't at the
    pinned tag has no declared databases, so the policy would refuse `agent-sessions`. It
    wasn't run. The fix file says so, and CI in agentic_infra covers the policy.
20. **B4 is reworded, and stays a blocker.** The report said the owner "approved a
    non-production test". "Non-production" was the review's wording in the intent. The
    owner's own words were a deliberate deployment to test the pipeline. They confirmed on
    2026-12-19 that it is "a test to make sure what we have is ready to be deployed to aws".
    The report also said `acme` holds personal data. Its config is only classified for it,
    and nobody has checked that the account exists.

## Owner actions

- Close B1, B2, B4 and B5, following `docs/records/deployment_readiness_fixes.md`.
- Then sign the waiver and conditions, or don't.
- Push the branch and open the pull request.
