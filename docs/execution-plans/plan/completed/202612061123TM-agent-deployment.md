---
id: '202612061123TM'
rules: [SCOPE-001, SCOPE-002, GOV-002, GOV-004, GOV-005, GOV-006, GOV-007, DATA-001, DEP-001, SEC-001, SEC-002, EVID-001, COST-001]
scope_paths:
  - proposals/202612061123TM/**
  - app/governance.py
  - app/server.py
  - scripts/package_agent.py
  - tests/unittests/**
  - tests/governance/test_settings.py
  - tests/governance/test_package_agent.py
  - deploy/**
  - Dockerfile
  - .gitignore
  - requirements.txt
  - requirements-dev.txt
  - requirements-dev.lock
  - README.md
  - ARCHITECTURE.md
  - docs/bootstrapper_tech_debt_tracker.md
  - docs/contract-requests/**
---

# Plan 202612061123TM: agent-deployment

## Goal

Intent: [202612061123TM-agent-deployment](../../intent/202612061123TM-agent-deployment.md)
Spec: [202612061123TM-agent-deployment](../../spec/202612061123TM-agent-deployment.md)

Add the bootstrap's fifth step, `agent_deployment.md`, through a proposal. Then follow it
once for the example agent. That produces:

- an arm64 image that runs on agentic_infra's agent-service as it is at
  `agent-manifest-v1.0.0`;
- a manifest that validates against that tag's schema and policy.

The schema is fetched only at the pinned tag and checked against the pinned sha256. Every
step this session can't run (SSH, Docker, the scan, the push) goes into an owner batch.
Spec requirements are cited as R1 to R27.

## Context

**From the owner, answered in plan mode:**

- client `acme`;
- name and image `dice-prime`;
- `OIDC_ISSUER` is a placeholder, `https://cognito-idp.eu-west-2.amazonaws.com/REPLACE-ME`.
  The owner replaces it in the infra PR. The audience is `agents`;
- `data_classification: internal`.

At the tag, acme's `client.yaml` declares the `agent-sessions` Postgres database, and its
data classification is `personal`.

**Versions checked from this session with curl** (pip's TLS fails behind the sandbox proxy):

| Package | Version | Note |
| --- | --- | --- |
| `asyncpg` | 0.32.0 | has a cp314 manylinux aarch64 wheel |
| `fqdn` | 1.6.0 | |
| `python:3.14.10-slim` | | the same patch as the venv |
| trivy | 0.77.0 | |
| conftest | 0.71.1 | |

## Files that change

**Code and tests (live):**

- `app/governance.py`, for R12 and R17:
  - `governance_hash` reads `governance.sha` when `repo/.git` doesn't exist;
  - the plugin's target set leaves out `deployed_sinks`.
- `app/server.py` (new), for R13 to R16:
  - FastAPI `api`, with `openapi_url`, `docs_url` and `redoc_url` set to `None`;
  - `GET /healthz`;
  - `POST /sessions` and `POST /sessions/{id}/messages`;
  - bearer checks with `joserfc` (`jwt.decode`, `KeySet.import_key_set` and
    `JWTClaimsRegistry`, each verified in the installed source first), with the JWKS taken
    from discovery through `httpx.AsyncClient` and cached;
  - a lifespan that builds `Runner(app=agent.app, session_service=DatabaseSessionService(
    database_url(os.environ), connect_args={'ssl': 'require'}))`;
  - its own `TracerProvider` and `MeterProvider`, with `OTLPSpanExporter()` and
    `OTLPMetricExporter()`, which read the signal-specific environment variables.

  It reuses the `Runner(app=...)` pattern from `scripts/local_session.py`.
- `scripts/package_agent.py` (new), for R2 to R9. Its functions:
  - `load_pin`;
  - `fetch_contract(pin, dest)`: clone, then check the commit and the sha256;
  - `validate(manifest, schema)`: `validator_for` and its `FORMAT_CHECKER`; refuses when
    `'hostname'` isn't in the checkers; reports every error;
  - `run_conftest`: only when `shutil.which('conftest')` finds it, adding acme's
    `client.yaml` from the clone as `--data` when it exists;
  - `image_tag`: `TZ=UTC0 git log -1 --format=%cd --date=format-local:%Y.%m.%d`, plus the
    short SHA;
  - `main(client)`: dirty-tree refusal, then `build/<name>.yaml`, then validate, then
    `git archive HEAD | docker buildx build --platform linux/arm64 ... --load -`.

  Errors exit through `sys.exit(message)`, matching the `scripts/` style. There's no
  `print`, which T20 bans.
- `deploy/infra-contract.yaml` (new, R1): repo, tag, commit and sha256.
- `deploy/manifest.yaml` (new, R18): the values above, with no `image_tag`.
- `Dockerfile` (new, R10):
  - `FROM python:3.14.10-slim`;
  - `ARG GOVERNANCE_SHA`, failing the build with `RUN test -n`;
  - `ARG PORT`;
  - installs from `requirements.txt` with `-c requirements-dev.lock`;
  - copies only `app/` and `governance/`, and writes `governance.sha`;
  - sets `HOME=/tmp`, `PYTHONDONTWRITEBYTECODE=1` and the two OTLP endpoints at
    `localhost:4318`;
  - runs as `USER 10001`, with
    `CMD uvicorn app.server:api --host 0.0.0.0 --port $PORT`.
- `.gitignore`: add `build/`.
- Dependencies (R25):
  - `requirements.txt` adds `asyncpg>=0.32,<1`, `fastapi>=0.162,<1`, `uvicorn>=0.54,<1`,
    `joserfc>=1.8,<2` and `httpx>=0.28,<1`;
  - `requirements-dev.txt` adds `jsonschema>=4.26,<5` and `fqdn>=1.6,<2`;
  - `requirements-dev.lock` adds `asyncpg==0.32.0` and `fqdn==1.6.0`. Every other package
    is already pinned.
- Tests:
  - `tests/governance/test_settings.py` derives its `PROTECTED` from AGENTS.md's list, with
    the same parse as `test_hooks.py`. A path ending in `/` becomes `Edit(/x/**)` and the
    sandbox path `./x`.
  - `tests/governance/test_package_agent.py` (new) uses a local bare repo, tagged, as the
    remote, and a small schema written in the test.
  - `tests/unittests/test_server.py` (new) uses `TestClient` without the lifespan, sets
    `api.state.runner` to a `Runner` with `FakeLlm` and `InMemorySessionService`, and
    replaces the discovery and JWKS fetch with keys generated in the test.
  - `tests/unittests/test_governance_plugin.py` gains tests for the sealed hash and the
    `deployed_sinks` exclusion. Those use the `governed_repo` fixture's
    `edit_yaml('allowlists/services.yaml', deployed_sinks=[...])`, never the live file.

**Docs (live):**

- `README.md` (R23): five files, row 5, step 7 "Deploy the agent", and the protected-paths
  paragraph.
- `ARCHITECTURE.md`: the GOV-005 and EVID-001 rows name the sealed hash and the server's
  `DatabaseSessionService`.
- `docs/bootstrapper_tech_debt_tracker.md` (R24): four rows:
  - no ECR push role;
  - no persistent writable storage;
  - no Docker verify sandbox on Fargate;
  - TLS to RDS not verified (concern 1).
- `docs/contract-requests/template.md` (R21), and
  `docs/contract-requests/202612061123TM-otlp-http-port.md` (R22).

**Proposal `proposals/202612061123TM/`** (R19, R20). Each file is the full new version at its
own path:

- `docs/bootstrap-implementation/agent_deployment.md`;
- `.claude/settings.json`, which adds `Edit(/docs/bootstrap-implementation/agent_deployment.md)`
  and a `denyWrite` entry `./docs/bootstrap-implementation/agent_deployment.md`;
- `AGENTS.md`, `.githooks/check_branch.sh`, `.github/CODEOWNERS` and
  `.github/workflows/governance.yml` (line 61), each adding the file to its protected list;
- `governance/allowlists/services.yaml`, adding `deployed_sinks`: the ADOT sidecar
  `http://localhost:4318`, the `postgres_rw` session store, and CloudWatch Logs through
  awslogs.

The proposal holds no Python.

## Order of work

Each step is one commit, with `Governance: 9c99874…` and `Plan: 202612061123TM` trailers.

- [x] 1. Write this plan to `docs/execution-plans/plan/active/202612061123TM-agent-deployment.md`
      and commit it.
- [x] 2. `test_settings.py` derives `PROTECTED` from AGENTS.md. This is a test-only commit;
      the reason is one source for the protected list, so it passes before and after the
      proposal.
- [x] 3. Dependencies: the requirements files and the lock. Install with
      `.venv/bin/pip install --cert /etc/ssl/cert.pem -r requirements-dev.lock`. If that
      fails too, it goes in the owner batch. Tests that need `fqdn` use
      `pytest.importorskip('fqdn')`, and asyncpg is imported only at runtime, so every test
      passes either way.
- [x] 4. The sealed hash in `governance_hash`, with tests.
- [x] 5. The `deployed_sinks` exclusion, with a test.
- [x] 6. `app/server.py`, with `test_server.py`. The tests cover:
      - health without a token;
      - 401 for no token, a bad signature, the wrong issuer, an expired token, no `sub`,
        and the wrong audience with no scope;
      - accepted through either `aud` or `scope`;
      - `user_id` set to `sub`;
      - another user's session returns 404;
      - the token and the database URL never appear in span attributes or session state;
      - `database_url` quoting, and a missing variable failing startup;
      - the OTLP endpoints at 4318.
- [x] 7. The pin, `package_agent.py`, `.gitignore` and `test_package_agent.py`. The tests
      cover:
      - a commit mismatch, a sha256 mismatch and a missing hostname checker, each refused;
      - every schema error listed;
      - a format error caught;
      - the tag format;
      - a dirty tree refused;
      - a `health_check` other than `/healthz` refused;
      - conftest skipped when it isn't on `PATH`.
- [x] 8. `Dockerfile` and `deploy/manifest.yaml`.
- [x] 9. Docs: README, ARCHITECTURE, the tracker rows, and the contract-request template
      and first request.
- [x] 10. The proposal folder.
- [x] 11. Ruff, mypy, vulture, and the unit and governance tests, through the verifier.
      Then `scripts/check_chain.py origin/main HEAD`, `/adk-review`, `/simplify` and
      `/code-review low`. Commit the fixes.
- [x] 12. Write `## Next session` in this plan (the proposal changes `governance/`), fill in
      Proof, move the plan to `completed/`, and commit.
- [x] 13. Review fixes for PR #20 (Tomm-92), each as an xfail test commit and then a fix
      commit:
      - [x] limit `Message.text` to 10,000 characters (COST-001), and add a tracker row for
        a budget per caller;
      - [x] apply the 60-second refresh limit while the issuer is unreachable;
      - [x] give the image tag a fixed 12-character hash.
- [x] 14. Run the checks through the verifier and `scripts/check_chain.py origin/main..HEAD`,
      then move the plan back to `completed/`.

## Risks

- **arm64 wheels:** the Docker build may hit an sdist with no arm64 wheel for Python 3.14.
  It would show in the owner's build log. asyncpg has one; grpcio and the other compiled
  dependencies must be checked in that run.
- **joserfc API drift:** each call is verified in `.venv` before use.
- **Two OTLP-related failures:**
  - if ADOT's HTTP receiver changes, the image's 4318 endpoints break, and contract
    request 22 tracks that;
  - the generic `OTEL_EXPORTER_OTLP_ENDPOINT` still points at 4317. Nothing reads it,
    because the server builds no logs exporter, and a test asserts that.
- **Hash timing:** a build from a commit before the proposal is applied seals the old
  governance hash, so the owner batch runs only after the apply.
- **The ECR push:** it fails until `agents/dice-prime` exists, so owner action 3a comes
  before the push (see Owner actions).
- **The placeholder issuer** passes the schema. If it reaches a deployed manifest, every
  request gets 401 and nothing else breaks. The infra PR must replace it.
- **`test_settings.py` parsing AGENTS.md:** a format change to AGENTS.md's list breaks both
  that test and `test_hooks.py` together, which is visible.

## Proof

Run in this session on 2026-12-06, at the commit before the plan moved to `completed/`:

```text
$ .venv/bin/ruff check --config ruff.toml .            All checks passed!
$ .venv/bin/ruff format --check --config ruff.toml .   35 files already formatted
$ .venv/bin/vulture app tests scripts --min-confidence 80   (no output, exit 0)
$ .venv/bin/mypy                                       Success: no issues found in 35 source files
$ .venv/bin/pytest -q                                  582 passed, 1 deselected in 63.02s
$ .venv/bin/python scripts/check_chain.py origin/main..HEAD   (no output, exit 0)
```

**After the proposal is applied.** This was simulated on a copy of HEAD (`git archive HEAD`,
then `cp -R proposals/202612061123TM/. .`, then a fresh commit), with this venv:
`585 passed, 1 deselected`. The three extra cases are the new protection tests for
`agent_deployment.md`: its deny rule, its sandbox entry, and the `governance/` branch check.

**The manifest against the real schema.** `deploy/manifest.yaml`, with an `image_tag`, was
checked by `validate()` against `schemas/agent-manifest.schema.json` read from commit
`fee9687` of the owner's local clone. The result was `[]`. This was a local sanity check
only. The build fetches the tag over SSH, and refuses a commit or sha256 that doesn't match.

**Reviews:**

- `/adk-review` found 1 issue, fixed in `e6d366e`.
- `/simplify` found 6 issues to fix, applied in `11169d7` and `dfcf51a`. The skipped
  findings are under Decisions.
- `/code-review low` found 0 important issues and 1 nit, fixed in `e27554a`.

**The owner batch (Owner actions 2)** was run by the owner on 2026-12-06, at `5da6796`, after
the apply commit. Its output is pasted in the next session:

- **SSH fetch, schema check and conftest:** passed. `package_agent.py acme` fetched the
  contract and wrote `build/dice-prime.yaml`. It reached the build, so `validate()` returned no
  problems and conftest didn't refuse the manifest. The `grep` hid the script's skip line, but
  conftest is installed at `/opt/homebrew/bin/conftest`, so it ran.
- **Build:** `agents/dice-prime:2026.12.06-5da6796` (manifest list
  `sha256:615c3b0398aa803568c33af252626c6503d9916ab5a2eaffbcf8c95dcd0f3153`). It took 21.5s.
  `pip install` resolved every dependency on linux/arm64 under Python 3.14, so the arm64-wheel
  risk didn't occur. The image seals governance hash
  `29e9c7d80e2ca597f60079b43bc1dfab14097dc8`.
- **Manifest:** `build/dice-prime.yaml` carries `image_tag: 2026.12.06-5da6796` and the
  placeholder `OIDC_ISSUER` (`.../REPLACE-ME`), which the infra PR replaces.
- **trivy 0.77.0**, `--severity CRITICAL --exit-code 1`: it found 0 vulnerabilities in debian
  13.8 (87 packages) and in every Python package, and the command exited 0.
- **Base image digest** (concern 3), `python:3.14.10-slim`:
  - index `sha256:f57c4c23b985d95deea5bc5249e2f9c8a512b4cc9d5d3fd31900cbd2f5f0a604`;
  - linux/arm64/v8 `sha256:4106fd2b23bc61f5822ee27318c96fd6f1c0696c79ef0f5e2bcc9034bf159e59`.

  The follow-up plan pins the index digest in the `Dockerfile`.

**Not yet proven: the ECR push** (Owner actions 3.2). There is no shared-services account yet,
so there is no ECR repository to push to. The owner chose to defer it on 2026-12-06. All of
Owner actions 3 waits for that account, and nothing in this repo depends on it.

**Review fixes (2026-12-12).** `checks_on_stop.sh` (the CI command) exited 0 with no
findings, `scripts/check_chain.py origin/main..HEAD` exited 0, and the scripted
`scripts.local_session` run rolled and checked a prime.

## Decisions

- **The spec's concerns.** The owner accepted the spec without ruling on them, so the
  recommendations apply:
  - concern 1: `ssl='require'`, with tracker row 4;
  - concern 3: the owner batch prints the base image's digest, and a follow-up plan pins
    it;
  - concern 5: trivy `0.77.0` (container image) and conftest `0.71.1`, the versions current
    on 2026-12-06.
- **`joserfc` instead of Authlib** (spec D4).
- **`project_governance.md` is unchanged.** It's a record of the build, as plan
  202612042227TW also decided.
- **Owner order:** the push is split from the build, because ECR refuses a push to a
  repository that doesn't exist yet.
- **Building:** the session installed the new pins into `.venv` with
  `pip --use-deprecated=legacy-certs --cert /etc/ssl/cert.pem`. pip's default truststore
  verification fails behind the sandbox proxy. The sandbox wasn't changed.
- **Building:** `types-jsonschema==4.26.0.20261006` was added as a dev dependency, so mypy
  can check `scripts/package_agent.py` (DEP-001, for the owner's review).
- **Building:** `check_chain.py` takes one rev-list range, so it ran as
  `scripts/check_chain.py origin/main..HEAD`. The brief's `origin/main HEAD` reads the plan
  at `origin/main` and fails.
- **From /adk-review:** the proposed AGENTS.md layout tree now names `app/server.py`,
  `deploy/`, `Dockerfile` and `docs/contract-requests/`.
- **From /simplify, applied:**
  - **Key refreshes are rate-limited** to once every 60 seconds (`REFRESH_SECONDS`). This
    refines spec R14's "refetch once on an unknown `kid`": without the limit, any caller
    with a well-formed token could make every request fetch from the issuer twice.
    `test_unknown_kid_refetches_the_keys_at_most_once_a_minute` replaces the old test.
  - **Telemetry uses ADK's built-in setup.** The lifespan drops the generic
    `OTEL_EXPORTER_OTLP_ENDPOINT`, then calls ADK's `maybe_set_otel_providers`, instead of
    building its own providers. The workaround is one line, removed when the contract
    request lands, and a test covers it.
  - `_key_set` takes the app state, and the audience check is flat.
  - `image_tag` uses `_run`.
  - The 401 cases use `pytest.param` IDs.
- **From /simplify, skipped:**
  - **A shared `httpx.AsyncClient`:** it only matters on refreshes, which are now
    rate-limited.
  - **A runtime-only lock:** the dev lock is the only source of runtime pins.
  - **Naming only the tool-target keys in `services.yaml`:** it would also stop
    `telemetry_exporters` being targets, which changes TOOL-001 behaviour beyond this spec.
  - **A test in place of the script's `/healthz` check:** spec R6 requires the refusal.
  - **Calling `governance_hash` from the script:** the script runs as a file, so `app` isn't
    importable.
  - **A shared parser and git helper for `tests/governance/`:** it would need a
    `conftest.py` outside this plan's scope, and the helper continues an existing pattern.

- **Review fixes (PR #20, Tomm-92).** The plan was reopened from `completed/` for them.
  They all fall inside this plan's scope, and GOV-007 keeps one plan per branch:
  - **Message size (COST-001).** `Message.text` is limited to 10,000 characters, so a
    session's first call, which the budget never refuses, has a bounded input. The limit is
    an assumption: the dice agent needs far less, and the owner can change it. A budget per
    caller (`sub`) would also close the loophole where every new session gets a fresh
    budget. It needs a shared store, so it goes in the bootstrapper tracker. The spec's
    "the runtime budget is unchanged" didn't consider this path.
  - **Refresh limit during an outage.** `fetched_at` starts at `-inf` and applies even when
    no keys are cached, so an unreachable issuer gets at most one fetch a minute. Requests
    in between get a 503.
  - **Image tag.** `--abbrev=12` fixes the hash length, so one commit always gives one tag.
    This changes the tag format that `test_image_tag_is_the_utc_commit_date_and_short_commit`
    checks.

## Owner actions

1. **Apply the proposal:**

   ```bash
   cp -R proposals/202612061123TM/. . && rm -rf proposals/202612061123TM
   git add -A && git commit -m "Apply proposal 202612061123TM" \
     -m "Governance: $(git rev-parse HEAD:governance)
   Plan: 202612061123TM"
   ```

   Then start a new session, which the governance hash change requires, and rerun the
   checks.
2. **Owner batch: fetch the schema, build and scan.** Run it in your terminal, from a clean
   tree on this branch:

   ```bash
   .venv/bin/pip install -r requirements-dev.lock     # only if step 3 couldn't install
   brew install conftest                              # optional; 0.71.1
   eval "$(.venv/bin/python scripts/package_agent.py acme | grep -E '^(IMAGE|TAG)=')"   # fetch, validate, build
   cat build/dice-prime.yaml                          # the validated manifest
   docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.77.0 \
     image --exit-code 1 --severity CRITICAL "agents/$IMAGE:$TAG"
   docker buildx imagetools inspect python:3.14.10-slim   # record the digest
   ```
3. **The infra PR, in order:**
   1. Add `dice-prime` to `agent_images` in `shared-services/main.tf`, and apply
      shared-services.
   2. Push:

      ```bash
      aws sso login --sso-session yourco && export AWS_PROFILE=shared
      REG=$(aws sts get-caller-identity --query Account --output text).dkr.ecr.eu-west-2.amazonaws.com
      aws ecr get-login-password | docker login --username AWS --password-stdin $REG
      docker tag agents/dice-prime:$TAG $REG/agents/dice-prime:$TAG && docker push $REG/agents/dice-prime:$TAG
      ```

   3. Add `build/dice-prime.yaml` as `clients/acme/agents/dice-prime.yaml`, with the real
      `OIDC_ISSUER` and its host in `egress`.

## Next session

**Where the work stands.** Every step of this plan is done and committed on
`governance/agent-deployment`, and the plan is in `completed/`. Nothing is pushed.
`proposals/202612061123TM/` waits for the owner. It changes `governance/` (the new
`deployed_sinks` key), so applying it changes the governance hash, and this session can't
continue after that (GOV-006).

**What the owner applies:** `proposals/202612061123TM/`, which holds:

- `docs/bootstrap-implementation/agent_deployment.md`;
- `.claude/settings.json`;
- `AGENTS.md`;
- `.githooks/check_branch.sh`;
- `.github/CODEOWNERS`;
- `.github/workflows/governance.yml`;
- `governance/allowlists/services.yaml`.

Use the commands in Owner actions 1.

**The next session's first steps:**

1. Start a new session at the repo root, on `governance/agent-deployment`, after the apply
   commit.
2. Run the checks (the `verifier` subagent, or `.claude/hooks/checks_on_stop.sh`), and
   expect 585 passed.
3. Confirm the session refuses an edit to
   `docs/bootstrap-implementation/agent_deployment.md`.
4. When the owner has run Owner actions 2, record the build, conftest and trivy output in
   this plan's Proof. Plan files can always be edited. If any check fails, start a fix plan
   on a new `fix/<slug>` branch.
