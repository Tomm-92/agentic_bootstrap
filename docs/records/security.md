# Security: operational readiness review

The owner signs this checklist off before each release (DATA-001). Phase A05 adds the
sandbox and output items.

**Signed off by:** not yet signed. **Date:** not yet signed.

## Data handling and retention

- [ ] `retention_days` in `governance/thresholds.yaml` is 30. Nothing expires evidence
      automatically, so the owner has decided how this is met for `.sessions/`, the stack's
      Docker volumes, CI artifacts and coding-agent transcripts.
- [ ] Session logs live at `.sessions/sessions.db` (`scripts/local_session.py`) and
      `app/.adk/session.db` (`adk web`). Git ignores both because they hold prompts.
- [ ] A deployed agent keeps sessions in Postgres in the client's account. Nothing in this
      repo deletes or expires them, and the served API has no deletion route. The owner
      has decided how `retention_days` is met there.

## Redaction

- [ ] Session logs hold prompts and tool results unredacted. The owner accepts this, or
      has added redaction.
- [ ] ADK records prompts and responses in its spans by default, so traces in Tempo hold
      them. `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` turns this off. The owner has
      decided this deliberately, and has turned it off for any backend outside this machine.
      A deployed agent has it off: the Dockerfile sets it, and `app/serve.py` refuses to
      start unless it's `false`.
- [ ] No secret reaches a session or trace. Gitleaks scans commits, and phase A02 adds
      output scanning.

## Approved services

- [ ] `governance/allowlists/services.yaml` lists every service that receives data.
      Today that's `api.anthropic.com` and the local stack.
- [ ] `tests/governance/test_observability.py` passes, so collector exporters match it.
- [ ] Its `deployment_services` key lists what a deployed agent sends data to: the ADOT
      sidecar on `localhost:4318`, X-Ray, Amazon Managed Prometheus, CloudWatch Logs, RDS
      and the OIDC issuers. No tool may target them. This repo can't prove where the
      sidecar forwards data, because its exporters are set in `agentic_infra`. Infra's
      manifest contract fixes them, and refuses ECS Exec into a task.

## Deployed agents

- [ ] **Trust boundary.** Only `/health` is open. Every other request needs an RS256 OIDC
      token from `OIDC_ISSUER`, with the right `iss`, `exp`, `nbf`, and `aud` (or, with no
      `aud`, the `<OIDC_AUDIENCE>/invoke` scope). The token's `sub` is the user, and a
      request naming another user gets 403. Only the run routes and creating, listing and
      reading the caller's own sessions are served. `ARCHITECTURE.md` lists them.
- [ ] **The token stays out of evidence.** It never appears in a log line, span or
      session event (`tests/unittests/test_serve.py`).
- [ ] **Credentials at runtime.** `ANTHROPIC_API_KEY` and `SESSION_STORE_URL`, which holds
      the Postgres password, come from Secrets Manager through the ECS task definition's
      `secrets`. The image holds no credential. Startup errors name a variable, never its
      value (SEC-002).
- [ ] **TLS to the session store.** `SESSION_STORE_URL` must set `ssl=require`, `verify-ca`
      or `verify-full`. `require` encrypts without checking the server's certificate. The
      owner accepts that, or has infra use `verify-full` (see the tech-debt tracker).
- [ ] **Personal data.** A client approved for `personal` data has its prompts processed by
      the Anthropic API, outside AWS. The owner signs off this data processing before the
      first personal-data client goes live. **Signed off by:** not yet signed.

## Model-provider outage

- [ ] During an outage, the model call fails, `on_model_error_callback` marks the span
      `failure.source: model`, and the session ends with the error. There is no fallback
      model, because one could fall outside `allowlists/models.yaml` (MODEL-001).
      The owner accepts this behaviour.

## Rate limits and cost caps

- [ ] `session_token_budget` is 200000 tokens per session, enforced by the governance layer.
      Nothing limits the number of sessions. A deployed agent has no per-caller rate limit
      either; the tech-debt tracker proposes an AWS WAF rate rule on the client's ALB.
- [ ] The Console workspace behind the API key has a spend limit.
- [ ] The `SessionTokenSpike` alert in `observability/alerts.yaml` is being watched.

## Incident response

1. Stop the agent: revoke the API key, or make `governance/` dirty so it refuses to start.
   For a deployed agent, scale its ECS service to zero, or disable its app clients at the
   OIDC issuer.
2. Keep the evidence: copy `.sessions/` and `app/.adk/session.db`, and export the traces.
   For a deployed agent, snapshot the client's session database and export from X-Ray.
3. Attribute the failure with `failure.source` on the session's spans.
4. Rotate any credential that may have been exposed.
5. Record what happened, and draft any rule change under `proposals/`.
