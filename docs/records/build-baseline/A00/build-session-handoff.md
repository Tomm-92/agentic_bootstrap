# Handoff: plan A00 build session (CSV-report agent)

Written 2026-12-11 18:00 GMT. Every claim below was true then, and may have changed
since. Before acting, check the branch, `git log`, `proposals/A00/` and the ledger.

## Where things stand

- **Repo:** `/Users/thomaswilkinson/Projects/agentic_bootstrap`
- **Branch:** `governance/agent-purpose`. It is not pushed: agents must never push.
- **Last build commit:** `b221828`. This handoff was committed after it.
- **Governance hash:** `5aebf0fd9e09860f310337ede613ee7b1931a612`
- **Plan:** A00 is done, with all of parts A01–A05 built. It is now at
  `docs/execution-plans/plan/completed/A00-agent-purpose.md`, so **no plan is active**,
  and the edit gate blocks code edits until one exists.
- **The plan file holds the record.** It has Proof, with the verifier output after every
  part, Decisions 1–32 and a "Final report" section. Read it there instead of a copy here.
- **Commits:** `git log --oneline main..HEAD` gives one commit per part, plus a "Record
  the verifier output" commit after each part.

The build session followed "Build session" in
`docs/bootstrap-implementation/agent_governance.md`: one subagent per part, with the
`verifier` subagent after each.

## What is waiting, and on whom

Everything left is for the owner (the user). An agent must not do any of it. The full
list is "After the run" in `agent_governance.md` and "Owner actions" in the completed
plan. In short:

1. **The owner reviews and applies `proposals/A00/`,** which holds five files:
   - `governance/rules.yaml`: 5 controls go to `active`
   - `governance/tools.yaml`: the dice/prime entries are removed
   - `app/AGENTS.md`
   - `.claude/skills/adk-review/SKILL.md`
   - `.github/workflows/evals.yml`

   Applying it changes the governance hash, so any agent session needs a **new session**
   afterwards (GOV-006).
2. **The owner decides whether to set the `EVALS_ANTHROPIC_API_KEY` repo secret.**
3. **The owner pushes, opens a pull request and merges.**
4. **The owner batch,** run by the owner in manual mode with Docker. The commands are in
   the plan's "Final report". None of these has ever run:
   - the sandbox integration tests
   - the end-to-end run: 1 paid session
   - the eval gate: 15 paid sessions
5. **The owner sets each deferred control to `active` once its check passes,** then
   signs off `docs/records/security.md`.

## Needed: a governance change so handoffs can be saved somewhere durable

**The problem.** This handoff couldn't be saved anywhere that survives a restart:

- **The Write tool was denied** for `/tmp/claude-501/handoff-A00-build-session.md`.
  `.claude/hooks/governance_gate.sh` (PreToolUse, lines 123–127) exempts only
  `docs/execution-plans/*` and plan mode's `~/.claude/plans/*.md`. Every other path,
  even one outside the repo, needs exactly one active plan and must match its
  `scope_paths`. After a plan moves to `completed/` there is none, so every write is
  refused with SCOPE-001.
- **`/tmp` isn't durable anyway.** macOS clears it on restart, and deletes old files
  there.
- **The sandbox write allowlist** covers only the repo and `$TMPDIR`, not the home
  folder.
- **A shell write would get around the hook.** That is the bypass the
  `bootstrapper_tech_debt_tracker.md` row on shell writes describes, so it wasn't used.

**What the change needs:** one durable, agreed place for handoffs that the edit gate
allows with no active plan, and that isn't committed by accident. A suggested shape, for
the owner to decide:

- **`governance_gate.sh`:** exempt a handoff folder from SCOPE-001 and SCOPE-002, the
  way it already exempts `~/.claude/plans/*.md`. For example, a gitignored repo folder
  such as `.handoffs/*.md`, or a user-level folder such as `~/.claude/handoffs/*.md`.
- **`.gitignore`:** ignore that folder, if it is in the repo.
- **The sandbox write allowlist:** add the folder, if it is outside the repo. This is in
  the user's settings, which the owner edits.
- **The user-level `handoff` skill** (`~/.claude/skills/handoff`), which says to save to
  `$TMPDIR`: point it at the new folder.
- **A tracker row,** if this is deferred: `docs/bootstrapper_tech_debt_tracker.md`.
  It's a bootstrap gap, which would exist with any agent.

**How:**

- **The hook and settings are protected paths** (GOV-002). A plan writes the new
  versions under `proposals/<plan ID>/`, on a `governance/<slug>` branch from `main`
  (GOV-007), and the owner applies them.
- **Order:** start it after A00's branch merges, or from `main` on its own branch.
- **Today's workaround, used for this file:** `docs/execution-plans/` is already exempt
  from the gate. So this handoff was saved at
  `docs/execution-plans/handoffs/A00-build-session.md` and committed on
  `governance/agent-purpose`, which means it goes to the repo with the pull request.
  Once the durable location exists, move or delete it.

## Known loose ends (not yet in a plan)

- **`README.md` still describes the dice/prime agent.** A row in
  `docs/bootstrapper_tech_debt_tracker.md` records it. Fixing it needs a new plan.
  Per "After the run", a plan that amends a part goes on its own branch from `main`
  (GOV-007).
- **The `ARCHITECTURE.md` failure-source table lists `sandbox`, but no code sets it.**
  It isn't tracked anywhere: it was raised in the final report only.
- **No tool has checked the PromQL in the `FirstPassVerifyRateDrop` alert.**
  `promtool check rules observability/alerts.yaml` would check it. Plan Decision 32
  records this.
- **`scripts/eval_pass_rate.py` has never been run or imported.** `branch_guard.sh` denies
  any command containing that name outside manual mode. That applies even to `git`
  commands and heredocs, so word commit messages around it.
- **The `budget` eval case hard-codes 200000** (`session_token_budget`).
- **Claude Code's metrics carry the user's account email and user ID as Prometheus
  labels** (`user_email`, `user_id`), along with `organization_id`.
  - `scripts/build_session.sh` keeps prompts and tool content out, and sets
    `OTEL_METRICS_INCLUDE_ACCOUNT_UUID=false`, but these labels still arrive.
  - It's local only today. Any export to a shared backend would carry PII (DATA-001).
  - Closing it means dropping or hashing those labels in
    `observability/collector.yaml`, or finding the Claude Code setting that omits them.
  - It's untracked. It likely belongs in `docs/bootstrapper_tech_debt_tracker.md`, which
    needs an active plan to edit.
- **Points for the owner to judge,** raised in the final report:
  - DATA-001's "no TTY or exec" control is proposed `active` on config-only unit tests.
  - A02 reworded the evidence on the owner-confirmed DEP-001 audit row.
  - A03 put its test changes in its code commit (plan Decision 21).

## Tips for the next agent

- **The `verifier` subagent only looks at uncommitted `app/` changes** when it decides
  whether to run the scripted session. After a commit that changed `app/`, run
  `.venv/bin/python -m scripts.local_session "What is the status of demo?"` yourself. It
  is free: a fake model. Expected output: `waiting for confirmation of approve_intent
  {'work_item': 'scripted-sample'}`.
- **The Claude Code sandbox can't reach the Docker socket.** Anything that needs Docker
  goes to the owner.
- **Reading the telemetry stack from a session.** Sandboxed commands can't connect
  directly to local ports: `127.0.0.1` fails with "Operation not permitted". The session's
  `NO_PROXY` makes curl go direct to localhost. Send the request through the sandbox's
  proxy instead with `curl --noproxy ''`, and declare each port in `allowed_domains`:
  `127.0.0.1:9090` (Prometheus), `127.0.0.1:3100` (Loki) or `127.0.0.1:3000` (Grafana). No
  settings change is needed. Examples:
  - Cost per agent, from Loki:
    `curl -s --noproxy '' -G http://127.0.0.1:3100/loki/api/v1/query --data-urlencode
    'query=sum by (agent_id) (sum_over_time({service_name="claude-code"} |
    build_run="baseline" | event_name="api_request" | agent_id!="" | unwrap cost_usd
    [6h]))'`. Join `agent_id` to the phase in `output/build-telemetry/phases.jsonl`.
  - Cost per session, from Prometheus: use
    `max_over_time(claude_code_cost_usage_USD_total[6h])`, filtered on the `build_run`
    and `build_session` labels, which the metric carries itself.
    - Don't join on `target_info`. The series have no `instance` label, so the join fails
      with "found duplicate series".
    - **The Build telemetry dashboard's cost and token panels have this flaw.** They join
      `* on (job, instance) group_left (build_run) target_info{build_run="$run"}`. That
      errors while a run's design and build sessions are both fresh. Once one session's
      series go stale, the join drops that session's cost. Checked on 2026-12-11: the
      join returned $22.01 for `baseline`, the live build session only, against about
      $25.60 for the whole run. The fix is to filter on the metric's own
      `build_run` label. It's untracked, and belongs in
      `docs/bootstrapper_tech_debt_tracker.md`.
  - Loki can return 503 for a short while after the stack starts. Retry it.
- **The build telemetry for run `baseline`** (Claude Code's estimates, read 2026-12-11):
  - Total: about $25.60.
    - Design session: about $5.69.
    - Build session: about $19.90.
  - Build subagents by phase: A01 $0.48, A02 $3.44, A03 $5.11, A04 $3.34, A05 $1.91.
    Each verifier cost about $0.09.
  - Cost is driven by cache reads (millions of tokens per part), not by output.
- **Never write to protected paths:** `governance/`, `.claude/`, `.github/`, `AGENTS.md`
  and the others listed in `AGENTS.md`. A change to one goes under
  `proposals/<plan ID>/`.

## Suggested skills

- **`intent`, then `spec`, then `spec-security`:** for the handoff-location governance
  change, and for any other new work. A small doc fix, such as the README, may skip the
  intent and spec as the README's exemptions allow, and start at a plan.
- **`adk-review`:** to review `app/agent.py` against the ADK conventions, after the owner
  applies the proposal.
- **`code-review`:** for a correctness review of the branch before the pull request.
- **`update-config`:** if the owner wants help adding the handoff folder to the sandbox
  write allowlist in their own settings.
- **The user runs `/ship`** to commit, push and open the pull request. Agents can't push,
  so the user must start it. Run it only after the proposal is applied.
