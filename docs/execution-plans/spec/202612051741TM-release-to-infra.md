# Spec 202612051741TM: release-to-infra

Intent: [202612051741TM-release-to-infra](../intent/202612051741TM-release-to-infra.md)
Status: accepted
Accepted by: Tom M, 2026-12-05

<!-- Copy to docs/execution-plans/spec/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts plan mode. -->

## Requirements

### Where release sits in the workflow

1. Releasing is an optional owner step, separate from the governance run. Nothing in
   `docs/bootstrap-implementation/` or the A01 to A06 run calls `scripts/release.py`,
   builds an image or writes `dist/`. The README documents it as an optional step after
   "Apply the final proposal".
2. Release works on any committed tree in `app/`, including the placeholder agent, so the
   owner can prove the path to `agentic_infra` before or after the governance run. It
   reads nothing from `governance/profile.yaml` purpose keys.

### Release command

3. `.venv/bin/python -m scripts.release` is the one command. It refuses to start while
   any tracked file differs from `HEAD`.
4. It builds the image from `git archive HEAD`, never from the working tree. The
   `Dockerfile` copies only `app/`, `governance/` and `requirements.txt`.
5. The image is `linux/arm64`, built with `docker buildx --platform linux/arm64 --load`,
   and tagged `agents/<name>:<first 12 characters of the commit SHA>`, where `<name>`
   comes from `deploy/deployment.yaml`.
6. The image installs runtime dependencies with
   `pip install -r requirements.txt -c requirements-dev.lock`, so every runtime package
   has the version the lockfile pins. The base image is pinned by digest.
7. The image runs as a non-root user, with `PYTHONDONTWRITEBYTECODE=1`, and starts with
   `--read-only` and a writable `/tmp` only.
8. At build time the release seals the value of `git rev-parse HEAD:governance` into the
   image as a file next to `governance/`.
9. Release writes `dist/<name>.yaml`, and `.gitignore` ignores `dist/`.
10. Before it writes the manifest, release fetches infra's
    `schemas/agent-manifest.schema.json` at the tag `deploy/deployment.yaml` pins, with
    `gh api`, checks its SHA-256 against the pinned hash, and validates the manifest
    against it. A hash mismatch or a failed validation writes nothing.
11. Release refuses while `deploy/deployment.yaml` still holds a template placeholder, or
    names an endpoint whose host matches no pattern in `deployment_services` (DATA-001).
12. Release never pushes or opens a pull request. It ends by printing the push command and
    the path of the manifest for the infra pull request.

### Governance in the image (GOV-005)

13. Without a `.git` directory, the governance layer computes the git tree hash of the
    `governance/` directory on disk and compares it with the sealed hash. It refuses to
    start when the seal is missing or the hashes differ, and `before_run_callback`
    repeats the check on every run.
14. With a `.git` directory, the existing check runs unchanged. No environment variable,
    flag or file skips either check.
15. Every session event in the deployed agent carries the sealed hash, as it does locally.

### Served API

16. `app/serve.py` serves ADK's API server on port 8080, built with ADK's
    `get_fast_api_app`, with the dev UI off.
17. `GET /health` is the only route open without a token. It returns 200 and the
    governance hash.
18. Every other request needs an `Authorization: Bearer` token that:
    - is signed with RS256 by a key from the issuer's JWKS, found through
      `<OIDC_ISSUER>/.well-known/openid-configuration`
    - has `iss` equal to `OIDC_ISSUER`, and a valid `exp` and `nbf`, with 60 seconds of
      leeway
    - has `aud` containing `OIDC_AUDIENCE`, or, only when the token has no `aud`, a `scope`
      containing `<OIDC_AUDIENCE>/invoke`.
    A token with an `aud` that doesn't match is refused even when its scope matches.
19. The token's `sub` is the user. A request whose path or body names a different
    `user_id` gets 403. People and machine callers are treated the same way.
20. Only these routes are served: `/health`, the run routes, and creating, listing and
    reading the caller's own sessions. Every other ADK route, including session deletion,
    the debug, trace, eval and builder routes and `/list-apps`, gets 404.
21. Cross-origin requests are allowed only from the `allow_origins` list in
    `deploy/deployment.yaml`. A wildcard is refused.
22. `app/serve.py` refuses to start while `OIDC_ISSUER`, `OIDC_AUDIENCE` or the session
    store URL is missing, while the session store URL isn't `postgresql+asyncpg`, or while
    `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` isn't `false`. Its error names the variable,
    never its value.
23. The bearer token never appears in a log line, span attribute or session event.

### Sessions and telemetry

24. Sessions go to Postgres in the client's account through ADK's
    `DatabaseSessionService`, with TLS required. Nothing in this repo deletes or expires
    them (EVID-001).
25. Telemetry goes over OTLP to the ADOT sidecar on `localhost:4317` only. The Dockerfile
    sets `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`.

### Governance changes, by proposal

26. `governance/allowlists/services.yaml` gets a `deployment_services` key, with host
    patterns for the ADOT sidecar, X-Ray, Amazon Managed Prometheus, CloudWatch Logs, RDS
    and the OIDC issuers.
27. `GovernancePlugin` leaves `deployment_services` out of the tool-target allowlist, and a
    unit test proves an entry there is refused as a tool target.
28. `governance/rules.yaml` gets these planned controls, each with a row in
    `docs/records/governance_activation.md`:
    - GOV-005: sealed governance hash checked against the image's `governance/` tree at
      startup and every run
    - DATA-001: `scripts/release.py` refuses deployment endpoints outside
      `deployment_services`
    - DATA-001: `app/serve.py` accepts only valid OIDC tokens and serves each caller only
      their own sessions
    - EVID-001: `app/serve.py` accepts only a Postgres session store and serves no session
      deletion

### Tests and checks

29. Unit tests cover requirements 3, 8, 10, 11, 13, 14 and 17 to 23 with no network and no
    Docker: a test RSA key and a stubbed JWKS, a stubbed `gh` and `docker`, and SQLite in
    place of Postgres where `build_app` is called directly.
30. The owner batch holds the checks the session can't run: the arm64 build, starting the
    image with `--read-only --tmpfs /tmp`, `/health`, a refused request without a token,
    and a refused start after a file in the image's `governance/` is changed.

### Docs

31. `README.md`, `ARCHITECTURE.md`, `docs/records/security.md` and the bootstrapper
    tech-debt tracker describe the release, the served API's trust boundary, the new
    services and the deferred gaps below.

## Design

### Where release sits

The image and the manifest come from a separate, optional command, not from the governance
run. That keeps the governance run free of Docker and of infra's contract, and lets the
owner release only when a client needs it. The run's instruction files are protected, and
nothing in them needs to change.

Some of this change is in every clone whether it's released or not: the sealed-hash branch
in `app/governance.py`, `app/serve.py`, the `deployment_services` key and the new controls.
None of it runs locally. `scripts/local_session.py` and `adk web` keep working as they do
now.

### Components

| Component | Does |
| --- | --- |
| `scripts/release.py` | Checks the tree is clean, reads `deploy/deployment.yaml`, checks endpoints against `deployment_services`, builds from `git archive HEAD` with the sealed hash, fetches and verifies infra's schema, writes `dist/<name>.yaml` |
| `Dockerfile` | Pinned arm64 base, non-root user, copies `app/`, `governance/`, `requirements.txt` and the seal; sets `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`; runs `python -m app.serve` |
| `deploy/deployment.yaml` | One client's settings: name, client, sizing, data classification, OIDC issuer and audience, session store, `allow_origins`, and the contract tag and SHA-256. Ships with placeholders |
| `app/serve.py` | `build_app()` wraps `get_fast_api_app` in an ASGI middleware that checks the route allowlist, the token and the `user_id` |
| `app/governance.py` | `governance_hash` gains the no-`.git` branch: hash the tree on disk and compare it with the seal |

### The sealed hash

`git archive` keeps `.git` out of the image, so the image can't run `git rev-parse`. The
release instead writes `HEAD:governance` into the image. At startup the layer rebuilds the
same git tree hash from the files: a `blob <size>\0` SHA-1 per file and a tree object per
directory, with file modes. A match proves the image's `governance/` is the committed one,
which is what GOV-005 asks. The check needs only `hashlib`.

Rejected:

- **Copying `.git` into the image.** It ships the full history, and anything ever committed
  with it.
- **Trusting the seal without hashing the files.** That would let a changed `governance/`
  run under the old hash.
- **An environment variable that skips the check in containers.** GOV-005 allows no mode
  that skips it.

### Authentication

Requirement 18 settles open question 5. A Cognito access token has no `aud`, and its
audience is the resource server, which appears in `scope` as `<identifier>/invoke`. The
scope is used only when `aud` is absent, so a token minted for another audience can't
borrow a matching scope. PyJWT's `PyJWKClient` fetches and caches the issuer's keys.

The middleware binds every request to the token's `sub`. ADK's session service looks
sessions up by app, user and session ID, so a caller who can name only their own `user_id`
can reach only their own sessions.

Rejected:

- **Writing our own routes over `Runner`.** That's a smaller surface, but it loses
  compatibility with ADK's clients and duplicates ADK's request handling. The route
  allowlist in requirement 20 limits the surface instead, and a test pins it.
- **An unauthenticated local mode** (open question 2). Local runs keep using
  `scripts/local_session.py` and `adk web`, which never go through `app/serve.py`.

### Services and data

Requirements 26 and 27 settle open question 1. Infra's endpoints are client- and
region-specific, so `deployment_services` holds host patterns, such as
`xray.*.amazonaws.com`. `scripts/release.py` matches each endpoint in
`deploy/deployment.yaml` against them. The plugin leaves the key out, so no tool can
target these services.

`deploy/deployment.yaml` settles open question 3. It's committed and reviewed in pull
requests, and not protected, because infra's CI checks the same values against the
client's `client.yaml`.

Credentials (`ANTHROPIC_API_KEY` and the Postgres password) come from Secrets Manager
through the ECS task definition's `secrets`, as environment variables. The image holds no
credential, and this repo needs no AWS SDK.

### Dependencies (DEP-001)

| Package | For | Goes in |
| --- | --- | --- |
| `asyncpg` | Postgres driver for `DatabaseSessionService` | `requirements.txt` |
| `PyJWT[crypto]` | Token verification and the JWKS client | `requirements.txt` |
| `jsonschema` | Validating the manifest at release time | `requirements-dev.txt` |

All three are pinned in `requirements-dev.lock`. FastAPI and uvicorn already come with
ADK; the plan confirms this against the installed source.

## Out of scope

- Per-caller rate limiting (open question 4). A tracker row proposes an AWS WAF rate rule
  on the client's ALB.
- Bedrock. The model stays on the Anthropic API, as the intent says.
- Running infra's `policy/agent.rego` locally. Infra's CI runs it on the pull request.
- Pushing the image and opening the infra pull request. The owner does both.
- The `agentic_infra` pull requests themselves: ECR repositories, the Postgres store and
  `postgres_rw`, the Cognito pool and the manifest contract.
- Persisting product-agent output in a deployed agent, and running A02's verification
  sandbox there. See Concerns.

## Policies checked

### spec-security report

- **DATA-001: finding.** New services receive traces, metrics, logs and sessions: the ADOT
  sidecar, X-Ray, Amazon Managed Prometheus, CloudWatch Logs, RDS and the OIDC issuer.
  Requirements 25 to 28 add them to `deployment_services` and check endpoints at release.
  `tests/governance/test_observability.py` covers only the local collector, and the ADOT
  sidecar's exporters are set in infra, so this repo can't prove where the sidecar sends
  data. ECS Exec would give an interactive shell into a task that holds prompts.
  **Fix:** infra's manifest contract fixes the sidecar's exporters and refuses
  `enableExecuteCommand`. Both are listed for the infra pull requests. The ORR sign-off
  control is still planned, so the spec doesn't rely on it.
- **SEC-002: finding.** The Postgres URL in the environment holds a password, and a
  startup error or SQLAlchemy log could echo it. **Fix:** requirement 22 names the
  variable, never its value, and requirement 23 keeps the bearer token out of logs, spans
  and events. The secrets stage of `verify.sh` is still planned (A02), so the spec doesn't
  rely on it.
- **DEP-001: finding.** Three new packages and a pinned base image. Their names are real,
  but the owner's approval isn't recorded yet. **Fix:** the owner approves the table in
  Design when accepting this spec, and the plan pins each one in `requirements-dev.lock`.
  The runtime allowlist check is still planned (A01).
- **FS-001: finding.** The root filesystem is read-only, so writes under `output_root` will
  fail in a deployed agent. The placeholder writes nothing. **Fix:** recorded in Concerns
  and the tracker, not built here.
- **SBX-001: finding.** Fargate has no Docker socket, so A02's verification sandbox can't
  run inside a deployed agent. **Fix:** recorded in Concerns and the tracker, not built here.
- **SEC-001: no finding.** The image comes from `git archive HEAD`, and `.env` is ignored,
  so it can't be in the archive. Release never opens `.env`.
- **TOOL-001: no finding.** No product-agent tool changes, and requirement 27 keeps
  `deployment_services` out of the tool targets.

### Other rules

| Rule | How the design meets it |
| --- | --- |
| GOV-002 | Changes to protected paths, `governance/` among them, go to `proposals/202612051741TM/`. Release never pushes. |
| GOV-004, GOV-007 | Every commit carries the trailers, on `governance/release-to-infra` only. |
| GOV-005 | Requirements 13 to 15. Both branches fail closed. |
| GOV-006 | Applying the proposal changes the hash, so the plan's `## Next session` section hands over first. |
| EVID-001 | Requirement 24: Postgres in the client's account, no deletion route, compaction still off. |
| COST-001 | No paid-model call while building. The token budget still applies per session in the deployed agent. |
| MODEL-001 | The model ID is unchanged, and the image runs the same `MODEL_ID`. |
| OBS-001 | The spans and their attributes are unchanged. `user.id` is now the token's `sub`. |

### docs/records/security.md

The plan adds:

- the served API's trust boundary and the token checks
- the new services, and that prompt capture is off outside this machine
- where credentials come from at runtime
- the open data-processing sign-off for clients approved for `personal` data, whose
  prompts go to the Anthropic API outside AWS (open question 6)

### app/AGENTS.md

`app/serve.py` uses framework built-ins (`get_fast_api_app`, `DatabaseSessionService`)
rather than its own server. The ADK source isn't installed in this checkout, so the plan
verifies each API and the list of ADK routes against
`.venv/lib/python3.14/site-packages/google/adk/` before it relies on them.

## Concerns

1. **Infra must land first.** Release can't validate a manifest until infra tags a
   manifest contract that requires the OIDC settings. Until then the release command can't
   finish, and the owner-batch build is the only end-to-end check.
2. **The manifest's fields aren't known here.** The schema lives in `agentic_infra`. The
   plan reads the pinned version before mapping `deploy/deployment.yaml` onto it.
3. **ADK's route list may change between versions.** The route allowlist is pinned by a
   test against ADK 2.14, so an ADK upgrade that adds a route fails the test instead of
   exposing it.
4. **Session tables are created at first start.** `DatabaseSessionService` creates its
   tables, so infra's `postgres_rw` capability needs `CREATE` on the session schema.
5. **Deployed agents that write output or verify in a sandbox won't work yet.** FS-001
   output needs writable storage, and A02's sandbox needs Docker, which Fargate lacks. Both
   get tracker rows, because they matter only once an agent with those parts is released.
6. **The control list extends the intent.** The intent named new controls for GOV-005 and
   DATA-001. Requirement 28 also adds one for EVID-001, because a deployed agent with a
   deletion route or a `/tmp` SQLite store would break it.
