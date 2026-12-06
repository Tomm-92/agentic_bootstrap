# Spec 202612061123TM: agent-deployment

Intent: [202612061123TM-agent-deployment](../intent/202612061123TM-agent-deployment.md)
Status: accepted
Accepted by: Thomas M, 2026-12-06

<!-- Copy to docs/execution-plans/spec/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts plan mode. -->

The owner accepted the intent with every open-question recommendation as it stood. This
spec follows them. It departs from one, question 5: it uses `joserfc` instead of Authlib.
Decision D4 gives the reason.

The facts about agentic_infra below were read at commit
`fee9687549a322c1ac5d2f16178ccef911878382` (tag `agent-manifest-v1.0.0`). I read them with
`git show <commit>:<path>` from the owner's clone, and the schema's sha256 matched the pin.
The SSH fetch from this session failed with `Permission denied (publickey)`. Requirement 3
re-checks the commit and hash on every fetch.

## Requirements

### The pin and the manifest check

1. `deploy/infra-contract.yaml` is the only place that names the contract. It holds the repo
   (`git@github.com:TMarshFSR/agentic_infra.git`), the tag (`agent-manifest-v1.0.0`), the
   commit (`fee9687549a322c1ac5d2f16178ccef911878382`) and the schema's sha256
   (`4a2c3c70b790952624a07e82360ca057a182c7c89bb6eec8ee08a6f24ffcf65f`). No other file
   repeats them. The instruction file and the README name the file, not its values.
2. `scripts/package_agent.py` fetches the contract with
   `git clone --depth 1 --branch <tag> <repo> <temp dir>`. It never reads `main`, a branch,
   or a path the user passes.
3. It refuses to go on, exiting non-zero with a message naming the mismatch, when:
   - the clone's `HEAD` isn't the pinned commit;
   - the sha256 of `schemas/agent-manifest.schema.json` isn't the pinned one;
   - the schema's validator class (`jsonschema.validators.validator_for(schema)`) lacks a
     working `hostname` format checker. Without `fqdn` installed, jsonschema skips that
     check silently.
4. It validates the manifest with that class and its `FORMAT_CHECKER`, and reports every
   error, not only the first.
5. When `conftest` is on `PATH`, it runs `conftest test --policy <clone>/policy <manifest>`,
   adding `--data <clone>/clients/<client>/client.yaml` when that file exists at the tag. A
   conftest failure refuses the build. When conftest is missing, or `client.yaml` is, it says
   which checks it skipped.
6. It refuses a manifest whose `health_check` isn't `/healthz`, the path the server serves.

### The build

7. `scripts/package_agent.py <client>` refuses a working tree with uncommitted changes to
   tracked files. It computes:
   - the image tag `<YYYY.MM.DD>-<short commit>`, from the UTC commit date of `HEAD`, so the
     same commit always gets the same tag;
   - the governance hash, `git rev-parse HEAD:governance`.
8. It reads `deploy/manifest.yaml`. That file has no `image_tag`: the script adds it. It
   writes the result to `build/<name>.yaml`, which is git-ignored, and then runs
   requirements 2 to 6 on that file.
9. It builds the image from `git archive HEAD`, never from the working tree:
   `docker buildx build --platform linux/arm64 --build-arg GOVERNANCE_SHA=<hash>
   --build-arg PORT=<manifest port> -t agents/<image>:<tag> --load -`. Untracked files,
   `.env` and `.git` can't reach the image. It never pushes.
10. The `Dockerfile`:
    - starts from an exact-version `python:3.14.N-slim` tag, matching the venv's version;
    - installs `requirements.txt` with `requirements-dev.lock` as constraints, so the
      runtime gets exactly the locked versions and none of the dev tools;
    - copies only `app/` and `governance/`;
    - fails the build if `GOVERNANCE_SHA` is empty, and writes it to `governance.sha`;
    - sets `HOME=/tmp` and `PYTHONDONTWRITEBYTECODE=1`;
    - sets `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT=http://localhost:4318/v1/traces` and
      `OTEL_EXPORTER_OTLP_METRICS_ENDPOINT=http://localhost:4318/v1/metrics`;
    - runs as a non-root user, and serves `uvicorn app.server:api` on `0.0.0.0:$PORT`.
11. The image runs with a read-only root filesystem. Nothing in it writes outside `/tmp`.

### The runtime

12. `governance_hash(repo)` keeps its git behaviour when `repo/.git` exists. Without `.git`,
    it returns the contents of `repo/governance.sha`, and raises `GovernanceError` when
    that file is missing or empty. So GOV-005 still fails closed.
13. `app/server.py` defines a FastAPI app named `api`, with its OpenAPI and docs routes
    turned off and three routes:
    - `GET /healthz` returns 200 `{"status": "ok"}`, with no token and no database call;
    - `POST /sessions` creates a session for the caller and returns its `id`;
    - `POST /sessions/{session_id}/messages`, with `{"text": ...}`, runs one turn and
      returns the final reply text. A session the caller doesn't own returns 404.
14. Both session routes need `Authorization: Bearer <token>`. The server takes the
    issuer's `jwks_uri` from `<OIDC_ISSUER>/.well-known/openid-configuration`, and caches
    the key set, refetching once on an unknown `kid`. A token is accepted only when:
    - it's signed RS256 by a key in that set;
    - `iss` equals `OIDC_ISSUER`, and it hasn't expired;
    - it has a `sub`;
    - either `aud` contains `OIDC_AUDIENCE`, or `scope` contains `<OIDC_AUDIENCE>/invoke`,
      Cognito's form at the pinned tag.

    Any other request gets 401, with no detail of why. The session's ADK `user_id` is the
    token's `sub`, never a value from the request. The token itself is never logged, never
    stored in session state and never put on a span.
15. At startup the server builds `DatabaseSessionService` from `PGHOST`, `PGPORT`,
    `PGDATABASE`, `PGUSER` and `PGPASSWORD`, as `postgresql+asyncpg`, URL-quoted, with TLS
    required (`connect_args={'ssl': 'require'}`). It fails to start when any of the five is
    missing. Event compaction stays off, as it is today (EVID-001).
16. At startup the server sets its own trace and metric providers, with ADK's OTLP/HTTP
    exporters, which read the endpoints in requirement 10. It doesn't call
    `maybe_set_otel_providers`, which would also send logs over HTTP to the gRPC port. Logs
    go to stdout, which agent-service ships to CloudWatch.
17. The plugin's tool-target set leaves out the new `deployed_sinks` key in
    `services.yaml`. A data sink is never a tool target.

### The example agent's manifest

18. `deploy/manifest.yaml` describes `app/`. The build session asks the owner for the
    values marked "asked", one at a time, each with this recommendation:

    | Field | Value |
    | --- | --- |
    | `name`, `image` | asked; recommended `dice-prime` |
    | `cpu`, `memory` | `256`, `512` |
    | `port`, `health_check` | `8080`, `/healthz` |
    | `scaling` | `{min: 1, max: 2, cpu_target: 60}` |
    | `env` | `OIDC_ISSUER` and `OIDC_AUDIENCE`: asked; audience recommended `agents` |
    | `secrets` | `[anthropic_api_key]`: agent-service injects it as `ANTHROPIC_API_KEY` |
    | `capabilities` | `[{type: postgres_rw, target: agent-sessions}]` |
    | `egress` | `[api.anthropic.com, <OIDC issuer host>]` |
    | `data_classification` | asked; recommended `internal` |

    The client name is asked too. It's the argument to the script. An unknown answer is
    recorded as an open question, never guessed.

### Governance and documents

19. The proposal at `proposals/202612061123TM/` holds:
    - `docs/bootstrap-implementation/agent_deployment.md`, the instruction file;
    - the edits that protect it, in every list that names `agent_governance.md` as
      protected: `.claude/settings.json` (an `Edit(...)` deny rule and a sandbox
      `denyWrite` entry), `AGENTS.md`'s protected paths, `.githooks/check_branch.sh`,
      `.github/CODEOWNERS` and `.github/workflows/governance.yml`'s protected-path diff;
    - `governance/allowlists/services.yaml`, with a new `deployed_sinks` key naming three
      sinks (DATA-001):
      - the ADOT sidecar at `http://localhost:4318`;
      - the `postgres_rw` session store;
      - CloudWatch Logs, which receives stdout through `awslogs`.
20. `agent_deployment.md` follows its siblings' form, and covers:
    - **Prerequisites:** Docker with buildx, SSH access to agentic_infra, an AWS profile for
      the shared-services account, and conftest (optional).
    - **The design questions** in requirement 18, asked one at a time with
      recommendations.
    - **What it generates and checks** (requirements 1 to 18).
    - **The refusals:**
      - an agent with a tool whose `paths` is non-empty, because there's no persistent
        writable storage;
      - an agent with a `confirm`-tier tool, because the HTTP routes have no confirmation
        flow.
    - **The owner batch:** exact commands.
    - **"When the contract isn't enough":** the six steps from the intent, with the
      contract-request template.
21. `docs/contract-requests/template.md` holds the fields a request needs:
    - the need, and its class (`client.yaml`, manifest, new capability, new field or module
      only);
    - why the current contract can't express it;
    - the proposed schema, policy and module change;
    - the version bump (minor or major), and the rollout order: module first, then the
      manifests that use it;
    - the pin bump plan here.
22. `docs/contract-requests/202612061123TM-otlp-http-port.md` is the first request. It's a
    module-only change: agent-service points `OTEL_EXPORTER_OTLP_ENDPOINT` at the gRPC port,
    4317, but the ADK SDK exports OTLP over HTTP, on port 4318.
23. `README.md`:
    - "Getting started" says five instruction files, and adds row 5 for
      `agent_deployment.md`;
    - a new step 7, "Deploy the agent", points to it;
    - the protected-paths paragraph names it.
24. `docs/bootstrapper_tech_debt_tracker.md` gains three rows. Each names its rule and what
    closes it:
    - **No ECR push role this repo can use.** shared-services trusts only the `infra` repo,
      so the owner pushes with their own SSO session.
    - **No persistent writable storage.** The root filesystem is read-only and `/tmp` is
      ephemeral, so an agent that writes outputs (FS-001) can't be deployed.
    - **No way to run the Docker verify sandbox on Fargate.** This affects SBX-001 and
      VER-001 (A02).
25. **Dependencies (DEP-001).** These are listed in the plan for the owner's approval, and
    pinned in `requirements-dev.lock`. Requirement 3 refuses to run without `fqdn`.

    | Package | Goes in | Why |
    | --- | --- | --- |
    | `asyncpg` | `requirements.txt` | new |
    | `fastapi`, `uvicorn`, `joserfc`, `httpx` | `requirements.txt` | locked already, through ADK and anthropic; made direct, with ranges, because the server imports them |
    | `jsonschema`, `fqdn` | `requirements-dev.txt` | build-time only |

### Tests

26. Live tests pass before and after the proposal is applied:
    - `tests/governance/test_settings.py` derives its protected paths from AGENTS.md's
      list, as `test_hooks.py` already does, instead of its hard-coded dict. AGENTS.md and
      the settings change together in the proposal.
    - That test change is its own commit, with the reason.
    - New tests that read `services.yaml` add `deployed_sinks` to a temporary copy of
      governance (the `repo` fixture), never to the live file.
27. **New unit tests, with no network and no Docker:**
    - the pin check, against a local bare repo standing in for the remote;
    - the sha256 and commit refusals;
    - the missing-`hostname`-checker refusal;
    - schema and format errors, using a small test schema written in the test, never a
      copy of agentic_infra's;
    - the image-tag format;
    - the sealed hash, with and without `governance.sha`;
    - the server's health check, the 401 paths, `sub` binding and the cross-user 404, with
      keys made in the test;
    - the telemetry endpoints;
    - the `deployed_sinks` exclusion.

## Design

**The flow.** The owner runs `scripts/package_agent.py <client>` outside the session
sandbox, because it needs SSH and Docker. In order, it:

1. refuses a dirty tree;
2. computes the tag and the governance hash;
3. writes `build/<name>.yaml`;
4. fetches the pinned tag;
5. checks the commit, the sha256 and the format checker;
6. validates the manifest, then runs conftest;
7. builds the image from `git archive HEAD`.

The scan and the push stay as separate owner commands, so pushing is always a deliberate
human step.

**The owner batch** (exact commands, in the instruction file and the plan):

```bash
.venv/bin/python scripts/package_agent.py <client>      # prints IMAGE and TAG
docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:<pinned> \
  image --exit-code 1 --severity CRITICAL agents/$IMAGE:$TAG   # severity_gate: critical blocks
aws sso login --sso-session yourco && export AWS_PROFILE=shared
REG=$(aws sts get-caller-identity --query Account --output text).dkr.ecr.eu-west-2.amazonaws.com
aws ecr get-login-password | docker login --username AWS --password-stdin $REG
docker tag agents/$IMAGE:$TAG $REG/agents/$IMAGE:$TAG && docker push $REG/agents/$IMAGE:$TAG
```

The push works only after `agents/<image>` is in shared-services' `agent_images` and that
stack has been applied. The owner's infra PR does that first, then adds
`build/<name>.yaml` as `clients/<client>/agents/<name>.yaml`.

**The sealed hash.** The build passes `git rev-parse HEAD:governance` into the image and
copies `governance/` from the same `git archive HEAD`. So the sealed hash and the files can't
disagree, and the read-only root keeps them from changing afterwards.

**Each agentic_infra setting, checked at the tag:**

| Setting | Where at the tag | How the image meets it |
| --- | --- | --- |
| ARM64 | `agent-service` `runtime_platform` | `--platform linux/arm64` |
| Read-only root, `/tmp` volume | `readonlyRootFilesystem`, `mountPoints` | `HOME=/tmp`, no bytecode, no local storage |
| Port | `portMappings` from the manifest's `port` | `PORT` build arg from the manifest |
| Health check | target group: `matcher = "200"`, no auth header | `/healthz`, unauthenticated |
| OIDC | schema `env.required`; client-baseline scope `agents/invoke` | requirement 14 |
| Postgres | `postgres_env` and `postgres_secrets`; RDS `force_ssl` | requirement 15 |
| OTLP | `OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317`; ADOT gRPC 4317, HTTP 4318 | requirements 10 and 16, plus request 22 |
| Secrets | `upper(name)` from `<client>/<name>` | `ANTHROPIC_API_KEY` from `anthropic_api_key` |
| Images | `agents/<image>`, `IMMUTABLE`, scan on push, listed in `agent_images` | tag from the commit; owner PR order |

**Options rejected:**

- **ADK's `get_fast_api_app`.** It serves dozens of routes on the internet-facing ALB,
  including eval, debug, trace, memory and builder routes. It takes `user_id` from the path
  or the body, and writes local storage. Binding each of those routes to the token is more
  code, and more risk, than three routes of our own.
- **Recomputing the tree hash at runtime.** That would duplicate git's tree format in
  Python, to guard against a change that the `git archive` build and the read-only root
  already rule out.
- **`maybe_set_otel_providers`.** It always adds a logs exporter at the generic endpoint,
  which is the gRPC port. And the generic endpoint is the wrong port for ADK's HTTP
  exporters.
- **A `.dockerignore`.** It filters the working tree, so it can still miss a file such as
  `.env`. `git archive` includes only committed files.
- **Authlib's `authlib.jose`.** Its maintainers deprecated it in favour of `joserfc`, which
  is already locked as Authlib's own dependency.
- **Changing `project_governance.md`.** It records how stages S01 to S09 were built.
  Precedent from plan 202612042227TW leaves it as it is. Requirement 19 changes the live
  lists.
- **Pinning the base image by digest.** This session can't resolve a digest, and adding one
  would put an owner round-trip in the middle of the plan. See Concerns.

## Out of scope

- Pushing images, pushing this repo, or editing, branching or pushing agentic_infra.
- Bedrock (`bedrock_invoke`) and any model change (MODEL-001).
- An ECR push role, persistent storage and the Fargate verify sandbox. These become tracker
  rows (requirement 24).
- A confirmation flow over HTTP, streaming, A2A and a web UI.
- Building the image in CI.
- Raising contract request 22 in agentic_infra. The owner decides whether to.

## Policies checked

### spec-security report

Produced by `/spec-security` on this draft. Diffs are reviewed by the CI review, not here.

- **DATA-001: finding, resolved in the spec.** Deployed sessions go to the client's RDS,
  traces and metrics go through the ADOT sidecar to X-Ray and Managed Prometheus, and
  stdout goes to CloudWatch Logs. ADK can log content, so CloudWatch counts as a sink. None
  of these is in `services.yaml` today. Requirement 19 adds a `deployed_sinks` key naming
  all three, and requirement 17 keeps them from becoming tool targets. Nobody gets a shell:
  agent-service sets `enable_execute_command = false` at the tag, and the agent runs no
  sandbox.
  - The exporter test (`test_observability.py`) still binds the local collector to
    `telemetry_exporters`, so the new key doesn't weaken it.
  - Residual gap: nothing tests that the image's endpoints are the allowlisted ones. The
    requirement 27 telemetry test closes that.
  - The data-handling sign-off is still planned, so nothing relies on it.
- **SEC-002: no finding.**
  - `ANTHROPIC_API_KEY`, `PGUSER` and `PGPASSWORD` come from Secrets Manager through ECS
    secrets. They're never in the image, the manifest's `env` or the repo.
  - `agent.rego` rejects `env` keys that look like secrets.
  - The database URL and the bearer token must never be logged, stored or put on a span.
    The spec originally named only the URL; requirement 14 now covers the token too. The
    plan adds a unit test that no span attribute or session state holds either.
  - The trivy command mounts the Docker socket on the owner's machine. Requirement 25's
    pinned image keeps that a reviewed choice.
  - The verify.sh secrets stage is still planned, so nothing relies on it.
- **SEC-001: no finding.** The build uses `git archive HEAD`, which can't include `.env`.
  Nothing reads one.
- **DEP-001: finding, resolved in the spec.** Requirement 25 lists every new or
  newly-direct package for the owner's approval, pinned in the lock. Trivy runs as a
  pinned container image, also listed for approval. The plan checks every package name
  against PyPI before pinning it. The runtime allowlist check is still planned, so nothing
  relies on it.
- **TOOL-001: no finding.** No tool or tier changes. Requirement 17 narrows the target set.
- **FS-001: no finding.** The image can't write under `output_root`, because it's
  read-only. Requirement 20 refuses agents with `paths` tools until storage exists.
- **SBX-001: no finding for this change.** The deployed agent runs or scans nothing it
  generates. The Fargate gap is a tracker row (requirement 24). The control is still
  planned, so nothing relies on it.

Not touched: none. Every checklist rule was considered above.

### Other rules from `governance/rules.yaml`

- **GOV-002:** every protected change goes through `proposals/202612061123TM/`. The branch
  is `governance/agent-deployment`.
- **GOV-004 and GOV-007:** every commit carries the trailers, and the branch carries one
  plan.
- **GOV-005:** requirements 9 and 12. The sealed hash comes from a clean, committed tree,
  and is missing means no start. Every event is still stamped by `on_event_callback`.
- **GOV-006:** `services.yaml` changes the governance hash. Before the handover, the plan
  writes and commits `## Next session`, saying where the work stands, what the owner
  applies, and the next session's first steps.
- **SCOPE-001 and SCOPE-002:** the plan's `scope_paths` list every path above, and the
  proposal folder.
- **EVID-001:** sessions move to Postgres, which keeps 30 days of backups, matching
  `retention_days`. Compaction stays off.
- **COST-001:** no paid calls in tests or in the build. The runtime budget is unchanged.
- **MODEL-001:** the model is unchanged.
- **OBS-001:** spans and attributes are unchanged. Only the exporter changes.
- **QUAL-001:** no score changes.

### `docs/records/security.md`

This change touches four things the record covers:

- three secrets: `ANTHROPIC_API_KEY` and the RDS-managed `PGUSER`/`PGPASSWORD`;
- caller identity through OIDC;
- network egress to `api.anthropic.com` and the issuer;
- session data at rest in RDS, encrypted with the client's KMS key.

The record itself isn't edited. Its sign-off before the first release still stands.

### `app/AGENTS.md`

The agent tree, tools and callbacks are unchanged. Every ADK API used was verified in the
installed 2.14 source:

- `DatabaseSessionService(db_url, **kwargs)`;
- `Runner(app=...)`, as `scripts/local_session.py` uses it;
- the OTLP/HTTP exporters that ADK's own setup builds.

## Concerns

1. **TLS to RDS is required but not verified.** `ssl='require'` encrypts, but doesn't
   check the server certificate. Verifying it needs the RDS CA bundle in the image, pinned
   by sha256, and this session can't fetch it. *Recommendation:* accept `require` for now,
   and add a fourth tracker row. Or have the owner batch fetch the bundle in a follow-up
   plan.
2. **The image's OTLP endpoints depart from the module's.** The image overrides the
   endpoint with signal-specific variables, because the module's value is wrong for HTTP
   exporters. This isn't a schema workaround, but it does depend on the sidecar's HTTP
   receiver on 4318, which the tag's ADOT config declares. Contract request 22 asks
   agentic_infra to fix it at the source.
3. **The base image is pinned by tag, not by digest.** A tag can be republished.
   *Recommendation:* the owner batch prints the digest it built from. A follow-up plan pins
   it.
4. **The DATA-001 allowlist change alters the governance hash.** The owner has to apply the
   proposal before the build. A build from a commit before the proposal would seal the old
   hash. The owner batch is ordered after the apply for this reason.
5. **The trivy image and the conftest version are new tools (DEP-001).** I couldn't check
   their current versions from this session. The plan pins them once the owner confirms
   them, or the owner batch records the version it ran.
6. **The script can't run in the session.** SSH and Docker are blocked, so the build is
   proven only by its unit tests and the owner batch's output. The plan's Proof section
   waits on the owner's run.
