# Intent 202612051741TM: release-to-infra

Author: Claude Code, for ThomasMarsh
Status: draft
Accepted by: <owner>, <YYYY-MM-DD>

<!-- Copy to docs/execution-plans/intent/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts the spec. -->

## Problem

Agents built from this repo are meant to run on `agentic_infra`: ECS Fargate (arm64) in one
AWS account per client. That platform takes two inputs: an image in the shared-services ECR
at `agents/<image>:<immutable tag>`, and a manifest that passes infra's
`schemas/agent-manifest.schema.json` and `policy/agent.rego`. This repo produces neither,
and the agent couldn't run there as it is:

- `app/governance.py` proves governance is committed with `git rev-parse HEAD:governance`.
  An image has no `.git`, so the agent would refuse to start (GOV-005).
- Nothing serves the agent over HTTP. It only runs through `scripts/local_session.py` and
  `adk web`.
- Fargate tasks have a read-only root filesystem with a writable `/tmp`. A sqlite session
  log there is lost on every restart, which breaks EVID-001.
- In AWS, traces and metrics go to X-Ray and Amazon Managed Prometheus through an ADOT
  sidecar. Neither is in `governance/allowlists/services.yaml` (DATA-001), and ADK records
  prompts in spans by default.
- ADK's API server has no authentication and takes `user_id` from the request, so anyone who
  can reach the URL could spend tokens and read any user's sessions.
- The two repos are separate. This repo can't assume it holds a current copy of infra's
  manifest schema.

This hurts every team that builds an agent from this repo: the last step to a governed
deployment is left to each of them, and done differently each time.

## Proposed outcome

From a clean commit, the owner runs one command that produces:

- a linux/arm64 image containing only committed code and governance, which starts only if
  its governance matches the hash sealed in at build time
- `dist/<name>.yaml`, a manifest checked against a pinned, hash-verified version of infra's
  schema, fetched at release time

Once deployed, the agent:

- serves ADK's API on port 8080, with `/health` as the only open route
- accepts only requests with a valid OIDC bearer token from the configured issuer, works for
  people and for other systems, and acts only for the user the token names
- keeps sessions in a Postgres database in the client's account
- sends telemetry only to allowlisted services, with prompt capture off

The owner pushes the image, and opens the infra pull request with the manifest. Agents
never push.

## Affected users and systems

- **Product agent runtime:** `app/governance.py` and a new `app/serve.py`.
- **Release tooling:** a new `scripts/release.py`, `Dockerfile` and `deploy/deployment.yaml`.
- **Governance, by proposal:** `governance/allowlists/services.yaml`, and new planned
  controls for GOV-005 and DATA-001 in `governance/rules.yaml`.
- **Dependencies (DEP-001):** a Postgres driver, a JWT library and a JSON Schema validator.
- **Docs:** `README.md`, `ARCHITECTURE.md`, `docs/records/security.md` and the
  bootstrapper tech-debt tracker.
- **agentic_infra, in separate pull requests:** ECR source repositories, a Postgres session
  store and a `postgres_rw` capability, an optional Cognito user pool per client, and a
  versioned manifest contract that requires OIDC settings.
- **Callers of a deployed agent:** client web apps and client systems, which now need a
  token.

## Constraints

- GOV-002: protected paths change only through `proposals/202612051741TM/`, and agents never
  push. GOV-007: one branch, `governance/release-to-infra`, for this plan only.
- GOV-005 must still fail closed. No mode may skip the governance check.
- EVID-001: sessions must survive task restarts, and be kept for `retention_days` (30).
- DATA-001: data goes only to allowlisted services, and prompt capture in spans is off for
  any non-local backend.
- DEP-001: each new dependency needs the owner's approval and a pin in the lockfile.
- COST-001: no paid-model calls while building this. Docker checks go to the owner batch,
  because the session sandbox blocks Docker.
- SEC-001, SEC-002: no `.env`, secret or uncommitted file may get into the image. The
  Anthropic API key comes from Secrets Manager at runtime.
- The model is reached through the Anthropic API (`AnthropicLlm`), the owner's choice for
  now. infra is built around Bedrock, which is a later intent.
- The tooling must not depend on the agent: it packages whatever tree `app/` holds.

## Open questions

1. **How do the deployed telemetry, session store and OIDC issuers go into
   `services.yaml` without becoming tool targets?** `GovernancePlugin` merges every list
   into the tool-target allowlist. Recommendation: a new key, `deployment_services`, which
   the plugin doesn't merge, plus a test that it stays out of the target set.
2. **Should there be an unauthenticated mode for local use?** Recommendation: no. Local
   runs keep using `scripts/local_session.py` and `adk web`, which don't go through
   `app/serve.py`, so the served API never runs without authentication.
3. **Where do client-specific settings live** (client, sizing, data classification, OIDC
   issuer and audience, session store, the contract pin)? Recommendation: one committed
   `deploy/deployment.yaml`, reviewed in pull requests. It isn't a protected path, because
   infra's CI checks the same values against `client.yaml`.
4. **Is per-caller rate limiting in scope?** COST-001 limits tokens per session, not the
   number of sessions. Recommendation: out of scope here. Add a row to the bootstrapper
   tracker for an AWS WAF rate rule on the client ALB.
5. **How is the audience checked for Cognito?** Cognito access tokens, including the
   client-credentials tokens that machine callers get, have no `aud` claim. The audience
   is the resource server, which appears in `scope` as `<identifier>/invoke`. infra's
   optional pool sets `OIDC_AUDIENCE` to that identifier (`agents`). Recommendation: accept
   a token when `aud` contains `OIDC_AUDIENCE`, or, only when the token has no `aud`, when
   `scope` contains `<OIDC_AUDIENCE>/invoke`. Test both forms, and test that a token with
   the wrong `aud` is rejected even if the scope matches.
6. **Does personal data going to Anthropic's API need sign-off?** Clients approved for
   `personal` data would have prompts processed outside AWS. Recommendation: record it in
   `docs/records/security.md` for the owner's data-processing sign-off before the first
   personal-data client goes live.
