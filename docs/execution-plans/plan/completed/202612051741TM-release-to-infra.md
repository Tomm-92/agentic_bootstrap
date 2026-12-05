---
id: '202612051741TM'
rules: [SCOPE-001, SCOPE-002, GOV-002, GOV-004, GOV-005, GOV-006, GOV-007, DATA-001, EVID-001, DEP-001, SEC-001, SEC-002, COST-001]
scope_paths:
  - app/governance.py
  - app/serve.py
  - scripts/release.py
  - Dockerfile
  - .dockerignore
  - deploy/deployment.yaml
  - .gitignore
  - requirements.txt
  - requirements-dev.txt
  - requirements-dev.lock
  - tests/unittests/test_governance_plugin.py
  - tests/unittests/test_tool_policy.py
  - tests/unittests/test_serve.py
  - tests/unittests/test_release.py
  - README.md
  - ARCHITECTURE.md
  - docs/records/security.md
  - docs/records/governance_activation.md
  - docs/bootstrapper_tech_debt_tracker.md
  - proposals/202612051741TM/*
---

# Plan 202612051741TM: release-to-infra

## Goal

Intent: [202612051741TM-release-to-infra](../../intent/202612051741TM-release-to-infra.md)
Spec: [202612051741TM-release-to-infra](../../spec/202612051741TM-release-to-infra.md)

Build the optional release path to `agentic_infra` the accepted spec describes: one command,
`.venv/bin/python -m scripts.release`, that builds a linux/arm64 image from `git archive HEAD`
with the governance hash sealed in, and writes `dist/<name>.yaml` checked against infra's
pinned, hash-verified manifest schema. The image serves ADK's API through `app/serve.py`
behind OIDC bearer tokens, a route allowlist and per-`sub` session binding, with sessions in
Postgres. Changes to `governance/` go to `proposals/202612051741TM/`, handed over only after
a committed `## Next session` section.

Work happens on `governance/release-to-infra` (GOV-007), under governance
`9c99874943468e8e866131985c3c80a664702b7c`.

## Files that change

- `.venv/` (ignored, not committed): created first, see step 1.
- `requirements.txt`: add `asyncpg` and `PyJWT[crypto]` with ranges (DEP-001).
- `requirements-dev.txt`: add `jsonschema` with a range (DEP-001).
- `requirements-dev.lock`: re-frozen, adding `asyncpg` and `PyJWT` pins. `jsonschema==4.26.0`
  is already pinned as a transitive dependency and stays as is.
- `app/governance.py`: `governance_hash` gains the no-`.git` branch (requirements 13–14):
  rebuild the git tree hash of `governance/` with `hashlib` (`blob <size>\0` per file, tree
  objects with modes, sorted as git sorts) and compare it with the sealed file next to
  `governance/`; raise `GovernanceError` when the seal is missing or differs.
  `GovernancePlugin.services` leaves out the `deployment_services` key (requirement 27).
- `app/serve.py`: new. `build_app()` wraps ADK's `get_fast_api_app` (`web=False`) in an ASGI
  middleware for `/health`, the route allowlist, RS256 token checks with `PyJWKClient`, and
  `sub`/`user_id` binding; refuses to start on missing or wrong env (requirements 16–23).
  `python -m app.serve` runs uvicorn on 8080.
- `scripts/release.py`: new. Clean-tree check, reads `deploy/deployment.yaml`, placeholder and
  `deployment_services` checks, `git archive HEAD` build context plus the seal, `docker buildx
  --platform linux/arm64 --load`, `gh api` schema fetch, SHA-256 check, `jsonschema`
  validation, writes `dist/<name>.yaml`, prints the push command (requirements 3–12).
- `Dockerfile`: new. Base pinned by digest, non-root user, copies `app/`, `governance/`,
  `requirements.txt`, `requirements-dev.lock` (for `-c`) and the seal;
  `PYTHONDONTWRITEBYTECODE=1`, `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false`; runs
  `python -m app.serve`.
- `deploy/deployment.yaml`: new, with template placeholders.
- `.gitignore`: add `dist/`.
- `tests/unittests/test_governance_plugin.py`: sealed-hash tests (match, missing seal, edited
  file, added file, mode change, `.git` present ignores the seal).
- `tests/unittests/test_tool_policy.py`: an entry in `deployment_services` is refused as a
  tool target.
- `tests/unittests/test_serve.py`: new. Test RSA key, stubbed JWKS, SQLite session store;
  covers requirements 17–23: both Cognito audience forms, wrong `aud` with a matching scope,
  `exp`/`nbf` leeway, a foreign `user_id` gets 403, the pinned ADK route list with 404 for
  the rest, the CORS wildcard refusal, env refusals that never echo values, and no token in
  logs, spans or events.
- `tests/unittests/test_release.py`: new. Stubbed `gh` and `docker`; covers requirements 3, 8,
  10 and 11.
- `docs/records/governance_activation.md`: four rows for the new planned controls (step 8).
- `README.md`, `ARCHITECTURE.md`, `docs/records/security.md`,
  `docs/bootstrapper_tech_debt_tracker.md`: requirement 31, and tracker rows for rate
  limiting (WAF), FS-001 output and the SBX-001 sandbox in a deployed agent.
- `proposals/202612051741TM/governance/allowlists/services.yaml` and
  `proposals/202612051741TM/governance/rules.yaml`: requirements 26 and 28.

## Order of work

- [x] **1. Create the `.venv` first.** `python3.14 -m venv .venv && .venv/bin/pip install -r
  requirements-dev.lock`. First, because the spec relies on checking ADK's API and route list
  against `.venv/lib/python3.14/site-packages/google/adk/`, and the edit gate runs
  `.venv/bin/python` on every edit. The sandbox's proxy failed pip's TLS check
  (`OSStatus -26276`), so the owner ran the install.
- [x] **2. Verify ADK against the installed source.** Results under Proof and Decisions.
- [x] **3. Pin the three approved packages** (DEP-001, approved with the spec). Add `asyncpg`
  and `PyJWT[crypto]` to `requirements.txt` and `jsonschema` to `requirements-dev.txt`, each
  with a `>=installed,<next major` range; install; re-lock with
  `.venv/bin/pip freeze > requirements-dev.lock`. Check the lock diff adds only `asyncpg` and
  `PyJWT` (and their own dependencies, if any) and moves no existing pin. Record the
  versions under Decisions.
- [x] **4. Commit this plan with the pins**, with the `Governance:` and
  `Plan: 202612051741TM` trailers.
- [x] **5. Sealed hash and the services split** in `app/governance.py`, with tests. Commit.
  This lands before the proposal, so `deployment_services` is never merged into tool targets.
- [x] **6. `app/serve.py`** and `tests/unittests/test_serve.py`. Commit.
- [x] **7. Release tooling**: `scripts/release.py`, `Dockerfile`, `.dockerignore` (if the
  archive context needs it), `deploy/deployment.yaml`, `.gitignore`, and
  `tests/unittests/test_release.py`. Commit.
- [x] **8. Ledger rows** in `docs/records/governance_activation.md` for the four controls,
  with their `by` text exactly as in the proposal:
  - GOV-005, `sealed governance hash checked against the image's governance/ tree at startup and every run`, `{type: D, at: runtime}`
  - DATA-001, `scripts/release.py refuses deployment endpoints outside deployment_services`, `{type: D, at: release}`
  - DATA-001, `app/serve.py accepts only valid OIDC tokens and serves each caller only their own sessions`, `{type: D, at: runtime}`
  - EVID-001, `app/serve.py accepts only a Postgres session store and serves no session deletion`, `{type: D, at: runtime}`

  Evidence names the unit tests; the owner check names the owner-batch item the session
  can't run (requirement 30). Commit.
- [x] **9. Docs** (requirement 31) and five tracker rows: WAF rate limiting, FS-001 output
  and the SBX-001 sandbox in a deployed agent, `/run_live` not served, and TLS to the
  session store without certificate checks. Commit.
- [x] **10. Checks.** ruff, mypy, vulture, and the unit and governance tests pass (verifier);
  paste the output under Proof.
- [x] **11. Write the `## Next session` section and commit it, before the proposal.**
  Applying the proposal changes the governance hash and blocks this session (GOV-006), so
  the handover goes first: where the work stands, exactly what the owner applies and how,
  and the new session's first steps.
- [x] **12. The governance proposal.** Write
  `proposals/202612051741TM/governance/allowlists/services.yaml` (the current file plus
  `deployment_services` host patterns for the ADOT sidecar, X-Ray, Amazon Managed
  Prometheus, CloudWatch Logs, RDS and Cognito) and
  `proposals/202612051741TM/governance/rules.yaml` (the current file plus the four planned
  controls). Run
  `.venv/bin/python scripts/check_activation.py proposals/202612051741TM/governance/rules.yaml`
  until it reports nothing. Commit, then hand over and stop.
- [x] **13. Next session**, after the owner applies the proposal: as `## Next session` says.
- [x] Move this plan to `completed/`.

## Next session

Written on 2026-12-05, under governance `9c99874943468e8e866131985c3c80a664702b7c`, and
committed before the proposal (GOV-006).

### Where the work stands

Steps 1 to 11 are done and committed on `governance/release-to-infra`. All checks pass
(Proof). Step 12 adds `proposals/202612051741TM/` in the next commit, and this session
stops there. Nothing is pushed.

Built and tested, and none of it is used by local runs: the sealed-hash check in
`app/governance.py`, `app/serve.py`, `scripts/release.py`, the `Dockerfile` and
`deploy/deployment.yaml` (placeholders only). Until the proposal is applied, release
refuses every endpoint, because `deployment_services` doesn't exist yet.

### What the owner applies

`proposals/202612051741TM/` holds two files, each the current file plus additions:

- `governance/allowlists/services.yaml`: a `deployment_services` key with host patterns
  for the ADOT sidecar (`localhost:4318`), X-Ray, Amazon Managed Prometheus, CloudWatch
  Logs, RDS and Cognito.
- `governance/rules.yaml`: four `planned` controls, one each on GOV-005 and EVID-001 and
  two on DATA-001, matching the ledger rows added in step 8. No status changes and no
  other edits.

On `governance/release-to-infra`:

```bash
.venv/bin/python scripts/check_activation.py proposals/202612051741TM/governance/rules.yaml
# Expected, exit 1: "a control was added or removed" for GOV-005, EVID-001 and DATA-001,
# and nothing else. This mode refuses any added control; a missing ledger row would show.
git show HEAD:governance/rules.yaml > "$TMPDIR/base-rules.yaml"
cp -R proposals/202612051741TM/. . && rm -rf proposals/202612051741TM
.venv/bin/python scripts/check_activation.py --since "$TMPDIR/base-rules.yaml"
# Expected: "The proposal passes." This is the check CI runs.
git add -A && git commit -m "Apply proposal 202612051741TM" \
  -m "Governance: $(git rev-parse HEAD:governance)
Plan: 202612051741TM"
```

Then run the owner batch (requirement 30). Docker is blocked in the session sandbox. The
manifest contract isn't tagged yet, so release can't run end to end; build the image
directly, as release would:

```bash
git archive HEAD | docker buildx build --platform linux/arm64 --load \
  --build-arg GOVERNANCE_SHA=$(git rev-parse HEAD:governance) --tag agents/check:local -
docker run --rm --read-only --tmpfs /tmp -p 8080:8080 \
  -e OIDC_ISSUER=https://accounts.google.com -e OIDC_AUDIENCE=agents \
  -e SESSION_STORE_URL='postgresql+asyncpg://u:p@db.invalid/s?ssl=require' agents/check:local
curl -s localhost:8080/health                               # 200, with the governance hash
curl -si localhost:8080/apps/app/users/u/sessions | head -1  # 401
printf 'FROM agents/check:local\nUSER root\nRUN echo "# changed" >> governance/rules.yaml\nUSER agent\n' |
  docker build --tag agents/check:tampered -
docker run --rm --read-only --tmpfs /tmp agents/check:tampered  # refuses: "not the sealed"
```

Any public OIDC issuer works for the smoke run, because startup only reads its discovery
document. If startup fails on the database, point `SESSION_STORE_URL` at a reachable
Postgres with TLS. Where a check passes, write `Confirmed by the owner, <date>: …` in the
two ledger rows whose owner check names it. After the first real deployment, check that
traces reach X-Ray through the sidecar on 4318.

### The new session's first steps

1. Start a new session; the hook reports the new governance hash. Read this plan.
2. Run the checks: `echo '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh`.
   They now read the real `deployment_services` key (`test_observability.py`,
   `test_rules.py`, and every test that copies `governance/`).
3. Confirm the plugin keeps `deployment_services` out of tool targets with the real file:
   `.venv/bin/python -c "from app.agent import app; print(app.plugins[0].services)"`
   lists only `api.anthropic.com` and the local stack.
4. Run `.venv/bin/python -m scripts.release` and confirm it refuses on the template's
   placeholders.
5. Record the results under Proof, tick step 13, move this plan to `completed/`, and
   commit with the new `Governance:` trailer.

## Risks

- **pip blocked by the sandbox.** It was, at steps 1 and 3; the owner ran both installs.
  Any later install needs the owner too.
- **ADK's route list changes on upgrade.** The route test pins the 2.14.0 list (spec
  Concern 3).
- **Re-locking moves other pins.** Step 3 checks the diff; an unrelated move is reverted or
  raised with the owner.
- **Ordering of the services split.** If the proposal applied before step 5,
  `deployment_services` hosts would become tool targets. Step 5 commits first, and its test
  proves the exclusion.
- **Ledger and proposal `by` text drift.** `check_activation.py` refuses a planned control
  with no ledger row, so step 12 catches it.
- **The ADOT sidecar must accept OTLP/HTTP on 4318.** The Dockerfile sends telemetry there
  (see Decisions). If infra's sidecar config enables only the gRPC receiver, no telemetry
  arrives. The owner batch should confirm traces reach X-Ray.
- **Release can't complete end to end** until infra tags the manifest contract (spec Concern
  1). The unit tests and the owner batch are the proof until then.

## Proof

Step 2, from the installed `google-adk==2.14.0` (`fastapi==0.162.2`, `uvicorn==0.54.0`):

- `google.adk.cli.fast_api.get_fast_api_app` takes keyword-only `agents_dir`,
  `session_service_uri`, `session_db_kwargs`, `allow_origins`, `web` (required),
  `use_local_storage`, `artifact_service_uri`, among others.
- `session_db_kwargs` is merged into the database session service's engine kwargs
  (`cli/utils/service_factory.py`).
- `DatabaseSessionService` maps the `postgresql` dialect to the `asyncpg` driver
  (`sessions/database_session_service.py`).
- Routes registered with `web=False`:

  ```text
  GET     /openapi.json, /docs, /docs/oauth2-redirect, /redoc
  GET     /health, /version, /list-apps
  POST    /agent-identity/finalize
  GET     /apps/{app_name}/app-info
  GET     /apps/{app_name}/users/{user_id}/sessions
  POST    /apps/{app_name}/users/{user_id}/sessions
  GET     /apps/{app_name}/users/{user_id}/sessions/{session_id}
  POST    /apps/{app_name}/users/{user_id}/sessions/{session_id}
  DELETE  /apps/{app_name}/users/{user_id}/sessions/{session_id}
  PATCH   /apps/{app_name}/users/{user_id}/sessions/{session_id}
  POST    /apps/{app_name}/users/{user_id}/sessions/{session_id}/rewind
  GET/POST/DELETE .../sessions/{session_id}/artifacts... (7 routes)
  PATCH   /apps/{app_name}/users/{user_id}/memory
  POST    /run, /run_sse
  WS      /run_live (user_id and session_id as query parameters)
  ```

Steps 5 and 6: ruff, ruff format, vulture and mypy clean; `.venv/bin/pytest -q` gave
616 passed, 1 deselected. To show the new tests can fail, `app/serve.py` was broken three
ways from a backup copy, then restored. Using the Cognito scope even when `aud` is present
failed 18 tests. Dropping the path's `user_id` check failed 2. A body replay that never
hands back to the server's `receive` failed the streamed `/run_sse` test.

Step 7: all checks clean; `.venv/bin/pytest -q` gave 635 passed, 1 deselected.
`test_release.py` runs the real `git` against a temporary repo, with stand-in `gh` and
`docker` that record their arguments and the build context. One test unpacks that context,
adds the seal from the build argument, and shows `governance_hash` accepts it: the path
from `git archive` to the image's GOV-005 check holds end to end. Making the endpoint
check always pass failed 4 tests.

Step 10, at `73399df`, with the command CI runs:
`echo '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh` gave
exit code 0 and no output, so ruff, ruff format, vulture, mypy and the unit and governance
tests passed. Auto mode refused the free scripted session
(`.venv/bin/python -m scripts.local_session "Roll a 6-sided die."`, scripted unless
`--real`), so it's listed under Owner actions.
`test_serve.py::test_a_streamed_run_for_the_caller_completes` runs the same agent tree
through ADK's loader with the scripted model.

Step 12: the proposal adds four lines to `rules.yaml` and the `deployment_services` key to
`services.yaml`, and changes nothing else. `check_activation.py` in plain mode reported
only `GOV-005`, `EVID-001` and `DATA-001: a control was added or removed`. `activations()`
found nothing, and every control has exactly `type`, `at`, `by` and `status`. In a scratch
copy with the proposal applied, `GovernancePlugin`'s tool targets were unchanged
(`api.anthropic.com` and the three local exporters). `check_deployment` accepted a Cognito
issuer and an RDS host, and refused `login.evil.example.com` and
`cognito-idp.eu-west-2.amazonaws.com.evil.example.com`.

Step 13, on 2026-12-05, in a new session under governance
`7cb0f7021b5904a2ae77192e1a06a21527454f6c` (proposal applied in `718df9c`):

- The checks hook gave exit code 0 and no output. Run one by one: ruff "All checks
  passed!", ruff format "35 files already formatted", vulture clean, mypy "Success: no
  issues found in 35 source files", pytest "635 passed, 1 deselected".
- `GovernancePlugin`'s tool targets with the real `deployment_services` key:
  `{'api.anthropic.com', 'tempo:4317', 'http://prometheus:9090/api/v1/otlp',
  'http://loki:3100/otlp'}`. No deployment host is a tool target.
- `.venv/bin/python -m scripts.release` exited 1 with
  `release: deploy/deployment.yaml still holds a <placeholder>`.
- The owner reported that the owner batch passed: `/health` returned 200 with the hash, an
  unauthenticated sessions request returned 401, and the tampered image refused to start.
  The two ledger rows that name it now say `Confirmed by the owner, 2026-12-05`.

## Decisions

- `.venv` is created before anything else, because the edit gate runs `.venv/bin/python`
  on every edit and the spec's ADK checks read the installed source. It's ignored and
  outside `scope_paths`: it's an environment, not a change. The plan file was written after
  step 2, rather than at step 4, so the ADK findings are recorded before step 3 waits on the
  owner; it's still committed with the pins.
- Served routes (requirement 20): `GET /health` (answered by the middleware, ahead of ADK's
  own `/health`, so it carries the governance hash), `POST /run`, `POST /run_sse`, and
  `GET`/`POST` on `/apps/{app}/users/{user_id}/sessions` and
  `/apps/{app}/users/{user_id}/sessions/{session_id}`. Everything else gets 404.
- `/run_live` is left out. It's a WebSocket, so browsers can't send an `Authorization`
  header, and it needs its own token handling. The spec's "run routes" is read as `/run`
  and `/run_sse`; adding `/run_live` later is a spec change. The owner confirmed this on
  2026-12-05 and asked for a row in the bootstrapper tracker (step 9): live audio and video
  sessions are unavailable in a deployed agent until a spec picks a WebSocket token scheme
  that keeps the token out of URLs (requirement 23).
- `PATCH` on a session (state update), `/rewind`, the artifact routes and `/memory` are left
  out: the spec allows only creating, listing and reading sessions.
- TLS to Postgres is required in the URL itself: `SESSION_STORE_URL` must carry
  `ssl=require`, `verify-ca` or `verify-full`, or `app/serve.py` refuses to start. This
  replaces the earlier idea of passing `connect_args` through `session_db_kwargs`, which
  would break the SQLite store the tests use. A `postgresql+asyncpg` URL isn't a registered
  ADK scheme, so ADK falls back to `DatabaseSessionService` (`cli/utils/service_factory.py`),
  and a `sqlite+aiosqlite` URL takes the same path, so the tests run the same class.
  `require` encrypts without checking the server's certificate; `verify-full` against RDS
  needs Amazon's RDS CA bundle in the image. Tracker row in step 9.
- `app/serve.py` reads `OIDC_ISSUER`, `OIDC_AUDIENCE`, `SESSION_STORE_URL`,
  `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` and `ALLOW_ORIGINS` (comma-separated) from the
  environment. `allow_origins` can't come from `deploy/deployment.yaml` at runtime, because
  requirement 4 keeps `deploy/` out of the image. Release copies it into the manifest, and
  infra sets the variable. Both release (step 7) and `build_app` refuse a wildcard: `*` in
  an entry, or ADK's `regex:` prefix. `OIDC_ISSUER` must be https.
- `/health` recomputes the governance hash on each call, and returns 503 when governance is
  unusable. Every run would be refused then, so ECS should replace the task. ADK reads
  `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS` in `telemetry/context.py`, and it defaults to on.
- `/run_live` is refused by closing the WebSocket with code 1008 before it's accepted.
- The middleware is a plain ASGI class, so `/run_sse` streams through it. It reads a run's
  body once to check `user_id` and `userId` (ADK's request models accept both), then replays
  it, handing later `receive` calls back to the server so a client disconnect still
  arrives.
- `test_serve.py` stubs `urllib.request.urlopen` for OIDC discovery and
  `PyJWKClient.fetch_data` for the key set. PyJWT 2.15 builds its own `urllib` opener, so
  stubbing `urlopen` doesn't cover it; past `fetch_data`, key selection and every check
  run for real. Tokens with time-based claims are built inside each test: one built at
  collection time expired out of the leeway during the full run.
- **The OTLP port corrects requirement 25.** The spec says `localhost:4317`, which is OTLP's
  gRPC port. ADK 2.14.0 exports only over OTLP/HTTP (`telemetry/setup.py`; no gRPC
  exporter is installed), whose port is 4318. The owner chose `localhost:4318` on
  2026-12-05, over adding a gRPC exporter. The Dockerfile sets
  `OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4318`, and `deployment_services` lists
  `localhost:4318`.
- The seal goes in as a build argument: release pipes `git archive HEAD` straight into
  `docker buildx build -` with `--build-arg GOVERNANCE_SHA=<HEAD:governance>`, and the
  Dockerfile writes it to `/srv/agent/governance.sha`, failing the build if it's empty.
  Nothing is unpacked to disk, so no `.dockerignore` is needed; it's in `scope_paths` but
  isn't created.
- The Dockerfile copies only `app/` and `governance/`. `requirements.txt` and
  `requirements-dev.lock` are bind-mounted for the `pip install` step only, so they aren't
  left in the image. That's narrower than requirement 4's list, not wider.
- The base image is `python:3.14-slim@sha256:f57c4c23…0a604`, the multi-platform index
  digest Docker Hub returned on 2026-12-05. buildx picks the arm64 image from it.
- The manifest's fields are provisional (spec Concern 2): `deploy/deployment.yaml` without
  `contract`, plus `image`, `commit`, `governance_sha` and the contract tag. Infra's schema
  isn't tagged yet. Release validates against whatever the pinned tag holds, and a
  mismatch writes nothing, so the mapping is adjusted once the contract exists.
- Release checks two endpoints against `deployment_services`: the OIDC issuer's host and
  the session store's host, matched case-insensitively with `fnmatchcase`. Without a
  `deployment_services` key every endpoint is refused, so release fails closed until the
  proposal is applied. It also refuses a name outside `[a-z0-9][a-z0-9-]*`, because the
  name becomes a file path and an image repository.
- Release never pushes. The ECR registry isn't in `deploy/deployment.yaml`, so the printed
  push commands keep a `<shared-services ECR>` placeholder for the owner to fill in.
- `scripts/release.py` imports `jsonschema` with `# type: ignore[import-untyped]`: it ships
  no type stubs, and `types-jsonschema` would be a fourth package the owner hasn't
  approved.
- `check_activation.py`'s plain mode can't report nothing for this proposal, as step 12
  first asked: `problems()` refuses any control added to an existing rule, and
  requirement 28 adds four. It reports exactly the three rules that gain one, and no
  missing ledger row. CI's `--since` mode, which checks only activations, passes. The
  handover gives the owner both.
- `test_adk_registers_the_pinned_routes` takes the `telemetry` fixture first. Otherwise
  `get_fast_api_app` installs ADK's own global OTel providers, and the in-memory ones that
  `test_telemetry.py` relies on are never used.
- `jsonschema` is already pinned at 4.26.0 as a transitive dependency; the plan makes it a
  direct, ranged dependency in `requirements-dev.txt` and keeps that pin.
- Step 3 pins: `asyncpg>=0.32,<0.33` (0.x, so a minor release may break; locked 0.32.0),
  `PyJWT[crypto]>=2.15,<3` (locked 2.15.1; `cryptography==50.0.2` was already pinned) and
  `jsonschema>=4.26,<5` (locked 4.26.0). The owner ran the install, because the sandbox
  can't reach PyPI. The re-frozen lock adds exactly the `asyncpg` and `PyJWT` lines, and no
  other pin moved.
- The new DATA-001 release control uses `at: release`; `test_rules.py` checks only the
  control's keys, not the `at` value.
- `deployment_services` holds host patterns matched with `fnmatch`, as the spec's Design
  says.

## Owner actions

- Done: created `.venv`, installed the two new packages, and set
  `core.hooksPath` to `.githooks` (GOV-004).
- Done: applied `proposals/202612051741TM/` in `718df9c`.
- Done: ran the owner batch (requirement 30), 2026-12-05.
- Run the free scripted session auto mode refused:
  `.venv/bin/python -m scripts.local_session "Roll a 6-sided die."`.
- Push and open the pull request. Later, push the image and open the infra pull request with
  `dist/<name>.yaml`.
