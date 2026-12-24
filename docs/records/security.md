# Security: operational readiness review

The owner signs this checklist off before each release (DATA-001).

**Signed off by:** not yet signed. **Date:** not yet signed.

## Data handling and retention

- [ ] `retention_days` in `governance/thresholds.yaml` is 30. Nothing expires evidence
      automatically, so the owner has decided how this is met for `.sessions/`, the stack's
      Docker volumes, CI artifacts and coding-agent transcripts.
- [ ] Session logs live at `.sessions/sessions.db` (`scripts/local_session.py`) and
      `app/.adk/session.db` (`adk web`). Git ignores both because they hold prompts.

## Redaction

- [ ] Session logs hold prompts and tool results unredacted. The owner accepts this, or
      has added redaction.
- [ ] ADK records prompts and responses in its spans by default, so traces in Tempo hold
      them. `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` turns this off. The owner has
      decided this deliberately, and has turned it off for any backend outside this machine.
- [ ] No secret reaches a session or trace. Gitleaks scans commits, and the sandbox's
      `secrets` stage scans each work item. Nothing scans sessions or traces.

## CSV files, reports and intent artifacts

- [ ] CSV files are in `input/`. Reports, `stats.json`, intent artifacts, run records and
      verification results are in `output/`. Git ignores both folders, and nothing expires
      them, so the owner has decided how `retention_days` is met there.
- [ ] Secrets and personal data in a CSV reach the model provider, the session log and the
      traces before any verification stage runs, and stay in `stats.json`. The owner accepts
      this, or keeps such files out of `input/`.
- [ ] CSV content is untrusted input to the executor: column names and top values can carry
      instructions. The executor gets only statistics and at most 5 values per column, each
      cut to 40 characters, and the user confirms each write. A misleading report could
      still pass. The owner accepts this.

## Verification sandbox

- [ ] The isolation evidence exists: `tests/integration/test_sandbox.py` passes with Docker.
      It shows that the container has no network and sees no host variable.
- [ ] Nobody gets interactive access to the sandbox. `scripts/verify.sh` passes no TTY or
      Docker socket, and nothing in `app/` or `scripts/` calls `docker exec`.
      `tests/unittests/test_verify.py` checks both.

## Approved services

- [ ] `governance/allowlists/services.yaml` lists every service that receives data.
      Today that's `api.anthropic.com` and the local stack.
- [ ] `tests/governance/test_observability.py` passes, so collector exporters match it.

## Deployed destinations

The owner accepted the three `deployed_sinks` in `governance/allowlists/services.yaml` on
2026-12-15 (plan 202612061123TM, PR #20), on condition that this section is signed off
before the first deployment.

- [ ] The ADOT sidecar (`http://localhost:4318`) sends traces to X-Ray and metrics to
      Managed Prometheus. Spans hold prompts and responses unless
      `ADK_CAPTURE_MESSAGE_CONTENT_IN_SPANS=false` is set in the image. The owner has
      decided which, and the image matches.
- [ ] The `postgres_rw` session store holds whole sessions, unredacted. The owner has
      decided how `retention_days` is met there.
- [ ] CloudWatch Logs receives stdout and stderr. The owner has decided its retention,
      and accepts any content ADK logs.
- [ ] Each of the three is listed under `deployed_sinks`, and nothing else receives
      deployed data.

## Model-provider outage

- [ ] During an outage, the model call fails, `on_model_error_callback` marks the span
      `failure.source: model`, and the session ends with the error. There is no fallback
      model, because one could fall outside `allowlists/models.yaml` (MODEL-001).
      The owner accepts this behaviour.

## Rate limits and cost caps

- [ ] `session_token_budget` is 200000 tokens per session, enforced by the governance layer.
      Nothing limits the number of sessions.
- [ ] The Console workspace behind the API key has a spend limit.
- [ ] The `SessionTokenSpike` alert in `observability/alerts.yaml` is being watched.

## Incident response

1. Stop the agent: revoke the API key, or make `governance/` dirty so it refuses to start.
2. Keep the evidence: copy `.sessions/` and `app/.adk/session.db`, and export the traces.
3. Attribute the failure with `failure.source` on the session's spans.
4. Rotate any credential that may have been exposed.
5. Record what happened, and draft any rule change under `proposals/`.
