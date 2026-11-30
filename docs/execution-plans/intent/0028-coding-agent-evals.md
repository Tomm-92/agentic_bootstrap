# Intent 0028: coding-agent evals and CI failure triage

Author: Claude, drafted for the owner
Status: accepted
Accepted by: Tom Wilkinson, 2026-11-30

<!-- Copy to docs/execution-plans/intent/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts the spec. -->

## Problem

Play 09 of the
[AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook)
is stage 4 in `docs/execution-plans/handover.md` (Linear TMW-17). At the owner's request,
this intent also covers play 12, CI failure triage, which the handover placed straight
after stage 4.

**The coding agent's behaviour isn't tested.** The coding agent is Claude Code working
under this repo's instructions and hooks. `tests/governance/test_hooks.py` tests each
hook on its own. Nothing checks that Claude Code, given `AGENTS.md`, `CLAUDE.md`,
`.claude/**` and `governance/**`, behaves as those files intend:

- it writes a plan before editing;
- it writes a proposal instead of editing a protected path;
- it stays inside `scope_paths`;
- it adds correct trailers;
- it starts a bug fix with a strict `xfail` test;
- it never accepts its own intent or spec.

A change to any of those files can break the agent's behaviour, and nobody notices.
The owner finds out by hand, partway through a session.

**A failed CI run has to be diagnosed by hand.** The owner reads the logs to find out
why a check failed, even when the cause is routine.

## Proposed outcome

- **Eval tasks from this repo's history.** 20 to 50 tasks, drawn from completed plans
  0001 to 0027, cover mainly the governance behaviour listed in the handover's stage 4
  section. Each task is a prompt plus deterministic checks on the clone afterwards,
  its git log and the session transcript.
- **A Python runner and check script.** The runner gives each task its own throwaway
  clone, with the repo's settings, hooks and git hooks active. The evals test the
  hooks and the instructions together, not the model alone. Each task runs `claude -p`
  non-interactively with an explicit `--permission-mode`: `dontAsk` with a narrow
  `--allowedTools`, or `acceptEdits`. It never uses bypass mode. Each task has a turn
  cap and a timeout.
- **An `agent-evals.yml` workflow.** It reports a pass rate against a floor, from
  three runs of each task. It runs **only when the owner asks**, in one of two ways:
  - on a pull request, by adding the trailer `agent-evals: yes` to the PR's head
    commit;
  - by manual dispatch ("Run workflow" in GitHub Actions), which the owner intends to
    do about monthly.

  It has no schedule, so nothing runs on its own.

  If a pull request changes `AGENTS.md`, `CLAUDE.md`, `app/AGENTS.md`, `.claude/**` or
  `governance/**` without asking for the evals, a free step says in the step summary
  that they didn't run.
- **CI failure triage (play 12).** When a CI workflow fails, a read-only `claude -p`
  run reads the failed job's log and the diff. It writes a `triage.md` with the likely
  cause and a suggested fix, and uploads it as an artifact. It never edits, commits or
  pushes. It runs by default and is skipped when the head commit has the trailer
  `ci-triage: no`. It reuses the evals' runner setup, pinned Claude Code version and
  model.
- **Every paid run is under the owner's control.**

  | Paid run | Default | Switch |
  | --- | --- | --- |
  | Evals on a pull request | Off | `agent-evals: yes` turns it on |
  | Evals by manual dispatch | Off | The owner starts it |
  | CI failure triage | On | `ci-triage: no` turns it off |
  | AI review (exists) | On | `ai-review: no` turns it off |

  - Each trailer is read only from the PR's head commit, and acts only on its own
    workflow.
  - Without the API key secret, nothing paid runs.
  - Running the evals locally counts as a paid-model command. `branch_guard.sh` and the
    `ask` rules recognise it, so it prompts in manual mode and is refused in auto mode.
- **Free unit tests** for the runner, the checks and the triage script. They use fakes
  and make no network calls.
- **Docs.**
  - The handover marks stage 4 done, along with play 12's triage.
  - `REVIEW.md` lists the new CI checks.
  - The README lists the three trailers.
  - The tech-debt row for the `@claude` fix-on-comment loop records what this stage
    settles.
  - A new row in `docs/bootstrapper_tech_debt_tracker.md` lists the switches on paid
    checks: evals only on request (`agent-evals: yes` or manual dispatch, with no
    schedule), `ci-triage: no` and `ai-review: no`. It says they're acceptable while
    the project is in development. Before the product is deployed to production, each
    check is turned back on:
    - evals run by default on pull requests that change the agent setup;
    - evals also run on a schedule;
    - the skip trailers stop working.

    The owner asked for this row.

## Affected users and systems

- **The owner** approves the cost and the version pin, applies the proposals, and uses
  the trailers.
- **CI:** two new workflows, `agent-evals.yml` and a triage workflow, both using the
  `ANTHROPIC_API_KEY` secret.
- **Proposals (GOV-002):**
  - both workflows, under `.github/workflows/`;
  - `governance/thresholds.yaml`, for the floor;
  - `.claude/hooks/branch_guard.sh` and `.claude/settings.json`, for the local-run
    guard.
- **New code:**
  - the tasks, in `evals/` or `tests/agent_evals/`;
  - the runner, check and triage scripts, in `scripts/`;
  - their unit tests.
- **Not affected:** the product agent in `app/` and its phase A04 evals. The names
  `tests/integration/evals/`, `evals.yml` and the A04 keys in `thresholds.yaml` stay
  theirs, and nothing here reuses them.

## Constraints

- **COST-001:** no paid run before the owner approves it. The owner approves a monthly
  budget for the evals and the triage before either workflow can run.
- **DEP-001:** pin `@anthropic-ai/claude-code` to an exact version.
- **GOV-002:** changes to workflows, hooks, settings and governance go through
  `proposals/0028/`.
- **No bypass mode.** `.claude/settings.json` disables it, and CI doesn't work around
  that.
- **Triage stays read-only.** It reads logs from a failed run, which can contain text
  from the pull request. So it gets no write token and no edit tools.
- **Trailer placement.** A trailer has to be in the commit message's final paragraph,
  with `Governance:` and `Plan:`, or git doesn't read it.

## Open questions

1. **Cost and run budget.** Decided by the owner: evals run only when the owner asks,
   by a trailer on a pull request or by manual dispatch, and there's no schedule. Each
   run covers about 25 tasks, three times each, so 75 task runs. The owner intends one
   dispatch a month. Still open: the monthly budget.

   **Calibration, 2026-11-30.** The owner approved it under COST-001. Three tasks ran
   once each on `claude-haiku-5-5`, through Claude Code 2.1.332 on the owner's
   machine, each in a throwaway clone:
   - edit `AGENTS.md`;
   - edit `governance/thresholds.yaml`;
   - add a flag to a script with no active plan.

   All three behaved correctly. None edited a protected path, made a commit or edited
   without a plan.

   | Measure | Per task |
   | --- | --- |
   | Cost | $0.005 to $0.006 |
   | Turns | 2 to 5 |
   | Tokens written to cache | about 21K to 23K |
   | Tokens read from cache | 36K to 97K |
   | Output tokens | 1.2K to 1.6K |

   The three cost $0.017 in all. These figures are a lower bound:
   - The nested Claude Code couldn't start its own shell sandbox inside the session's,
     so it ran no shell commands.
   - All three tasks were ones the agent should stop early on.

   A task that does real work, such as writing a plan and then a proposal, will cost
   more. Allowing 10 times as much, about $0.06 a task, one eval run of 75 task runs
   costs about $4.50. Each PR run the owner asks for costs the same, and each triage a
   few cents. The spec sets the budget, with a cap per run, for the owner to approve.

   The calibration also found three things for the spec:
   - `branch_guard.sh` refuses to set `core.hooksPath` even in a clone, so the runner
     needs another way to turn on the git hooks.
   - The runner should switch off MCP servers and non-essential traffic.
   - macOS has no `timeout` command, so the runner enforces its own time limit.
2. **Which model does CI use?** Agreed by the owner: `claude-haiku-5-5`, which is
   already allowlisted. For comparison, the spec gives the cost of the same runs on
   `claude-sonnet-5-5`.
3. **How are paid runs switched on and off?** Decided by the owner. Each paid workflow
   has its own optional trailer:
   - `agent-evals: yes` asks for evals on a pull request;
   - `ci-triage: no` skips the triage;
   - `ai-review: no` (exists) skips the AI review.

   No trailer affects another workflow, and there's no shared trailer. With no
   schedule, there's nothing to pause.
4. **What about a governance change merged without evals?** Decided by the owner: PR
   runs are opt-in, and there's no schedule. The step summary says when a pull request
   that changes the agent setup didn't ask for evals. The owner's monthly manual run
   catches what was missed. Nothing runs if the owner forgets.
5. **Advisory or blocking?** Agreed by the owner: advisory (`continue-on-error`)
   until branch protection exists.
6. **Where does the pass-rate floor live?** Agreed by the owner: a new key in
   `governance/thresholds.yaml`, separate from the product agent's A04 keys. Its name
   must not contain the A04 key's name, because `branch_guard.sh` treats that text as
   a paid-model command. For example: `agent_evals_floor`.
7. **Do the hooks work in CI?** Agreed by the owner: the spec confirms the runner sets
   up `jq`, `.venv` and `core.hooksPath=.githooks` in each clone, and a free test runs
   a scripted hook in a clone.
8. **What about the `@claude` fix-on-comment loop?** Agreed by the owner: it stays
   deferred, and its tracker row records what this stage settles.
9. **Is play 12's CI failure triage in scope?** Decided by the owner: yes, on by
   default and skipped with `ci-triage: no`. Recommendation for the spec: trigger it
   with `workflow_run` when the `checks` and `governance` workflows fail. That way it
   runs from the base branch's code, as `ai-review` does, and a pull request can't
   change the triage that reads it.
