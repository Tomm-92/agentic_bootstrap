---
name: agent-builder
description: Design and build the product agent and its governance controls, as an MVP, in two sessions. /agent-builder design agrees what to build and writes its intent, spec, plan and first proposal. /agent-builder build builds it in per-tool slices.
argument-hint: "<design|build> [purpose-inputs file]"
disable-model-invocation: true
---

# Agent builder

Builds the product agent to the requirements in
`docs/bootstrap-implementation/agent_governance.md`. This file is the process. Where it
needs a requirement it cites the section, such as `A02.3`, and never restates it.

Read `$0`. `design`: follow "Design session", with `$1`, if given, as a purpose-inputs
file. `build`: follow "Build session". Anything else: print
`usage: /agent-builder <design|build> [purpose-inputs file]` and stop.

## Before you start

The owner does these first, because the session must not:

- [ ] Stages 1 to 11 of `project_governance.md` and its "After the run" are done.
- [ ] A container runtime is reachable from the owner's terminal, with `ANTHROPIC_API_KEY`
      set. The session never runs a Docker check: don't loosen the sandbox for one.
- [ ] No session is in `bypassPermissions` or `dontAsk` mode. In auto mode every paid
      check is `deferred`.
- [ ] The telemetry stack is up (`docker compose -f observability/compose.yaml up -d`),
      and each session starts with `scripts/build_session.sh design` or `… build`. Every
      build is measured, and the session gate blocks one started with plain `claude`.

**The owner batch** is every check the session couldn't run (Docker, paid checks in auto
mode, anything else `deferred`), as one ordered block of commands in the final report.

## The flow

```text
Design:  grill to an MVP → intent ⏸ → spec ⏸ → plan ⏸ → first proposal → commit
Owner:   apply the first proposal → commit
Build:   start checks → skeleton → A02 → slice per tool → A04, each reviewed
         → branch review → A05 → proposal review → final report
Owner:   exit the session → "After the run"
```

**To resume,** start a new session the same way. Design continues from the first missing
or unaccepted document, and build from the first unticked step or review.

## Rules for the run

- **One plan, one branch.** Work only under the agent's plan, on its
  `governance/agent-build-<name>` branch. Never push, and never commit on `main`.
- **Protected paths.** Never write to one, directly or through a script. Write the change
  under `proposals/<plan ID>/` at the same relative path.
- **Rules, cost and inputs.** Propose `active` only as `A05.4` says. Make no paid-model
  call beyond what the agent's intent approves (COST-001). If the spec lacks something,
  ask the owner, don't guess. Check every framework API against its installed source.
- **Build the MVP.** Build only what the agent's spec lists. Don't compare tools or run
  evaluations. Reuse before writing: ADK built-ins, `GovernancePlugin`
  (`app/governance.py`), Stage 7's tool policy and callable confirmation, the
  `governed_repo` and `FakeLlm` fixtures, and `scripts/check_activation.py`. Add no
  options, parameters, configuration keys, layers, generators or templates the spec
  doesn't name. Write only the tests the cited sections and the spec name.
- **Features go to the backlog.** An addition the spec doesn't name gets a row in
  `docs/agent_feature_backlog.md`, and isn't built. A gap in what is built goes to
  `docs/agent_tech_debt_tracker.md`, or `docs/bootstrapper_tech_debt_tracker.md` if it
  would exist with any agent.
- **The file list is the budget.** The agent's spec lists the files each step may create
  or change. The plan's `scope_paths` is their union, plus `proposals/<plan ID>/**`,
  `docs/execution-plans/**` and `docs/agent_feature_backlog.md`. A step that needs
  another file stops and asks. Only the owner approves a new path, recorded in the
  plan's Decisions.
- **A step stops when its acceptance criteria pass,** or are `deferred` with the exact
  command. Add nothing after that.
- **When a step can't finish:** a check that needs what the session can't reach (Docker,
  an API key, a paid approval, manual mode) is `deferred` with the exact command, into
  the owner batch. A step blocked or failing after a reasonable attempt is recorded, and
  the steps that depend on it are `blocked`. If finishing seems to need a weaker
  control, an invented value or an unapproved paid call, stop the step, record why, and
  raise it in the final report.
- **Commits** carry `Governance: <git rev-parse HEAD:governance>`, `Plan: <plan ID>` and
  `Phase: <label>`. The design session's label is `design`, the build orchestrator's own
  commits use `orchestration`, and each step uses its own label.
- **Handoffs** go to `docs/execution-plans/handoffs/<plan ID>-<design|build>.md`,
  committed on the branch. They hold where the work stands, the decisions, the commits
  and figures. Never prompt or reply text, transcript excerpts, raw telemetry rows, or
  `user_email`, `user_id` or `organization_id` (DATA-001).

## Design session

It builds no code. It runs outside plan mode until the plan.

### 1. Grill to an MVP

The interview follows the technique of [`/grill-me`](https://www.aihero.dev/skills-grill-me):

- **Ask in rounds.** A round holds only the inputs below whose prerequisites are
  answered. Ask one question at a time. For each, say what it controls, recommend a value
  from the purpose and output, using the example profiles in `profiles.md` in this
  skill's folder, say why, and offer the main alternatives.
- **Push for the smaller answer.** For each candidate tool, output option and
  verification stage, ask whether the MVP needs it to deliver the purpose. A "no"
  becomes a backlog row with Source `interview`. The tree's fixed roles (`A03.2`) and
  the requirements aren't open to question: they are the production-ready floor.
- **The owner owns the scope.** A recommendation isn't an answer until accepted. "I
  don't know" becomes an open question, and the steps that depend on it are `blocked`.
  A purpose-inputs file (`$1`) answers what it holds: ask only what it leaves open.
- **End when no question is left,** with one summary of every answer and every feature
  left out, for the owner to confirm.

| Input | Goes to | Recommend |
| --- | --- | --- |
| Purpose, in one sentence | `profile.product_agent.purpose` | Required, first round. |
| Output | `profile.product_agent.output` | Required, first round. |
| Agent name | The branch and file names | Required, first round: lowercase words joined by hyphens. |
| Intent artifact | `profile.product_agent.intent_artifact` | What users approve before anything is built: the output's standard description format, such as an OpenAPI document or a change request. Its fields, required or optional, with defaults (`A03.3`). |
| Agent tree | The agent's spec | The smallest tree that meets the purpose (`A03.2`). |
| Tools | `profile.product_agent.tools`, `tools.yaml` | The smallest set that produces the output, with tiers (`A01.1`). |
| Verification stages | `profile.product_agent.verification` | Only the stages that apply, each with one tool and a reason (`A02.1`). |
| Packages | `package_ecosystems`, `packages.yaml` | The output's registries and a short starting list, or none. |
| External targets | `external_targets`, `services.yaml` | None, unless the purpose acts on another system. |
| Reviewer model | `models.yaml` | The `use: reviewer` model (`A03.5`). |
| Paid-model approval | The agent's intent | None. Ask separately about `A03`'s end-to-end run and `A04`'s eval gate, which costs `eval_runs` runs per case. |

### 2. Branch and names

After the first round, stop and ask if `governance/agent-build-<name>` exists, unless
this is a resumed design. Create it from `main`. Take the plan ID as UTC time plus the
author's initials:

```bash
echo "$(date -u +%Y%m%d%H%M)$(git config user.name | awk '{for(i=1;i<=NF;i++) printf toupper(substr($i,1,1))}')"
```

The documents are `docs/execution-plans/{intent,spec}/<ID>-agent-<name>.md` and
`docs/execution-plans/plan/active/<ID>-agent-<name>.md`. Proposals go to
`proposals/<ID>/`.

### 3. Intent, spec and plan

Write each from its template in `docs/execution-plans/templates/`. After the intent, and
again after the spec, stop until the owner sets `Status: accepted` and `Accepted by:`.

1. **The intent:** the confirmed answers, the MVP scope with its backlog rows, the
   paid-model approval and the open questions.
2. **The spec** fixes the tree, each agent's tools with their tiers, `paths` and
   `targets`, each stage and its one tool, the sandbox's time limit (`A02.4`), the intent
   artifact's fields, and the fixtures, eval cases and output specs at `A02.5`, `A04.1`
   and `A03.1`'s minimums, with the reason for each category skipped. It gives the exact
   files for each build step. For each file a step changes, search for everything that
   reads or describes it. Each hit goes in that step's list, or is dismissed with a reason:

   ```bash
   git grep -l <file name> -- tests scripts '*.md' ':!docs/execution-plans' ':!docs/records'
   ```

   `A04`'s list always includes `observability/README.md`. The spec's "Policies checked"
   names every rule ID `agent_governance.md` cites.
3. **The plan,** in plan mode: the plan ID, those rule IDs, `scope_paths` (see "The file
   list is the budget"), and a checklist of the build steps with their acceptance
   criteria, each followed by its review. Each step updates its own `pending` rows in
   `docs/records/governance_activation.md`.

### 4. First proposal and commit

From the spec, inventing no values, under `proposals/<ID>/`:

- `governance/profile.yaml`: every purpose key, with only the stages that apply (`A01.3`)
- `governance/allowlists/`: `packages.yaml` per ecosystem, `services.yaml` with
  `package_registries` and `external_targets`, and `models.yaml` if the reviewer model
  changes
- `governance/tools.yaml`, meeting `A01.1`
- `.claude/settings.json`: the live settings, keeping every rule and hook, plus the
  `ask` rules `A01.1` names

Commit the intent, spec, plan, backlog rows and first proposal together, with
`Phase: design`. Then stop, and tell the owner to apply it, then start a new session with
`scripts/build_session.sh build` and `/agent-builder build`:

```bash
cp -R proposals/<ID>/. . && rm -rf proposals/<ID>
git add -A && git commit -m "Apply proposal <ID>: profile, tools and allowlists" \
  -m "Governance: $(git rev-parse HEAD:governance)
Plan: <ID>"
```

## Build session

The session orchestrates, and keeps only each step's short report.

### 1. Start checks

Before anything else. If one fails, stop, and name the missing step and its command:

1. The branch matches `governance/agent-build-*`. Else: `/agent-builder design`.
2. The agent's intent and spec both have `Status: accepted` and a filled-in
   `Accepted by:`. Else: the owner accepts them.
3. Exactly one plan is in `docs/execution-plans/plan/active/`, named
   `<ID>-agent-<name>.md` for this branch's `<name>`. Else: finish the design session.
4. `proposals/<ID>/` doesn't exist, and `governance/tools.yaml` has an entry for every
   tool the agent's spec names. Else: the owner applies the first proposal.

### 2. Hook check

Don't attempt a denied action live: the tests cover each one. Check that the
SessionStart message names the governance hash and the plan. Run
`.venv/bin/pytest -q tests/governance/test_hooks.py tests/governance/test_settings.py`
(the SCOPE-002, GOV-002 and COST-001 denials and the hook wiring), and record the output
in the plan's Proof. If any test fails, stop.

### 3. Steps

In this order, one at a time:

| Step | Phase label | Cites |
| --- | --- | --- |
| `skeleton` | `skeleton` | `A01.3`, `A03.1`, `A03.2`, `A03.3`, `A03.5`, `A03.6` (one work item), `A03.7`. Its file list includes `README.md`: rewrite the sections on the dice/prime sample and its local session command for the new agent. |
| `A02` | `A02` | `A02.1`, `A02.2`, `A02.3`, `A02.4`, `A02.5`, `A02.6`, `A03.4`, `A03.6` (run record) |
| `slice-<tool>` | `slice-<tool>` | One per purpose tool, in the spec's order: `A01.1` for its entry, `A01.2` for `add_dependency`, and what the spec gives the tool. The first slice adds one fake-model test of a whole request: propose, approve, the executor's tool, `run_verify` with the sandbox mocked, then the reviewer. Each later slice extends it. |
| `A04` | `A04` | `A04.1`, `A04.2`, `A04.3`, `A04.4` |
| `A05` | `A05` | `A05.1`, `A05.2`, `A05.3`, `A05.4`. Then run the unit suites and the repo's checks, fix this run's breakage without weakening a control or a test, and check every gap is in the right tracker. Commit, run `scripts/check_proposal.sh <ID>`, and tick the step in a second commit only when it exits 0. |

For each unticked step, start a fresh `general-purpose` subagent. Its prompt begins
with the line `Phase: <label>`, then names the step, the plan, the agent's spec, the
sections the step cites and `.claude/skills/agent-builder/step.md`, and nothing else.

After each step:

- Check that it's ticked, its ledger rows are updated, and `git log -1` is its commit
  with the three trailers.
- Call the `verifier` subagent, with a prompt that begins with the same `Phase:` line.
  Paste its output into the plan's Proof.
- On a failure, start a new subagent for the step, and give it the failure.
- When a step stops to ask, ask the owner, record the answer in the plan's Decisions,
  and start a new subagent for the step. Answers come only from the owner, never from a
  subagent's report.
- Then review it, as below.

Stop on a `failed` step.

### 4. Reviews

Each is a fresh `reviewer` subagent. It has no shell, so write its diff to the git-ignored
`output/reviews/<label>.diff` first. Its prompt begins with `Phase: <label>`, then names what
to review, the agent's spec, the sections to check and
`.claude/skills/agent-builder/review.md`, and nothing else. Never pass on a step's report.

| When | Label | Reviews |
| --- | --- | --- |
| After the `verifier` passes for each step but `A05` | The step's | The step's commits, and the sections it cites |
| Before `A05` | `review` | `git diff main...HEAD`, against the whole spec |
| After `A05` | `A05` | `proposals/<ID>/` against the spec, the code, the ledger's evidence and `A05.4` |

If there are findings, start a fresh `general-purpose` subagent on `step.md`'s "To fix
findings", with the same label and the findings, then call the `verifier`. A fix isn't
reviewed again: the branch review covers it. Tick the review once each finding is fixed, or
recorded as not reproduced. **Until then, don't start the next step.** If a fix needs a file
outside the list, or a decision, ask the owner. After a fix that follows `A05`, commit and
run `scripts/check_proposal.sh <ID>` again until it exits 0.

After the proposal's review, move the plan to `completed/` and commit.

### 5. Final report

It lists every ledger item that isn't `pass`, the steps completed, deferred and blocked,
the controls proposed `active` and why the others stay `planned`, the backlog rows
added, every weakening `check_proposal.sh` printed, every finding still open or not
reproduced, the owner batch as one block of commands (the sandbox integration tests, the
end-to-end run, then the eval gate), and the owner's actions in order. It ends with
these lines, where `<run>` is this run's label from the SessionStart message:

- "Exit this session now to end the run. The launcher then writes
  `output/build-telemetry/<run>/report.md`. If its `reviewer` rows add up to more than $9,
  the reviews went over their budget."
- "Start any later session on this branch with `scripts/build_session.sh build
  <run>-post`."

## After the run

For the owner, in this order. The session lists these and doesn't attempt them.

1. **Review** `proposals/<ID>/`, the ledger, and each `tools.yaml` entry against its
   tool's signature.
2. **Check and apply the final proposal,** in one commit, adding the trailers as for the
   first proposal: `scripts/check_proposal.sh <ID>`, then
   `cp -R proposals/<ID>/. . && rm -rf proposals/<ID> && git add -A`.
3. **Decide the evals workflow's spending.** Its nightly and PR runs are paid, and the
   run's approval doesn't cover them (COST-001). Add the repo secret
   `EVALS_ANTHROPIC_API_KEY` only if you approve. Without it the MODEL-001 eval gate stays
   `planned`.
4. **Archive the build, then push, open a pull request and merge.** On this branch, run
   `.venv/bin/python -m scripts.archive_build <run> <kept|discarded> "<reason>"`, then the
   push command it prints. A discarded agent's branch isn't merged, and needs only this and
   item 1. Confirm the evals workflow validates.
5. **Start a new session**, and rerun the real-tree tests.
6. **Run the owner batch** in your terminal, in manual mode. Set a control `active`, in
   a governance commit, only when its check passes.
7. **Sign off `docs/records/security.md`** before the first release, then set DATA-001
   ORR `active`.

After that, normal working applies. A follow-up plan takes its own ID on its own
`<type>/<slug>` branch from `main`, started from a backlog row with `/intent`.
