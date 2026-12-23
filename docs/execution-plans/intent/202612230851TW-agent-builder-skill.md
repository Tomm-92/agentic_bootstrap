# Intent 202612230851TW: agent-builder-skill

Author: Claude Code, for Tom Wilkinson, from step 7 of
`docs/execution-plans/handover-agent-gov.md` and `docs/records/build-baseline/README.md`
Status: accepted
Accepted by: Thomas Wilkinson, 2026-12-23

## Problem

`docs/bootstrap-implementation/agent_governance.md` designs and builds the product agent
in two sessions. It's one 648-line file, and it builds in phase-by-control order: A01
dependencies, A02 sandbox, A03 workflow and review, A04 evals, A05 activation. So a
tool's code, its `tools.yaml` entry, its tests and its ledger row are spread across
parts, and the agent doesn't work end to end until late in the build.

The baseline run on 2026-12-11 (`docs/records/build-baseline/README.md`) shows where
that run spends money and time:

- **$23.96 in total:** design $5.69, build $18.27. These are Claude Code's estimates,
  not billing.
- **Build parts: $14.28 in 43 minutes.** A03 $5.11 (36%), A02 $3.44, A04 $3.34, A05
  $1.91, A01 $0.48. The build session's main thread (`orchestration`) cost $3.50. The
  verifiers cost $0.46 in all, about $0.09 each.
- **Cache reads drive the cost:** 51.3 million cache-read tokens against 349 thousand
  output tokens. Cost follows how much context each request re-reads, and how many
  requests there are, not how much is written.

The design session's purpose interview agrees the inputs, not the scope. It walks a
fixed list (purpose, output, intent artifact, tree, tools, verification stages and so
on), recommending a value for each. Nothing in it separates what the first version
needs from what could come later, and nothing records what was left out. The build's
"simplest working version" rule sends anything beyond the spec to
`docs/agent_tech_debt_tracker.md`, where deferred features sit among real gaps. Every
feature the build adds costs money in each part that touches it, so scope is the
largest lever on build cost.

The A00 run also left four loose ends that the next build would hit again:

1. **`README.md` still describes the dice/prime sample after a build.** No phase
   updates it when the agent tree is replaced.
2. **A build session has no durable place for a handoff.** Once its plan moves to
   `completed/`, the edit gate refuses every write outside `docs/execution-plans/` and
   `~/.claude/plans/` (SCOPE-001), and `/tmp` doesn't survive a restart. The A00 handoff
   went into `docs/execution-plans/handoffs/` as a workaround (see "Needed: a governance
   change" in `docs/records/build-baseline/A00/build-session-handoff.md`).
3. **Only one agent build can exist at a time.** Every run uses the branch
   `governance/agent-purpose` and plan ID `A00`. `governance_gate.sh` recognises the
   build session by them, and `tests/governance/test_hooks.py` tests that. A second run
   collides with the first's branch and its `A00-agent-purpose.md` files.
4. **The measurement has no end.** Post-build work in the build session stayed under the
   `baseline` run label ($1.63 for the handoff, $5.07 after relaunches), and had to be
   cut out by time.

## Proposed outcome

- **What the agent must satisfy is split from how it is built** (open question 2):
  - **`agent_governance.md` keeps only the requirements:** for each control group A01–A05,
    the goal, the rule IDs, what must exist, the acceptance criteria, and the ledger
    rows and evidence a control needs before it is proposed `active`.
  - **An agent-builder skill holds the process.** A short `SKILL.md` gives the flow and
    the rules for the run, and loads each step's reference file only when that step
    runs. Each step cites the requirement sections it builds, by ID, and never restates
    them.
- **The design session agrees a minimum viable product with the owner, by grilling.**
  The interview follows the technique of the
  [`/grill-me` skill](https://www.aihero.dev/skills-grill-me):
  - It asks in rounds. Each round holds only the questions whose prerequisites are
    already answered, asked one at a time, each with a recommendation.
  - The owner owns the scope. The interview pushes for the smaller option, and takes "I
    don't know" as an open question, not a guess.
  - It ends when no question is left, with one summary for the owner to confirm.

  Unlike `/grill-me`, it writes the result down. The accepted answers go into the
  agent's intent and spec, as now, and every feature the owner agrees to leave out goes
  into the feature backlog.
- **The MVP is production ready, not complete.** It is:
  - the smallest set of tools that delivers the agreed purpose and output
  - every control `agent_governance.md` requires, built with its evidence, or
    `deferred` to the owner batch with the exact command
  - all checks green, and deployable through `agent_deployment.md`

  Features are cut. Controls never are.
- **Deferred features are logged for feature branches.** A feature backlog, separate
  from the tech-debt trackers, gets a row for each feature the interview leaves out, and
  for each addition a build step finds useful but the spec doesn't name. The step logs
  it and doesn't build it. Each row holds enough to start `/intent` on its own branch.
  Gaps the MVP leaves in what it does build still go to `docs/agent_tech_debt_tracker.md`.
- **The build goes in vertical slices, one per tool.** One step writes the tool, its
  `tools.yaml` entry, its tests and its ledger row together, so the agent works end to
  end after the first slice. Controls that no single tool owns, such as evals and the
  activation proposal, get their own steps.
- **The controls don't change.** The restructure cuts process cost, never a control.
  These stay as they are:
  - every control `agent_governance.md` builds today, with the same rule IDs, tiers and
    activation evidence
  - the owner's acceptance of the intent and the spec
  - the governance proposal before any code, because `GovernancePlugin` denies any tool
    with no `tools.yaml` entry
  - the session break when that proposal changes `governance/` (GOV-006)
- **A free test proves the skill is complete.** It fails in any of these cases:
  - a control that `governance/rules.yaml` marks `(A0N)` has no section in
    `agent_governance.md`
  - a requirement section isn't cited by any of the skill's steps
  - `SKILL.md` names a reference file that doesn't exist
- **The owner starts the skill with `/agent-builder design` or `/agent-builder build`.**
  It is user-invocable, the session gate recognises it, and `README.md` documents it.
  Two commands, not one that works out which session it is in: the launcher and the
  telemetry already label sessions `design` or `build`, and two commands make the
  GOV-006 break between them plain.
- **`/agent-builder build` checks the design is finished before it does any work.** If
  a check fails, it stops and names the missing step and the command that does it:
  1. The branch is a `governance/agent-build-<name>` branch.
  2. The agent's intent and spec both have `Status: accepted`.
  3. Exactly one plan is in `active/`, and it is the agent's.
  4. The first proposal is applied: `proposals/<plan ID>/` is gone, and
     `governance/tools.yaml` has an entry for every tool the spec names.

  The checks are instructions in the skill, made as the build's first step next to the
  hook check it already makes. No script runs them. The checks read the documents, not
  whether `/agent-builder design` ran, so a design
  made another way works if it leaves the same documents. Check 2 can't prove the owner
  set the acceptance line, a gap already in `docs/bootstrapper_tech_debt_tracker.md`.
- **The skill is as protected as `agent_governance.md`.** It is on `AGENTS.md`'s
  protected paths, in the deny rules of `.claude/settings.json`, in
  `.githooks/check_branch.sh`, in `.github/CODEOWNERS` and the governance workflow's
  protected-path diff, and in `tests/governance/test_settings.py`. Without that, moving
  the build process into `.claude/skills/` weakens GOV-002.
- **References follow the split.** Those about running the build point at the skill: the
  launcher, the session gate, `README.md`, `observability/README.md`, and the "run this
  next" lines in `project_governance.md` and `agent_deployment.md`. Those about the
  controls keep pointing at `agent_governance.md`.
- **The A00 loose ends are closed:**
  1. A build updates `README.md` to describe the agent it built.
  2. A build session has one agreed, durable place for a handoff, which the edit gate
     allows with no active plan.
  3. Each agent build has its own branch and plan ID, and the session gate recognises
     any of them, so a second build doesn't collide with the first.
  4. The skill says where its run's measurement ends, and how to keep later work out of
     that run's label.
- **A run of the skill can be compared with the baseline.** It is measured the same way:
  the launcher, `Phase:` labels in each subagent's prompt, the purpose inputs in
  `docs/records/build-baseline/purpose-inputs.md`, and a start from `main` at governance
  `9a1ce59` or later. This intent covers building the skill. Making the run is the
  owner's call, in a later plan.

## Affected users and systems

- **Owner:** reviews and applies the proposal, because almost every file this change
  touches is protected. Later runs the skill instead of the file. Before that run,
  deletes the old local `governance/agent-purpose` branch, optionally tagging it first.
- **New:** the skill under `.claude/skills/`. The sandbox already refuses writes there,
  but no repo control lists it.
- **New:** the feature backlog (open question 11).
- **Protected files that change** (all through `proposals/202612230851TW/`):
  - `docs/bootstrap-implementation/agent_governance.md`, cut down to the requirements
  - `AGENTS.md`, `.claude/settings.json`, `.githooks/check_branch.sh`,
    `.github/CODEOWNERS`, `.github/workflows/governance.yml`
  - `.claude/hooks/governance_gate.sh`: the build-session match, the design-session
    start phrase, and possibly the handoff exemption
  - `.claude/hooks/build_phase.sh`, only if the skill's phase labels need it
  - `docs/bootstrap-implementation/project_governance.md` and `agent_deployment.md`,
    where they tell the reader to run `agent_governance.md`
  - `governance/rules.yaml`, whose header comment calls `(A0N)` a build phase in
    `agent_governance.md`. This changes the governance hash (see open question 2).
- **Unprotected files that change:** `README.md`, `ARCHITECTURE.md`,
  `observability/README.md`, `scripts/build_session.sh`'s comment, and possibly
  `.gitignore`.
- **Tests:** a new completeness test in `tests/governance/`, `test_settings.py`,
  `test_hooks.py` (the gate's branch, plan and start-command cases) and possibly
  `test_build_phase.py`.
- **Not affected by this change:** the product agent in `app/` and its telemetry. The
  skill's run changes `app/`, but that run isn't part of this intent.

## Constraints

- **GOV-002.** Every protected change, the skill included, goes under
  `proposals/202612230851TW/` for the owner to apply.
- **GOV-007.** One plan on one branch, `governance/agent-builder-skill`, because the
  change touches protected paths.
- **GOV-006.** If the proposal changes `governance/`, the plan writes and commits its
  `## Next session` section before the owner applies it.
- **COST-001.** Building the skill makes no paid-model call. The tests use the fake model
  and no network.
- **Comparable with the baseline.** Keep `design` and `orchestration` as phase labels.
  Start the skill's design session with "The purpose inputs are in
  docs/records/build-baseline/purpose-inputs.md." Compare build cost closely and design
  cost loosely, because the baseline's design session included a live interview. One
  run each is noisy, so trust only large differences, such as a phase costing twice as
  much. Take the figures from Loki events with the jq in the record's "Method", not from
  the dashboard.
- **Code style in `AGENTS.md`:** the smallest restructure that gives slices and per-step
  loading. The skill adds no options, templates or generators of its own.
- **`/grill-me` is a technique to follow, not a file to copy.** Its page publishes no
  prompt and states no licence. The skill writes its own interview instructions, and
  names the technique with a link.
- **The user-level `handoff` skill** (`~/.claude/skills/handoff`) is outside the repo.
  Pointing it at the new handoff place is the owner's edit.

## Open questions

1. **What is the skill called, and how is it split?**
   *Recommendation:* `.claude/skills/agent-builder/`. `SKILL.md` holds the flow, "Rules
   for the run" and the stop conditions. Reference files: `design.md`, `slice.md` (the
   per-tool step), one file per shared step, and `after-the-run.md`. The two example
   profiles become one reference file, read only during the interview.
2. **Does `agent_governance.md` stay, and what does it hold?**
   *Recommendation:* keep it, as the requirements only. It holds what the product agent
   must satisfy, and nothing about how to build it. The skill holds the process.
   - **What the file keeps:** for each control group A01–A05:
     - the goal and rule IDs
     - what must exist, such as `add_dependency` rejecting an unpinned version, or a
       sandbox with no credentials
     - the acceptance criteria
     - the ledger rows, and the evidence a control needs before it is proposed `active`
   - **What moves to the skill:** the prerequisites, how to run it, "Rules for the
     run", the design and build sessions, slice order, subagent use, the stop and ask
     rules, commits and trailers, the owner batch, "After the run", and the example
     profiles.
   - **Why:**
     - The process will keep changing to cut cost. The required controls should change
       only through governance review. One file holding both makes a restructure hard
       to tell from a cut.
     - The completeness test can check skill steps against requirement sections, and
       those sections against `rules.yaml`, so a control lost in the restructure is
       caught.
     - The file stays protected, and most references to it stay true.
     - A different builder, whether another skill or a person, builds against the same
       requirements.
   - **The governance hash still changes once.** `rules.yaml`'s header comment calls
     `(A0N)` "the phase … that builds" a control, and it becomes a control group. The
     plan's `## Next session` section handles the break at the apply.
   - **Risks:**
     - **Context cost.** If every step reads the whole file, part of the saving is lost,
       because cache reads drive the cost. Keep the file short, and have each step read
       only the sections it cites.
     - **Drift.** A step that restates a requirement drifts from it. The skill cites
       sections by ID and never copies them, and the completeness test checks the
       citations.
   - **Rejected: delete the file and put everything in the skill.** The required
     controls would then sit inside the process that is being tuned for cost, every
     reference to the file would move, and a completeness test would have nothing
     independent to check against.
3. **Which controls go in a slice, and which are shared steps?** Some of A01–A05 belong
   to one tool (`add_dependency` and DEP-001, a sandbox stage's checker). Others span
   all tools (the intent-first workflow, evals, the activation proposal).
   *Recommendation:* the spec maps every control A01–A05 builds today to a slice or a
   shared step, so none is lost. Order: the tree and profile check first, then one slice
   per tool, each ending with its checks green, then evals (A04) and activation (A05).
   Keep A01–A05 as the names of the control groups, the sections of
   `agent_governance.md`, so each `(A0N)` annotation in `governance/rules.yaml` still
   names one and only the header comment changes.
4. **Does each slice run in its own subagent, or inline in the session?**
   *Recommendation:* one fresh subagent per slice and per shared step, with the
   `verifier` after each, as now. The main thread's context grows across the whole
   build, and cache reads drive the cost, so work left inline costs more with each
   request. The baseline's verifiers ($0.09 each) are cheap enough to keep after every
   step. The spec checks this against the per-phase figures.
5. **Which `Phase:` labels does the skill's run use?** Slices don't map one-to-one to
   A01–A05.
   *Recommendation:* the orchestrator begins each subagent prompt with `Phase: <label>`:
   `slice-<tool>` for a slice and `A0N` for a shared step. `design` and `orchestration`
   stay fixed. Compare build and design totals with the baseline, and per-phase figures
   only where a step maps to one baseline part.
6. **How is each agent build named?** The handover suggests `governance/agent-<name>`.
   But a gate matching the prefix `governance/agent-` would also gate the existing
   `governance/agent-deployment` branch. Matching plans named `*-agent-*` would catch
   plan `202612061123TM-agent-deployment`.
   *Recommendation:* the branch is `governance/agent-build-<name>`, and the plan takes
   the usual `<UTC time><initials>` ID, with files `<ID>-agent-<name>.md` and proposals
   in `proposals/<ID>/`. The gate recognises the build session by the branch prefix
   alone. The spec checks why the gate also matches the active plan today, before
   dropping that condition.
7. **Where does a build session's handoff go?**
   *Recommendation:* `docs/execution-plans/handoffs/<plan ID>-<session>.md`. The edit
   gate already allows it with no active plan, so the hook doesn't change. It is
   committed on the build's branch, which makes it durable and reviewable in the pull
   request. The other option is a gitignored folder that the gate exempts. It keeps
   handoffs out of git, but needs a gate change and a `.gitignore` entry, and loses the
   handoff with the clone.
8. **Which step updates `README.md`?**
   *Recommendation:* the step that replaces the agent tree, with `README.md` on its file
   list. It rewrites the sections that describe the dice/prime sample and the local
   session command for the new agent.
9. **How does the measurement end?** The gate needs the launcher on a build branch, so
   post-build work there is measured too, and the launcher reuses the run's label.
   *Recommendation:* the build session's final report, after the last step's verifier,
   ends the run. The report tells the owner to start any later session on the branch
   with `scripts/build_session.sh build <run>-post`. The launcher's `[run]` argument
   already takes any label, so it doesn't change.
10. **Does the session gate recognise the skill's design session?** Its phrase today is
    "design session in …agent_governance.md", which won't be how a build starts once the
    skill runs it.
    *Recommendation:* yes. Replace the phrase with `/agent-builder design`, so a design
    session can't go unmeasured by mistake. The build session stays gated through its
    branch prefix. The spec checks that a skill invocation reaches the
    UserPromptSubmit hook as prompt text the gate can match.
11. **Where does the feature backlog live, and what does a row hold?**
    *Recommendation:* `docs/agent_feature_backlog.md`, one table for every agent, with
    these columns:
    - **Agent**
    - **Feature**
    - **Why**: the value to the user
    - **Source**: the interview, or the build step that found it
    - **Touches**: the tools and rule IDs it would add or change
    - **Branch**: `feature/<slug>`, or `governance/<slug>` if it adds a tool or changes
      `governance/` (GOV-007)

    It stays apart from `docs/agent_tech_debt_tracker.md`, because `AGENTS.md` admits a
    tracker row only when closing it adds real value now. A deferred feature is a
    choice to build it later, not a gap. `AGENTS.md` names the trackers, so a line for
    the backlog goes in the proposal.
12. **How does the grilling fit the fixed list of purpose inputs?**
    *Recommendation:* the list says what must be answered. The grilling decides the
    order, by what each answer depends on, and adds scope questions. For each candidate
    tool, output option or verification stage, it asks whether the MVP needs it to
    deliver the purpose. A "no" becomes a backlog row. The agent tree's fixed roles and
    the controls aren't up for grilling, because they are the production-ready floor.
13. **How does the grilling treat a purpose-inputs file?**
    *Recommendation:* an answer in the file counts as given, and the grilling asks only
    what's left. For the comparison run, `purpose-inputs.md` answers almost everything,
    so the run builds the baseline's agent, and the build costs stay comparable.