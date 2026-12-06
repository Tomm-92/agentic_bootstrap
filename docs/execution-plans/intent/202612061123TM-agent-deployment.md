# Intent 202612061123TM: agent-deployment

Author: Thomas Marsh (drafted by Claude Code)
Status: draft
Accepted by: <owner>, <YYYY-MM-DD>

<!-- Copy to docs/execution-plans/intent/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts the spec. -->

## Problem

The bootstrap ends at `agent_governance.md`, with an agent that runs only on a developer's
machine. Nothing turns that agent into something agentic_infra
(github.com/TMarshFSR/agentic_infra) can deploy. Every project rebuilds that path by hand, and
the hand-built version breaks in predictable ways:

- **The runtime assumes a git checkout.** `app/governance.py` reads the governance hash with
  `git rev-parse HEAD:governance`. An image has no `.git`, so a deployed agent either fails
  closed at startup or someone weakens GOV-005 to make it start.
- **The runtime assumes a writable disk and SQLite.** Sessions go to `.sessions/sessions.db`.
  agent-service runs the container with a read-only root filesystem, with only `/tmp`
  writable and ephemeral, and offers sessions only in Postgres. Evidence kept in a task's
  `/tmp` is lost on restart, which breaks EVID-001.
- **Nothing authenticates callers.** The client ALB is open to the internet. agentic_infra
  expects every agent to check an OIDC bearer token itself.
- **The manifest contract isn't pinned.** A manifest written against agentic_infra's `main`,
  or a local copy, can pass here and fail infra CI, or pass both against a contract that has
  since moved.
- **No path exists for an agent that needs more than the contract offers.** The likely
  workaround is to bend a field: a secret in `env`, or an `egress` entry to reach an AWS
  service. Terraform silently drops a field the module doesn't declare, so a manifest can
  even pass the schema and deploy without the thing it asked for.

This hurts the owner, who deploys each agent, and every project that starts from this repo.

## Proposed outcome

The bootstrap has a fifth step, `docs/bootstrap-implementation/agent_deployment.md`, after
`agent_governance.md`, listed as row 5 in README's "Getting started" table and protected like
its siblings. Running it gives the owner the two things agentic_infra needs:

1. **A container image of the product agent** that runs on agent-service as it is at the
   pinned tag, with no infra change:
   - built for `linux/arm64`;
   - runs with a read-only root filesystem, writing only to `/tmp`;
   - serves HTTP on the manifest's `port`, with an unauthenticated health check at the
     manifest's `health_check` that answers 200;
   - accepts only requests with a valid OIDC bearer token for `OIDC_ISSUER` and
     `OIDC_AUDIENCE`;
   - keeps sessions in Postgres, from `PGHOST`, `PGPORT` and `PGDATABASE` and the
     `PGUSER` and `PGPASSWORD` secrets, over TLS;
   - sends telemetry over OTLP to `localhost:4317`, the ADOT sidecar;
   - carries the governance hash, sealed in at build time from committed, clean
     `governance/`, so GOV-005 still fails closed and stamps every session event.
2. **An agent manifest** for `clients/<client>/agents/<name>.yaml` in agentic_infra. It
   validates against `schemas/agent-manifest.schema.json` at a pinned
   `agent-manifest-vX.Y.Z` tag, using the schema's own validator class with format checks.
   It also passes that tag's `policy/agent.rego` under conftest, when conftest is installed.

The schema always comes from the agentic_infra GitHub repo at the pinned tag, fetched over
SSH. The tag and the schema's sha256 sit in one committed place in this repo, starting at
`agent-manifest-v1.0.0` (commit `fee9687549a322c1ac5d2f16178ccef911878382`, sha256
`4a2c3c70b790952624a07e82360ca057a182c7c89bb6eec8ee08a6f24ffcf65f`). The build refuses a
schema whose sha256 doesn't match. It never reads `main`, a branch or a local copy.

Every step the session can't run (the SSH fetch, Docker builds, scans and the ECR push) goes
into one owner batch of exact commands for the owner's terminal.

The step also says what to do when an agent needs more than the pinned schema allows:

1. Classify the need. It fits `client.yaml`, the manifest as it is, a new capability, a new
   manifest field, or a module change only.
2. Never work around the schema.
3. Write a contract change request from a template in `docs/contract-requests/`.
4. Raise a human-reviewed agentic_infra PR, tagged `agent-manifest-vX.Y.Z`: a minor version
   when existing manifests still pass, a major version when they don't.
5. Roll out the module before any manifest uses a new field, because Terraform silently drops
   undeclared fields.
6. Bump the pin here, in its own plan.

`docs/bootstrapper_tech_debt_tracker.md` gains three rows for infra gaps every agent hits:

- no ECR push role this repo can use;
- no persistent writable storage;
- no way to run the Docker verify sandbox (SBX-001, A02) on Fargate.

## Affected users and systems

- **The owner:** applies the proposal, runs the owner batch, and opens the agentic_infra PR.
- **The product agent (`app/`):** gains an HTTP entry point with OIDC auth, a Postgres
  session store and a sealed-hash path in the governance layer. Local runs keep working as
  they do today.
- **Protected paths (proposal):** the new instruction file, and every protected-path list
  that must name it: `.claude/settings.json` (deny rule and sandbox), `AGENTS.md`,
  `.githooks/check_branch.sh`, `.github/CODEOWNERS`, `.github/workflows/governance.yml`, and
  `project_governance.md` where it lists them. Possibly `governance/allowlists/services.yaml`
  (open question 3).
- **Unprotected files:** `README.md` (row 5, protected-paths paragraph), the pin, the build and
  validation scripts, the contract-request template, tests, and the tech-debt tracker.
- **Tests:** `tests/governance/test_settings.py` names the protected paths, so it changes
  too, and has to pass both before and after the proposal is applied.
- **agentic_infra:** read only, at the pinned tag. This change doesn't edit, branch or push
  it.

## Constraints

- **GOV-002:** the instruction file and the lists that protect it go through
  `proposals/<ID>/`. Python under `proposals/` fails ruff, because `ruff.toml` exempts only
  `tests/`, so test changes stay in `tests/`, and every live test passes both before and after
  the proposal is applied.
- **GOV-005:** the image never runs without a sealed hash from a clean, committed
  `governance/`.
- **DEP-001:** any new dependency needs the owner's approval and a lockfile pin. This likely
  means a Postgres driver, `fqdn` (without it, jsonschema silently skips the `hostname` check
  on `egress`), and direct pins for packages that are only transitive today, such as Authlib.
- **DATA-001:** sessions, traces and outputs may go only to allowlisted services.
- **SEC-001 and SEC-002:** no secret in the image, the manifest's `env` or the repo.
  `agent.rego` also rejects `env` keys that look like secrets.
- **COST-001:** no paid model calls without asking.
- **Sandbox:** the Claude Code sandbox blocks Docker, and this session's SSH fetch of
  agentic_infra failed with `Permission denied (publickey)`. The sandbox isn't loosened. Those
  steps go in the owner batch.
- **Git:** never push this repo or agentic_infra, and never push images. This branch is
  `governance/agent-deployment`, with one plan.
- **Facts checked against agentic_infra at `fee9687` (tag `agent-manifest-v1.0.0`):** read from
  the owner's local clone with `git show <commit>:<path>`. The schema's sha256 matched the pin.
  Confirmed in `modules/agent-service`: ARM64, `readonlyRootFilesystem`, a `/tmp` volume, the
  port, an ALB health check expecting 200, OIDC values in `env`, PG* env vars and secrets
  through `postgres_rw`, and `OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317`. Also from
  that tag:
  - secrets are injected as upper-cased names from `<client>/<name>`;
  - ECR repos are `agents/<image>`, with immutable tags and scan-on-push, and must be listed in
    `shared-services` `agent_images` before the first push;
  - the agent fetches OIDC signing keys from the issuer, which needs `egress`;
  - RDS requires TLS.

  The spec checks these again against the tag fetched over SSH.

## Open questions

1. **Does this change also run the step once, on the current example agent?** The owner
   actions (build, push, open the infra PR) suggest it does. *Recommendation:* yes. Write the
   step, then follow it for `app/` in this plan, committing the Dockerfile, server entry point
   and manifest. That proves the step end to end. Agent-independent pieces (the pin, the
   fetch-and-validate script, the template) are reusable, and the step tells later projects
   to regenerate only the agent-specific ones.
2. **Which model path does the deployed agent use?** Today it's `AnthropicLlm` against
   `api.anthropic.com`. *Recommendation:* keep it. The manifest declares secret
   `anthropic_api_key` and `egress: [api.anthropic.com, <issuer host>]`, and no model or
   allowlist change is needed. Bedrock (`bedrock_invoke`, no internet) is a later, separate
   change under MODEL-001.
3. **Does DATA-001 need `services.yaml` to name the deployed sinks: the client's Postgres
   and the ADOT sidecar?** *Recommendation:* yes, in this proposal. That changes the
   governance hash, so the plan writes the `## Next session` handover before handing it
   over.
4. **How is the hash sealed, and what does the runtime trust?** *Recommendation:* the build
   refuses a dirty `governance/` and writes `git rev-parse HEAD:governance` into a file in the
   image, next to a copy of `governance/`. With no `.git`, the governance layer reads that
   file and fails closed if it's missing. Recomputing the tree hash at runtime is the
   stronger option. The spec weighs it.
5. **Which Postgres driver and OIDC library?** *Recommendation:* `asyncpg` for ADK's
   SQLAlchemy session service, with TLS required, and Authlib for JWT and JWKS, which is
   already in the lock. Both pinned, and the owner approves them (DEP-001).
6. **Where does the pin live, and is it protected?** *Recommendation:* one small unprotected
   file outside `governance/`, such as `deploy/infra-contract.yaml`, holding the repo, tag,
   commit and sha256. Bumping it is its own plan, as the brief says. Keeping it out of
   `governance/` means a bump doesn't change the governance hash.
7. **Image tag format?** *Recommendation:* `<YYYY.MM.DD>-<short commit>`, as in
   agentic_infra's example, never `latest`. The build refuses a dirty working tree, because
   ECR tags are immutable.
8. **What does the step ask the owner, and with what defaults?** These are the client, agent
   name, cpu and memory, scaling, `data_classification`, and the OIDC issuer and audience.
   *Recommendation:* ask them one at a time with a recommended answer, as
   `agent_governance.md` does, and record unknowns as open questions rather than guess.
