# Agent deployment instructions

These instructions package the product agent for
[agentic_infra](https://github.com/TMarshFSR/agentic_infra), which runs agents on ECS Fargate
in each client's AWS account. They follow
the `/agent-builder` build, which built the agent and its controls to
`docs/bootstrap-implementation/agent_governance.md`.
The run produces two things:

1. **A container image** of the agent, for agentic_infra's `agent-service` module.
2. **An agent manifest**, for `clients/<client>/agents/<name>.yaml` in agentic_infra, that
   passes the schema and policy at a pinned contract tag.

Agents can't edit this file (GOV-002). The run never edits, branches or pushes agentic_infra.
It never pushes an image or this repo.

## Purpose and prerequisites

The user does these before the run, because the coding agent must not:

- [ ] The `/agent-builder` build and its "After the run" are done, so the agent works
      locally.
- [ ] Docker with `buildx` is reachable from the user's terminal. The session sandbox
      blocks Docker, and the run never asks to loosen it: the Docker socket gives host
      access.
- [ ] The user's SSH key can read agentic_infra. The sandbox doesn't give the session the
      key, so the session can't fetch the contract either.
- [ ] An AWS CLI profile reaches the shared-services account, for the push.
- [ ] Optional: `conftest` is installed, so the build also runs the contract's
      `policy/agent.rego`.

**The owner batch** is the list of commands the session can't run: the contract fetch, the
build, the scan and the push. The run ends by giving it as one ordered block.

## What already exists

Plan 202612061123TM built these, and they serve every agent. Reuse them. Don't rewrite them.

| Path | What it does |
| --- | --- |
| `deploy/infra-contract.yaml` | The contract pin: the agentic_infra repo, an `agent-manifest-vX.Y.Z` tag, its commit and the schema's sha256. It's the only place they're named. |
| `scripts/package_agent.py <client>` | Refuses a working tree with uncommitted changes, then fetches the pinned tag over SSH. It refuses a moved tag, a schema with another hash, or a validator without a hostname check. It validates the manifest with the schema's own validator class, format checks included, and runs `conftest` when it's installed. Then it writes `build/<name>.yaml` and builds the linux/arm64 image from `git archive HEAD`. It never pushes. |
| `Dockerfile` | Installs the locked runtime dependencies and copies only `app/` and `governance/`. It seals the governance hash into `governance.sha` (GOV-005), runs as a non-root user, and writes only to `/tmp`. |
| `app/server.py` | `GET /healthz`, which needs no auth, and `POST /sessions` and `POST /sessions/{id}/messages`, which need an OIDC bearer token. The token's `sub` is the only user id. Sessions go to Postgres from the `PG*` variables, over TLS. Traces and metrics go to the sidecar over OTLP/HTTP. |
| `deploy/manifest.yaml` | The agent's manifest, without `image_tag`. The build adds it. |
| `docs/contract-requests/template.md` | The form for asking agentic_infra for more. |

The contract the image meets, as `agent-service` sets it at the pinned tag:

- the image is built for linux/arm64;
- the root filesystem is read-only, with an ephemeral `/tmp`;
- it serves the manifest's `port`, with an ALB health check that expects 200 at
  `health_check` without a token;
- the manifest's `env` carries `OIDC_ISSUER` and `OIDC_AUDIENCE`;
- with `postgres_rw`, the module injects `PGHOST`, `PGPORT` and `PGDATABASE`, plus
  `PGUSER` and `PGPASSWORD` from the RDS-managed secret;
- each entry in `secrets` arrives as an upper-cased environment variable;
- the ADOT sidecar listens on `localhost`.

Check each one again against the pinned tag before relying on it. A new tag can change any
of them.

## How to run this file

Run it as one change under the normal development process in `README.md`: an intent, a
spec and a plan, on a `feature/<slug>` branch. A change to a protected path makes it a
`governance/` branch. At the repo root, say:

> *"Run docs/bootstrap-implementation/agent_deployment.md."*

1. **Read the pinned contract.** The session can't fetch it, so it asks the user to run the
   fetch below and give it the clone's path. It reads the schema,
   `policy/agent.rego`, `modules/agent-service` and the client's `client.yaml` from that
   clone, and checks the commit and the sha256 against `deploy/infra-contract.yaml` first.

   ```bash
   git clone --depth 1 --branch <tag> <repo> "$TMPDIR/agentic_infra-<tag>"
   ```

2. **Ask the design questions** below, one at a time.
3. **Run the refusal checks** below. If any one fails, stop and follow "When the contract
   isn't enough".
4. **Write the intent, the spec and the plan,** and stop for the owner after each one. Then
   change only what the answers need: usually `deploy/manifest.yaml` alone.
5. **Hand over the owner batch** at the end of this file.

## Rules for the run

- **Never work around the schema.** No env var that stands in for a capability, no `egress`
  entry that reaches an AWS service, and no field the schema doesn't declare. Terraform
  drops an undeclared field silently, so a workaround can pass every check and deploy
  without the thing it asked for.
- **The contract comes from the pinned tag only.** Never from `main`, a branch, or a local
  copy whose commit and sha256 haven't been checked.
- **No secret in `env`, the image or the repo** (SEC-001, SEC-002). Credentials go in
  `secrets`, and agent-service injects them from Secrets Manager.
- **Data goes only to allowlisted services** (DATA-001). The deployed sinks are listed under
  `deployed_sinks` in `governance/allowlists/services.yaml`. A new sink needs a governance
  proposal.
- **New dependencies need the owner's approval and a lockfile pin** (DEP-001).

## Design questions

Ask each one alone. For each, say what it controls and recommend an answer. Record an unknown
answer as an open question. Never guess.

| Question | Recommendation |
| --- | --- |
| Client | The agentic_infra client the agent serves, as in `clients/<client>/` |
| `name` and `image` | A short kebab-case name for what the agent does. It must match `^[a-z][a-z0-9-]{2,24}$`. |
| `cpu` and `memory` | `256` and `512` for an agent whose work is model calls |
| `scaling` | `{min: 1, max: 2, cpu_target: 60}`. A `personal` or `special_category` agent may not exceed 10 tasks. |
| `data_classification` | The lowest one that's true of the prompts and outputs. It can't exceed the client's. |
| `OIDC_ISSUER` and `OIDC_AUDIENCE` | The client baseline's `oidc_issuer` and `oidc_audience` outputs, usually `agents`. A placeholder is acceptable only if the infra PR replaces it. |
| `egress` | The model provider's host and the issuer's host. Any entry opens HTTPS to the whole internet. |
| `secrets` | `anthropic_api_key`, plus one per external credential the agent's tools use |
| `capabilities` | `postgres_rw` on the client's session database, plus one per data store the tools use |

`port` stays `8080`, and `health_check` stays `/healthz`: `app/server.py` serves only that
path without a token, and the build refuses any other.

## Refusal checks

Stop, and don't build, when any of these is true:

- **A tool in `governance/tools.yaml` has a non-empty `paths`.** The image's root filesystem
  is read-only and `/tmp` doesn't persist, so the agent's output would be lost. There's no
  persistent writable storage yet (`docs/bootstrapper_tech_debt_tracker.md`).
- **A tool has the `confirm` tier.** `app/server.py` has no flow for a user to confirm a
  tool call.
- **The agent runs or scans generated content (SBX-001).** Fargate can't run the Docker
  verification sandbox (`docs/bootstrapper_tech_debt_tracker.md`).
- **The agent needs a service, data store or permission the pinned schema doesn't offer.**

## When the contract isn't enough

1. **Classify the need.** It fits one of these:
   - **`client.yaml`:** the client lacks a data store or setting;
   - **the manifest:** the schema already allows it;
   - **a new capability:** a new `capabilities[].type`;
   - **a new field:** a new manifest property;
   - **module only:** the schema is right, but a module does the wrong thing.
2. **Never work around the schema,** as "Rules for the run" says.
3. **Write a contract change request** from `docs/contract-requests/template.md`, at
   `docs/contract-requests/<plan ID>-<name>.md`.
4. **The owner raises a human-reviewed agentic_infra pull request.** A schema change gets a
   new `agent-manifest-vX.Y.Z` tag: a minor version when existing manifests still pass, a
   major version when they don't. Never move a tag.
5. **Roll out the module before any manifest uses a new field or capability.** Terraform
   silently drops a field the module doesn't declare.
6. **Bump the pin here, in its own plan.** Change `deploy/infra-contract.yaml` (tag, commit
   and sha256) and nothing else. Then rerun the build for each agent.

## After the run

For the user, in this order. The run lists these steps and doesn't attempt them.

1. **Merge this repo's pull request,** if the run changed anything.
2. **Run the build and scan** from a clean tree, in your terminal:

   ```bash
   brew install conftest     # optional
   eval "$(.venv/bin/python scripts/package_agent.py <client> | grep -E '^(IMAGE|TAG)=')"
   docker run --rm -v /var/run/docker.sock:/var/run/docker.sock aquasec/trivy:0.77.0 \
     image --exit-code 1 --severity CRITICAL "agents/$IMAGE:$TAG"
   docker buildx imagetools inspect python:3.14.10-slim   # record the base image's digest
   ```

   `governance/thresholds.yaml` blocks on critical findings. Review the high ones before
   you push.
3. **For a new agent only:** in agentic_infra, add `<image>` to `agent_images` in
   `shared-services/main.tf`, then apply shared-services. A push to a repository that
   doesn't exist fails.
4. **Push** to shared-services ECR. Tags are immutable, so a rebuilt commit can't overwrite
   an image.

   ```bash
   aws sso login --sso-session <session> && export AWS_PROFILE=<shared-services profile>
   REG=$(aws sts get-caller-identity --query Account --output text).dkr.ecr.eu-west-2.amazonaws.com
   aws ecr get-login-password | docker login --username AWS --password-stdin "$REG"
   docker tag "agents/$IMAGE:$TAG" "$REG/agents/$IMAGE:$TAG" && docker push "$REG/agents/$IMAGE:$TAG"
   ```

5. **Open the agentic_infra pull request.** Add `build/<name>.yaml` as
   `clients/<client>/agents/<name>.yaml`, with any placeholder replaced. agentic_infra's CI
   checks it against the same schema and policy, and a human approves the apply.
6. **Set the secrets** named in `secrets` in Secrets Manager, under `<client>/<name>`, before
   the first apply.
