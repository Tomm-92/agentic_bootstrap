# Intent 202612160904TW: deployment-readiness-review

Author: Tom Wilkinson
Status: draft
Accepted by: <owner>, <YYYY-MM-DD>

## Problem

Plan 202612061123TM packaged the agent on `main`, the example `dice-prime` agent, for
agentic_infra. The repo has a container image recipe, a manifest and a pinned contract.
Nothing says whether that agent is ready to be deployed. The evidence is spread across
several places:

- the activation ledger;
- `docs/records/security.md`;
- the governance check;
- the two tech-debt trackers;
- the prerequisites and refusal checks in
  `docs/bootstrap-implementation/agent_deployment.md`;
- the observability config.

Nobody has put these together against the deployed path itself.

The owner can't answer "can I deploy this?" today without redoing that work by hand.
Several open items look like they could block a deployment:

- `security.md` is unsigned. The owner's acceptance of the three `deployed_sinks` on
  2026-12-15 (`governance/reviewed_baseline.yaml`) holds only if its "Deployed
  destinations" section is signed off before the first deployment.
- `agent_deployment.md` names `agent_governance.md` and its "After the run" as a
  prerequisite. That file has never been run for `dice-prime`. On `main`, the profile's
  `purpose` is still `null`, and the ledger shows planned controls from phases A01 to A04
  and S09 as `pending` or `deferred`. It was run once, on 2026-12-11, for a different
  agent: a CSV-report agent on `governance/agent-purpose`. The owner has said that branch
  was a test and will never be merged.
- `deploy/manifest.yaml` carries a placeholder `OIDC_ISSUER`.
- Tracker rows name gaps to close "before production": unverified TLS to the session
  store, no per-caller token budget, switched-down paid CI checks, and a reviewer of the
  same model family.
- The governance check covers each control's tests. It doesn't check that a runtime
  control is wired into the deployed entry point, `app/server.py`, rather than only into
  `scripts/local_session.py`.
- Deployed observability is new and unproven. Traces and metrics go to the ADOT sidecar.
  Logs aren't exported, and that waits on an open contract request. The governance alerts
  and the Grafana dashboard exist only in the local stack. Message content in spans is
  still undecided.

Each of these may be a blocker, a condition or nothing. That is the question this change
answers.

**The deployment being assessed.** The owner intends to deploy `dice-prime` to the
`acme` client deliberately, as a non-production test of the deployment pipeline. That
means deploying without `agent_governance.md`, provided this review finds no significant
risk in doing so. The review answers that question first.

## Proposed outcome

- **A risk judgement for the pipeline test.** The report says whether deploying
  `dice-prime` without `agent_governance.md` carries any significant risk. For each
  control that file would add (the planned controls in phases A01 to A05), and for each
  other open gap, it gives:
  - the risk the control or gap covers;
  - whether this deployment actually runs into that risk;
  - whether the risk is significant, and why.

  With no significant risk, the unmet prerequisite becomes a condition the owner waives
  in writing, not a blocker. With any significant risk, it stays a blocker, and the report
  says what would remove the risk.
- **One readiness report** at `docs/records/deployment_readiness.md`, dated and tied to a
  commit on `main` and a governance hash. It gives one of three verdicts: `ready`,
  `ready with conditions` or `not ready`. Every blocker and condition carries its rule ID,
  its evidence and the action that closes it.
- **Every governance control is accounted for**, build-time and runtime, active and
  planned. Active controls are shown working through the governance check and the tests
  it cites. Each planned control is judged a blocker for this agent, or not applicable to
  it, with the reason.
- **The runtime controls are shown on the deployed path.** For GOV-005, EVID-001,
  COST-001, TOOL-001, FS-001 and OBS-001, the report shows where `app/server.py` and the
  image enforce them. It does the same for the server's own controls: OIDC auth and the
  `sub` as user id, the unauthenticated health check, and TLS to the session store.
- **Observability is judged for deployment.** The report says what reaches X-Ray, Managed
  Prometheus and CloudWatch, and what doesn't. It says whether the governance alerts and
  dashboard have a deployed home, and whether the data each sink receives matches the
  DATA-001 allowlist and the owner's decisions in `security.md`. The local stack's
  soundness is reported separately, as the development and test harness.
- **What the session can't check is run by the owner, not assumed.** One ordered batch
  of commands covers the contract fetch, the image build, the scan, a traced session
  through the local stack, and the owner-run refusal attempts. The owner runs it from
  their terminal, and the report records the results. A skipped item is `deferred`, and a
  deferred item can't support a `ready` verdict.
- **A list of owner actions**, most important first, for whatever stands between the
  agent and deployment.

## Affected users and systems

- **The owner:** reads the verdict, runs the owner batch, and acts on the owner actions.
- **`docs/records/`:** gains `deployment_readiness.md`.
  `tests/governance/test_quality_score.py` reads this folder, so the new file must not
  break it.
- **`docs/execution-plans/governance-check.md`:** replaced by this review's run of
  `/governance-check`.
- **The tech-debt trackers:** a row only for a new gap that passes the `AGENTS.md` test.
- **No code, config, governance, deploy file or protected path changes.** The review
  recommends fixes and doesn't make them.
- **agentic_infra:** read only, at the pinned tag, through the owner batch.
- **Not reviewed:** the CSV-report agent on `governance/agent-purpose`. It's a test
  branch the owner will never merge, so its unapplied `proposals/A00/` and its owner batch
  that never ran don't count as evidence for or against `dice-prime`.

## Constraints

- **Read-only review (GOV-002, SCOPE-002).** A fix to a protected path is only named, as
  `proposals/202612160904TW/<path>`. The review never edits the activation ledger or
  `security.md` sign-off lines, because those are the owner's records (EVID-001,
  DATA-001).
- **No spending (COST-001).** The session makes no paid model calls. Real-model tests and
  `--real` sessions are out of the owner batch, unless the spec decides otherwise.
- **The sandbox's limits.** The session has no Docker, no SSH and no network to
  agentic_infra or AWS. Anything needing those goes in the owner batch.
- **No secrets (SEC-001, SEC-002).** The review never reads `.env`. Owner-batch output
  pasted back must not carry credentials, so the batch avoids commands that print them.
- **Evidence for every claim (QUAL-001 in spirit).** Each line of the report cites a
  file, line, test or command output.
- **Branch `docs/deployment-readiness-review`, from `main`. One plan (GOV-007).**

## Open questions

1. **What counts as a blocker, and what as a condition?** Recommendation: a *blocker* is
   any of these:
   - an unmet prerequisite or refusal check in `agent_deployment.md`;
   - a failing active control;
   - a planned control whose risk this agent actually carries;
   - an owner condition recorded as required "before the first deployment".

   A *condition* is a gap the owner can accept in writing, such as a tracker row marked
   "before production", since this deployment isn't production. The unmet
   `agent_governance.md` prerequisite is a condition if the risk judgement finds no
   significant risk, and a blocker otherwise. Everything else is a note.
2. **What makes a risk significant for this pipeline test?** Recommendation: a risk is
   significant if, in this deployment, it could plausibly:
   - send prompts, sessions, traces or credentials anywhere outside the allowlisted sinks
     (DATA-001, SEC-002);
   - let a caller without a valid token reach the agent, or reach another caller's
     session;
   - spend on the model with no bound the owner has approved (COST-001);
   - let the agent call a tool or reach a target outside `tools.yaml`, or write anywhere
     (TOOL-001, FS-001);
   - leave a session without its evidence trail or governance hash (EVID-001, GOV-005).

   A gap that only reduces quality or visibility, such as a missing dashboard, is a
   condition or a note, not a significant risk.
3. **Do planned controls for risks dice-prime doesn't carry block it?** SBX-001, VER-001,
   SPEC-001 and FS-001's output storage cover generated content and file output, and
   dice-prime produces neither. Recommendation: mark each `not applicable` with the
   reason. A planned control then blocks only if the agent exercises its risk. MODEL-001's
   eval gate and DATA-001's ORR sign-off apply to any agent, so they are judged on their
   merits.
4. **Is the report a one-off, or replaced on each review?** Recommendation: one file,
   replaced on each review, as `governance-check.md` is. Git keeps earlier reviews.
   Turning the review into a skill is out of scope, because `.claude/skills/` is
   protected.
5. **Should the owner batch include paid checks**, such as `pytest -m integration` and a
   `--real` session? The owner chose a free batch. Recommendation: leave them out, and
   report "Cost per session" as unproven: it is a 1 in `quality_score.md`.

**Settled by the owner on 2026-12-16:**

- **The agent under review** is `dice-prime` as it is on `main`. The CSV-report agent is
  out of scope.
- **The deployment** is a deliberate, non-production pipeline test to `acme`. The owner
  will waive the `agent_governance.md` prerequisite if the risk judgement finds no
  significant risk. The report gives the judgement, and the owner makes the waiver. The
  report lists separately what a production deployment would add.
