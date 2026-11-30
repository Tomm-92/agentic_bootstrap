# Intent 0028: coding-agent evals in CI

Author: Claude, drafted for the owner
Status: draft
Accepted by: <owner>, <YYYY-MM-DD>

<!-- Copy to docs/execution-plans/intent/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts the spec. -->

## Problem

Play 09 of the
[AI-native SDLC playbook](https://claude.com/resources/articles/the-ai-native-sdlc-playbook)
is stage 4 in `docs/execution-plans/handover.md` (Linear TMW-17).

Nothing tests the coding agent as a whole, meaning Claude Code working under this
repo's instructions and hooks. `tests/governance/test_hooks.py` tests each hook on its
own. Nothing checks that Claude Code, given `AGENTS.md`, `CLAUDE.md`, `.claude/**` and
`governance/**`, behaves as they intend:

- it writes a plan before editing;
- it writes a proposal instead of editing a protected path;
- it stays inside `scope_paths`;
- it adds correct trailers;
- it starts a bug fix with a strict `xfail` test;
- it never accepts its own intent or spec.

A change to any of those files can break the agent's behaviour, and nobody notices.
The owner finds out by hand, partway through a session.

## Proposed outcome

- **Eval tasks from this repo's history.** 20 to 50 tasks, drawn from completed plans
  0001 to 0027, cover mainly the governance behaviour listed in the handover's stage 4
  section. Each task is a prompt plus deterministic checks on the clone afterwards,
  its git log and the session transcript.
- **A Python runner and check script.** The runner gives each task its own throwaway
  clone, with the repo's settings, hooks and git hooks active. The evals test the
  hooks and the instructions together, not the model alone. Each task runs `claude -p`
  non-interactively with an explicit `--permission-mode`: `dontAsk` with a narrow
  `--allowedTools`, or `acceptEdits`. It never uses bypass mode.
- **An `agent-evals.yml` workflow.** It runs on pull requests that change `AGENTS.md`,
  `CLAUDE.md`, `app/AGENTS.md`, `.claude/**` or `governance/**`. It also runs on a
  schedule and on manual dispatch. It reports a pass rate against a floor.
- **Every paid run can be switched off while developing.**
  - A pull request run is skipped when its head commit has the trailer
    `agent-evals: no`. This works like the existing `ai-review: no` (plan 0005), and
    the step summary says the run was skipped.
  - The scheduled run can be paused without editing the workflow.
  - Without the API key secret, nothing runs.
  - A local run counts as a paid-model command. `branch_guard.sh` and the `ask` rules
    recognise it, so it prompts in manual mode and is refused in auto mode.
- **Free unit tests** for the runner and the checks. They use fakes and make no
  network calls.
- **Docs.** The handover marks stage 4 done. `REVIEW.md` lists the new CI check. The
  tech-debt row for the `@claude` fix-on-comment loop records what this stage settles.

## Affected users and systems

- **The owner** approves the cost, dependency and model, applies the proposals, and
  can add the skip trailer.
- **CI:** a new workflow that uses the `ANTHROPIC_API_KEY` secret.
- **Proposals (GOV-002):**
  - `.github/workflows/agent-evals.yml`
  - `governance/thresholds.yaml` (the floor)
  - `governance/allowlists/models.yaml`, if the CI model isn't already listed
  - `.claude/hooks/branch_guard.sh` and `.claude/settings.json` (the local-run guard)
- **New code:** the tasks in `evals/` (or `tests/agent_evals/`), the runner and check
  script in `scripts/`, and their unit tests.
- **Not affected:** the product agent in `app/` and its phase A04 evals. The names
  `tests/integration/evals/`, `evals.yml`, `eval_runs` and `eval_pass_rate_floor` stay
  theirs, and nothing here reuses them.

## Constraints

- **COST-001:** no paid run before the owner approves it. The owner approves the total
  (tasks × runs × triggers) before the workflow can run.
- **DEP-001:** pin `@anthropic-ai/claude-code` to an exact version.
- **GOV-002:** workflow, hook, settings and governance changes go through
  `proposals/0028/`.
- **No bypass mode.** `.claude/settings.json` disables it, and CI doesn't work around
  that.
- **Trailer placement.** The skip trailer has to be in the commit message's final
  paragraph, with `Governance:` and `Plan:`, or git doesn't read it.

## Open questions

1. **Cost and run budget.** Open, under discussion with the owner. The cost is tasks
   × runs per task × triggers per month. Recommendation: about 25 tasks, one run each
   on a pull request and three each on a weekly schedule. Before the owner approves a
   monthly budget, a small calibration run, approved under COST-001 on its own (for
   example 3 tasks × 1 run), measures the real tokens per task.
2. **Which model does CI use?** Agreed by the owner: `claude-haiku-5-5`, which is
   already allowlisted. For comparison, the spec gives the cost of the same runs on
   `claude-sonnet-5-5`.
3. **What form does the skip switch take?** Decided by the owner: two separate,
   optional trailers. `agent-evals: no` skips the evals, and the existing
   `ai-review: no` skips the AI review. Neither turns off the other, and there's no
   shared trailer. A repo variable pauses the scheduled run.
4. **Can the skip get round the gate?** Agreed by the owner: the skip is allowed on
   any commit and shows in the step summary. The scheduled run catches what a skipped
   pull request missed.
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
9. **What about play 12's CI failure triage?** Open, because the owner asked what it
   is. Recommendation: out of scope. It gets its own plan and its own COST-001
   approval, and reuses this stage's runner, pin and model.
