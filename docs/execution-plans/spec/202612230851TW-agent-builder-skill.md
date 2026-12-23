# Spec 202612230851TW: agent-builder-skill

Intent: [202612230851TW-agent-builder-skill](../intent/202612230851TW-agent-builder-skill.md)
Status: accepted 
Accepted by: Thomas Wilkinson, 2026-12-23

## Requirements

### The requirements file

1. **`docs/bootstrap-implementation/agent_governance.md` holds only what the product
   agent must satisfy.** It keeps:
   - an introduction saying what the file is, that the agent-builder skill is the build
     process, and that an MVP is production ready when it meets requirement 3
   - one `## A0N: <title>` section per control group, A01 to A05, each with its goal,
     its rule IDs, its acceptance criteria and its ledger rows
   - inside each group, numbered requirement sections headed `### A0N.k <title>`, as
     the table in "Design: what moves where" lists them
2. **It holds nothing about how to build.** Sessions, interviews, subagents, step order,
   commits and trailers, stop and ask rules, the owner batch, "After the run" and the
   example profiles all move to the skill. No requirement of today's file is dropped or
   changed in meaning. The table in "Design: what moves where" places each one.
3. **The production-ready floor.** The introduction defines an MVP as:
   - the smallest set of tools that delivers the agreed purpose and output
   - every A01–A05 requirement section that applies, met with evidence, or `deferred`
     to the owner batch with the exact command
   - every check passing, and deployable through `agent_deployment.md`

   Features beyond that are left out and logged (requirement 15). Controls never are.
4. **The file is at most 350 lines.**

### The skill

5. **`.claude/skills/agent-builder/SKILL.md`** has this frontmatter:
   - `name: agent-builder`
   - a `description` naming the two commands
   - `argument-hint: "<design|build> [purpose-inputs file]"`
   - `disable-model-invocation: true`, so only the owner starts it

   Its body is at most 300 lines. It holds, in this order:
   - the prerequisites and the flow
   - the rules for the run
   - `## Design session`: requirements 9 to 14, with the purpose-input table and the
     two example profiles
   - `## Build session`: requirements 16 to 22, with the step table
   - `## After the run`: the owner's steps after the build

   It reads `$0`: `design` follows "Design session", `build` follows "Build session",
   and anything else prints the usage line and stops.
6. **One reference file, `step.md`,** in the same folder, holds what every step's
   subagent does. It is at most 60 lines. The subagents read it and their cited
   requirement sections, never `SKILL.md`, so they skip the orchestrator's text.
7. **The skill cites requirements and never restates them.** Where a skill file needs a
   requirement, it names the section ID, such as `A02.3`. It never copies a
   requirement's text or acceptance criteria.
8. **Every requirement section is cited by the skill.** Each `A0N.k` section in
   `agent_governance.md` is cited at least once in `SKILL.md`: in "Design session", or
   in the build's step table.

### The design session

9. **Start.** `/agent-builder design`, on `main`, from a session started with
   `scripts/build_session.sh design`. A second argument names a purpose-inputs file.
10. **The agent's names.** The interview's first round agrees the purpose, the output
    and a short agent name: lowercase words joined by hyphens. Then the session:
    - stops and asks if `governance/agent-build-<name>` already exists, unless it is
      resuming that design
    - creates that branch from `main`
    - takes a plan ID the way the `intent` skill does: UTC time now plus the author's
      initials
    - names the agent's documents `docs/execution-plans/{intent,spec}/<ID>-agent-<name>.md`
      and `docs/execution-plans/plan/active/<ID>-agent-<name>.md`, and its proposals
      `proposals/<ID>/`. Every commit carries `Plan: <ID>`.
11. **The interview grills to an MVP**, following the technique of
    [`/grill-me`](https://www.aihero.dev/skills-grill-me), in the skill's own wording:
    - It asks in rounds. A round holds only the inputs whose prerequisites are
      answered, from the purpose-input table. It asks one question at a time, each
      with what the input controls, a recommendation and why, and the main
      alternatives.
    - For each candidate tool, output option and verification stage, it asks whether
      the MVP needs it to deliver the purpose, and recommends the smaller answer.
    - The agent tree's fixed roles and the A01–A05 requirements aren't open to
      question.
    - "I don't know" becomes an open question, and the steps that depend on it are
      `blocked`. A recommendation isn't an answer until the owner accepts it.
    - It ends when no question is left, with one summary of every answer and every
      feature left out, for the owner to confirm.
    - It runs outside plan mode. Plan mode starts at the plan (requirement 13).
12. **A purpose-inputs file.** An answer in the file counts as given. The interview asks
    only what the file leaves open, and the summary still shows every answer.
13. **The documents.** The session writes, from the templates, stopping after the intent
    and again after the spec until the owner accepts each:
    - the intent: the confirmed answers, the MVP scope, the paid-model approval and the
      open questions
    - the spec: what today's A00 spec fixes, with the file list given for each build
      step instead of each part. Its "Policies checked" names every rule ID that
      `agent_governance.md` cites.
    - the plan, in plan mode: the plan ID, those rule IDs, `scope_paths` (the union of
      the step file lists, plus `proposals/<ID>/**`, `docs/execution-plans/**` and
      `docs/agent_feature_backlog.md`), and a checklist of the build steps with their
      acceptance criteria
14. **First proposal and commit.** As today: the profile, the allowlists, `tools.yaml`
    meeting `A01.1`, and the settings with an `ask` rule per paid command, under
    `proposals/<ID>/`. The intent, spec, plan, backlog rows and first proposal go in one
    commit, with the trailer `Phase: design` (requirement 32). The session then stops
    and tells the owner the apply command and the next command, `/agent-builder build`.

### The feature backlog

15. **`docs/agent_feature_backlog.md`**, new, holds one table with the columns Agent,
    Feature, Why, Source, Touches and Branch:
    - **Source** is `interview`, or the build step that found it.
    - **Touches** names the tools and rule IDs the feature would add or change.
    - **Branch** is `feature/<slug>`, or `governance/<slug>` when the feature adds a tool
      or changes `governance/` (GOV-007).

    The design session adds a row for each feature the interview leaves out. A build
    step adds a row for each addition it finds useful that the spec doesn't name, and
    doesn't build it. A gap in what the MVP does build still goes to
    `docs/agent_tech_debt_tracker.md`.

### The build session

16. **Start.** `/agent-builder build`, from a session started with
    `scripts/build_session.sh build`.
17. **Start checks**, made by the session before anything else. If one
    fails, it stops, and names the missing step and the command that does it:
    1. The branch matches `governance/agent-build-*`.
    2. The agent's intent and spec both have `Status: accepted` and a filled-in
       `Accepted by:`.
    3. Exactly one plan is in `docs/execution-plans/plan/active/`, and its name ends in
       `-agent-<name>.md` for this branch's `<name>`.
    4. `proposals/<ID>/` doesn't exist, and `governance/tools.yaml` has an entry for
       every tool the agent's spec names.

    Then it makes today's hook check, unchanged.
18. **Steps, in this order.** The step table gives each step's label and the
    sections it cites (see "Design: the step order"):
    1. `skeleton`
    2. `A02`
    3. `slice-<tool>`, one for each of the spec's purpose tools, in the spec's order
    4. `A04`
    5. `A05`
19. **The first slice runs the agent end to end.** Its file list includes one fake-model
    test of a whole request: propose, approve, the executor's tool, `run_verify` with
    the sandbox mocked, then the reviewer. Each later slice extends that test with its
    tool.
20. **One fresh subagent per step.** The orchestrator starts a `general-purpose`
    subagent whose prompt begins with the line `Phase: <label>`. The rest of the prompt
    names the step, the plan, the spec, the sections the step cites and `step.md`, and
    nothing else. After each step, it calls the `verifier` subagent with a prompt that
    begins with the same `Phase:` line. It runs one step at a time. Retries, stops to
    ask and Proof work as they do today.
21. **The final report ends the work, and the exit ends the run.** After the `A05`
    verifier, the orchestrator gives the final report, and ends it with these two lines,
    where `<run>` is this run's label:
    - "Exit this session now to end the run. The launcher then writes
      `docs/records/builds/<run>.md`." Work done in the session before it exits counts
      toward the run (requirement 34).
    - "Start any later session on this branch with `scripts/build_session.sh build
      <run>-post`."
22. **Handoffs.** A session that writes a handoff writes it to
    `docs/execution-plans/handoffs/<plan ID>-<design|build>.md`, and commits it on the
    branch. A handoff holds where the work stands, the decisions, the commits and any
    figures. It holds no prompt or reply text, no transcript excerpts, no raw telemetry
    rows and no personal fields such as `user_email`, `user_id` or `organization_id`,
    because it is pushed with the branch (DATA-001).
23. **The step that replaces the agent tree updates `README.md`.** `skeleton`'s file
    list includes `README.md`. It rewrites the sections that describe the dice/prime
    sample and its local session command, so they describe the new agent.

### The gate

24. **`governance_gate.sh` recognises the skill's sessions:**
    - **Design:** the prompt contains `/agent-builder design` anywhere, case ignored,
      matched by `(^|[[:space:]])/agent-builder[[:space:]]+design\b`. Matching anywhere
      allows for the IDE putting the open file's path before the command.
    - **Build:** the current branch matches `governance/agent-build-*`.

    The old phrase, `design session in .*agent_governance\.md`, the branch
    `governance/agent-purpose` and the `A00-*` plan condition are removed. What the gate
    does for those sessions doesn't change.

### Protection and references

25. **The skill is protected:**
    - `AGENTS.md`'s protected paths gain `.claude/skills/agent-builder/`.
    - `.claude/settings.json` gains `Edit(/.claude/skills/agent-builder/**)` in `deny`,
      and `./.claude/skills/agent-builder` in `sandbox.filesystem.denyWrite`.
    - `.githooks/check_branch.sh`'s `protected` list gains `.claude/skills/agent-builder`.
    - `.github/workflows/governance.yml`'s protected-path diff gains it.
    - `README.md`'s and `project_governance.md`'s lists of protected paths gain it.

    `.github/CODEOWNERS` already covers it through `/.claude/`, so it doesn't change.
26. **References follow the split.** Those about running the build name
    `/agent-builder`: `README.md` sections 5 and 6, `observability/README.md`,
    `scripts/build_session.sh`'s comment, `governance_gate.sh`'s comments, and the
    "run this next" lines of `project_governance.md` and `agent_deployment.md`. Those
    about the controls keep naming `agent_governance.md`.
27. **`governance/rules.yaml`'s header comment** says `(A0N)` names "the control group in
    docs/bootstrap-implementation/agent_governance.md" that a planned control belongs
    to. `project_governance.md`'s copy of that comment changes to match. No rule
    changes.
28. **`AGENTS.md`** names the feature backlog next to the tech-debt trackers, in its
    working rules and in its layout.

### Tests

29. **A new free test, `tests/governance/test_agent_builder.py`**, reads the skill and
    `agent_governance.md` from `AGENT_BUILDER_ROOT` (default: the repo root), so it can
    run against `proposals/202612230851TW/` before the apply. It checks that:
    - every `(A0N)` in `governance/rules.yaml` has an `## A0N` section in
      `agent_governance.md`
    - every `A0N.k` section is cited by `SKILL.md`
    - every `A0N.k` that `SKILL.md` or `step.md` cites exists
    - `step.md` exists in the skill's folder
    - `SKILL.md` has `disable-model-invocation: true`, and is at most 300 lines
    - `step.md` is at most 60 lines, and `agent_governance.md` at most 350
30. **`tests/governance/test_hooks.py`'s gate cases change**, in their own commit:
    - **Gated:** `/agent-builder design`, the same in capitals, the same after an
      IDE-style file prefix, the same with a purpose-inputs path, and any prompt on
      `governance/agent-build-csv-report`.
    - **Not gated:** the branches `main`, `governance/agent-purpose` and
      `governance/agent-deployment`, an active plan named
      `202612061123TM-agent-deployment.md`, and the prompts "Summarise
      agent_governance.md." and "Build plan 0001.".
31. **`tests/governance/test_settings.py` and `test_hooks.py`'s branch-check tests**
    cover the new protected path with no change, because they parse `AGENTS.md`'s list.

### Measurement for later builds

32. **Every commit carries its phase.** A step's commit carries the trailer
    `Phase: <label>`, with the step's label, after `Governance:` and `Plan:`. The design
    session's commit carries `Phase: design`, and the orchestrator's own commits
    `Phase: orchestration`. `.githooks/check_trailers.sh` checks only `Governance:` and
    `Plan:`, so it doesn't change. `git log` then gives each step's commits, files and
    lines.
33. **A file-records hook, `.claude/hooks/build_files.sh`,** runs on PostToolUse for
    `Read`, `Write` and `Edit`:
    - It does nothing unless `BUILD_TELEMETRY_RUN` is set and isn't `none`.
    - It appends one line to `output/build-telemetry/files.jsonl`:
      `{time, session_id, tool_use_id, tool, path}`.
    - `path` is normalised and relative to the repo. A path outside the repo is written
      as `<outside>`.
    - It writes nothing else from its input: no file content, no edit strings and no
      tool result.
    - It prints nothing, always exits 0, and skips the record on any failure.

    `.claude/settings.json` wires it with the matcher `Read|Write|Edit`. Bytes, success
    and the subagent come from Loki's `tool_result` event, joined on `tool_use_id`, so
    the hook doesn't record them.
34. **`scripts/build_report.py <run>`** writes `docs/records/builds/<run>.md`. The
    launcher runs it when a measured session exits, and the owner can run it by hand.
    - **The launcher runs `claude` and waits,** instead of `exec`ing it. When `claude`
      exits, and the session was measured (its marker isn't `none`), the launcher:
      1. waits 10 seconds, so the collector passes the session's last events to Loki
      2. runs `.venv/bin/python scripts/build_report.py <run>`
      3. exits with `claude`'s own exit status, whatever the report did

      If the report fails, for example because Loki doesn't answer, the launcher prints
      its error and the command to run again. It runs on every exit, so after a
      relaunch the file is rewritten with the run so far, and the last exit leaves the
      whole run.
    - **The owner commits it.** `SKILL.md`'s "After the run" puts
      `docs/records/builds/<run>.md` in the commit that applies the final proposal.
    - **It fetches** the run's events from Loki at `127.0.0.1:3100`, with the query
      `{service_name="claude-code"} | build_run="<run>"`. It goes one hour at a time,
      from the run's first launch in `runs.jsonl` to now, and no further back than
      `retention_days`. If an hour returns the 5,000-event limit, it stops and says the
      hour may be cut short, rather than report low figures.
    - **It also reads** `output/build-telemetry/phases.jsonl` and `files.jsonl`, and the
      branch's commits since `main`, with their `Phase:` trailers and line counts.
    - **A `summarise` function** turns those inputs into the report's tables, with no
      network:
      - **By session** (design, build): requests, cost, input, output, cache-read and
        cache-creation tokens (5-minute and 1-hour apart), and the first and last
        request times
      - **By phase:** label, agent type, subagents started (more than one for a label
        means a retry), requests, cost and minutes
      - **By file:** the 20 paths with the most bytes read, with their reads, writes,
        bytes read and phases
      - **Design milestones:** when the agent's intent, spec, plan and first proposal
        were first written
      - **Waits:** your prompts, and the permission prompts you answered, per session
      - **Commits by phase:** commits, files changed, and lines added and removed
      - **Tool failures** by tool name

      Where an input has no rows for the run, such as `files.jsonl` on another
      machine, the report says so in place of that table.
    - **It holds no prompt or reply text,** no session or agent IDs and no personal
      fields. It reads only the fields its tables need.
    - It uses the standard library only.
35. **`observability/README.md`**'s "Telemetry from build sessions" gains the `Phase:`
    trailer, the file records and the report.
36. **New free tests:**
    - **`tests/governance/test_build_files.py`,** reading the hook from `HOOKS_DIR` as
      `test_build_phase.py` does. It checks that:
      - a measured Read, Write and Edit each write their record
      - nothing is written when the marker is unset or `none`
      - a path outside the repo becomes `<outside>`
      - a string planted in the file content, the edit strings and the tool result never
        reaches `files.jsonl`
      - bad input exits 0 and prints nothing
    - **`tests/governance/test_build_report.py`.** It runs `summarise` on the committed
      baseline exports in `docs/records/build-baseline/telemetry/`, and checks that the
      results reproduce the baseline record: 535 requests and $30.66 for everything
      labelled `baseline`, the design session's $5.69, and the phase rows, such as A03
      at $5.11 over 13.0 minutes. The baseline has no file records, so it also checks
      that the file table says so. And it checks that no session ID, `user_email` or
      prompt field appears in the output.
    - **`test_settings.py`:** the new hook is wired on PostToolUse with
      `Read|Write|Edit`.
    - **`tests/governance/test_build_session.py`,** with stub `claude`, `sleep` and
      `.venv/bin/python` on the path, as its fixture already stubs `claude` and `curl`.
      It checks that:
      - a measured session's exit runs the report with the run's label
      - a `--no-collector` session's exit doesn't
      - the launcher exits with `claude`'s status, whether the report passes or fails
    - **`test_hooks.py`:** `check_trailers.sh` accepts a commit with a `Phase:` trailer.

### Owner check (deferred)

37. After the apply, in a new session:
    - `/agent-builder` shows in the `/` menu with its argument hint
    - `/agent-builder foo` prints the usage line
    - `/agent-builder build` on `main` stops at start check 1
    - in a measured session, one Read writes a `files.jsonl` line whose `tool_use_id`
      matches a `tool_result` event in Loki
    - exiting that session writes `docs/records/builds/<run>.md`, and its figures
      include the session's last request
    - `scripts/build_report.py baseline` reproduces the baseline record's figures, while
      Loki still holds the run. Its events date from 2026-12-11, so that's before about
      2027-01-10.

    None of these needs a paid call beyond the session itself.

## Design

### What moves where

| Today's file | New place |
| --- | --- |
| Opening paragraph | `agent_governance.md` introduction, with the MVP definition |
| Purpose and prerequisites, owner batch | `SKILL.md` |
| How to run this file | `SKILL.md` flow |
| Rules for the run, Build the simplest working version, When a part can't finish | `SKILL.md`, with features sent to the backlog |
| 1. Purpose interview | `SKILL.md` "Design session": the grilling and the input table |
| The agent tree | `A03.2 The agent tree` |
| 2. Intent, spec and plan A00 | `SKILL.md` "Design session" |
| The minimums | `A02.5 Fixtures`, `A04.1 Eval cases`, `A03.1 Output specs` |
| 3. First proposal: `tools.yaml` entries, framework tools, ADK facts | `A01.1 Tool entries` |
| 3. First proposal: which files, the commit | `SKILL.md` "Design session" |
| Build session | `SKILL.md` "Build session" |
| Each part's subagent | `step.md` |
| A01 Build 1 and 2 | `A01.2 add_dependency`, `A01.3 Profile check` |
| A02 Build 1 to 6 | `A02.1 Stages and image`, `A02.2 verify.sh and the gate`, `A02.3 Isolation`, `A02.4 run_verify`, `A02.5 Fixtures`, `A02.6 Stage unit tests` |
| A03 Build 1 to 6 | `A03.1 Output specs`, `A03.3 Intent approval`, `A03.4 After run_verify`, `A03.5 The reviewer`, `A03.6 Run record and one work item`, `A03.7 ARCHITECTURE.md`, each with its tests |
| A04 Build 1 to 4 | `A04.1 Eval cases`, `A04.2 Pass-rate script`, `A04.3 Evals workflow`, `A04.4 Intent telemetry` |
| A05 Build 1 to 3, 5, 6 | `A05.1 Quality score`, `A05.2 Security readiness`, `A05.3 CodeGuard row`, `A05.4 Ledger and activation proposal` |
| A05 Build 4 and 7 (run everything, close the plan) | `SKILL.md` "Build session" |
| Each part's acceptance criteria and ledger | Kept in its `## A0N` group |
| After the run | `SKILL.md` "After the run". A follow-up plan takes its own ID on its own branch, started from a backlog row. The `A02a` naming goes. |
| Appendices A and B | `SKILL.md` "Design session" |

### The step order

| Step | Phase label | Cites | Why here |
| --- | --- | --- | --- |
| `skeleton` | `skeleton` | `A01.3`, `A03.1`, `A03.2`, `A03.3`, `A03.5`, `A03.6` (one work item), `A03.7` | It replaces the tree, so `README.md` changes here. Every later step needs the planner, the approval and the executor's input schema. |
| `A02` | `A02` | `A02.1`–`A02.6`, `A03.4`, `A03.6` (run record) | No output is delivered without the gate (VER-001), so the gate and its handling come before any tool that produces output. |
| `slice-<tool>` | `slice-<tool>` | `A01.1` for its entry, `A01.2` for `add_dependency`, plus what the spec gives the tool | One tool, its tests, its ledger rows and its part of the end-to-end test, together. |
| `A04` | `A04` | `A04.1`–`A04.4` | Evals and intent telemetry span every tool, so they come after the last slice. |
| `A05` | `A05` | `A05.1`–`A05.4` | Activation needs every other result. |

The design session cites `A01.1` for the first proposal, and the baseline's
purpose-inputs agent has no `add_dependency`, so `A01.2` is cited only where it
applies. Requirement 8 is still met, because the step table's slice row cites it.

**The baseline behind it.** A03 was the costliest part ($5.11 in 13 minutes). Here its
work splits across `skeleton`, `A02` and the slices, so no single step carries the whole
tree and workflow in its context. A01 was $0.48, which is roughly the fixed cost of a
subagent reading its inputs. It folds into `skeleton` and the slices, rather than
costing its own subagent. `A02`, `A04` and `A05` keep their labels, so they compare
with the baseline directly. `skeleton` plus the slices compare with A01 plus A03
($5.59).

### Why two files

A file earns its place only if it keeps text out of many requests, because the baseline's
cost follows what each request re-reads. These estimates take tokens as characters ÷ 4:

- **`step.md` earns it.** About 300 of the build's 380 requests are the step
  subagents'. Today a part can read the whole 648-line file (about 8.7k tokens).
  Reading `step.md` and its cited sections instead saves up to about 6k tokens a
  request: up to 1.8M of the build's 39.3M cache-read tokens, or about 5%. The baseline
  doesn't record which files each subagent read, so 5% is an upper bound.
- **Separate design and build files don't.** The design text is about 2.5k tokens.
  Carried through the build session's 61 main-thread requests, it costs about 150k
  tokens, 0.4% of the build. The design session reads its own text whatever the split.
- **A separate input table or "After the run" doesn't.** The design session always
  interviews, so it would always read the table. "After the run" is read once, at the
  final report.

### Measurement for later builds

The owner asked for this on 2026-12-23, so that later builds show where savings are.
The intent asks only that a run be measured the way the baseline was.

The baseline's events already record, for every request, the cost, tokens, model,
duration and cache writes by lifetime. For every tool call, they record the name,
success, duration and sizes, and for every permission decision, who made it. Three gaps
remain, and requirements 32 to 34 close them:

| Gap | Seen in the baseline | Closed by |
| --- | --- | --- |
| Which files are read | 44 reads in the design session and the build's first hour returned about 490 KB, roughly 120k tokens. Nothing says which files. | The file-records hook (33), joined to `tool_result` on `tool_use_id` |
| What each step produced | Cost per phase, but no files, lines or commits | The `Phase:` trailer (32) |
| How long the data lasts | Loki keeps `retention_days` (30). The baseline survives only because it was exported by hand. | The report (34), committed with the build |

The file records also give the design session's milestones, so its single `design`
figure splits into interview, intent, spec, plan and proposal.

### Why the gate changes like this

- **Design.** The hooks reference says UserPromptSubmit gets a typed skill command as
  typed, not expanded, and that the IDE can put the open file's path or selection first.
  So the gate matches the command anywhere in the prompt.
- **Build.** Under GOV-007, the agent's plan lives only on its branch, so the branch
  identifies the session. The `A00-*` plan condition can't carry over: plan IDs are now
  timestamps, and a name match on `*-agent-*` would also catch
  `202612061123TM-agent-deployment`. The prefix `governance/agent-build-` avoids the
  existing `governance/agent-deployment` branch.
- **A session the gate misses.** Start check 1 refuses a build off a
  `governance/agent-build-*` branch. So an unmeasured build is one the skill won't run
  anyway.

### The intent's open questions

| # | Settled as |
| --- | --- |
| 1 | `.claude/skills/agent-builder/`, with `SKILL.md` and one reference file, `step.md` (requirements 5 and 6). See "Why two files". |
| 2 | Accepted in the intent: the split (requirements 1 to 4, 27). |
| 3 | The step order above. |
| 4 | One subagent per step (requirement 20). |
| 5 | `skeleton`, `A02`, `slice-<tool>`, `A04`, `A05`. `build_phase.sh` already reads them unchanged: its label pattern allows 1 to 40 characters of `A-Z a-z 0-9 . _ -`. |
| 6 | `governance/agent-build-<name>`, a timestamp plan ID, and a branch-only gate (requirements 10, 24). |
| 7 | `docs/execution-plans/handoffs/` (requirement 22). |
| 8 | `skeleton` (requirement 23). |
| 9 | The final report and `<run>-post` (requirement 21). |
| 10 | Yes, matched as requirement 24 says. |
| 11 | `docs/agent_feature_backlog.md` (requirement 15). |
| 12 | Requirement 11. |
| 13 | Requirement 12. |

### Options rejected

- **A reference file per shared step.** The requirements already sit in
  `agent_governance.md`'s sections. A step file would restate them, or be one line long.
- **Separate files for the design session, the build session, the input table and
  "After the run".** See "Why two files": together they would save under 1% of a
  build, for four more files to protect, cite and test.
- **Making measurement optional,** with the launcher as a flag. The owner wants every
  build measured, so the gate keeps requiring the launcher.
- **`OTEL_LOG_TOOL_DETAILS` for file paths.** It would put every tool's parameters into
  Loki, Bash commands and edit contents among them. Spec 202612042212TW keeps content
  out, and the hook records only the path.
- **The build session writing its own report.** That work would sit under the run's
  label and inflate its cost. It would also need `allowed_domains` for Loki from inside
  the sandbox. The launcher needs neither: it runs in the owner's terminal and calls no
  model.
- **A SessionEnd hook writing the report.** It would run while Claude Code is still
  shutting down, before its last events are exported, and under a hook timeout. The
  launcher runs after the process has gone.
- **The owner running the report by hand.** Nothing would remind the owner within the 30
  days, and a missed run loses its figures. Running it by hand stays possible, for a
  rerun.
- **Committing the raw events, as the baseline did.** It's megabytes per run, and the
  baseline needed its personal fields stripped by hand. The totals are what a
  comparison uses.
- **Prometheus as the source.** Its counters reset when a session relaunches, which put
  the baseline's build $2.08 low.
- **The design session calling `/intent` and `/spec`.** It would add `spec-security`'s
  cost to every design, which the baseline didn't pay. It would also make those
  unprotected skills part of the build process. The design session writes from the
  templates, as today.
- **Matching the build session by plan name.** See "Why the gate changes like this".
- **The UserPromptExpansion hook event for the design match.** UserPromptSubmit already
  sees the typed command, and the gate already runs on it. A new event would mean new
  wiring in the settings and a new test, for no gain.
- **Protecting all of `.claude/skills/`.** The intent covers this skill. The others are
  a separate question (concern 7).
- **Slices in parallel.** Steps commit in turn on one branch, and the verifier checks
  each commit. Running them in parallel would race those commits and the ledger.
- **A gitignored handoff folder.** It would need a gate exemption and a `.gitignore`
  entry, and the handoff would be lost with the clone.
- **Deferred features in the tech-debt tracker.** `AGENTS.md` admits a row there only
  when closing it adds value now. A deferred feature is a choice, not a gap.

### Files

| File | Change | Protected |
| --- | --- | --- |
| `.claude/skills/agent-builder/SKILL.md`, `step.md` | New | Yes, from this change |
| `docs/bootstrap-implementation/agent_governance.md` | Cut to the requirements | Yes |
| `docs/bootstrap-implementation/project_governance.md`, `agent_deployment.md` | References, protected-path lists, the rules.yaml comment copy | Yes |
| `governance/rules.yaml` | Header comment only | Yes, and it changes the hash |
| `AGENTS.md` | Protected path, backlog | Yes |
| `.claude/settings.json` | Deny rule, sandbox entry, file-records hook | Yes |
| `.claude/hooks/governance_gate.sh` | Design and build match, comments | Yes |
| `.githooks/check_branch.sh` | Protected list | Yes |
| `.github/workflows/governance.yml` | Protected-path diff | Yes |
| `.claude/hooks/build_files.sh` | New | Yes |
| `docs/agent_feature_backlog.md` | New | No |
| `scripts/build_report.py` | New | No |
| `tests/governance/test_build_files.py`, `test_build_report.py` | New | No |
| `tests/governance/test_settings.py` | The new hook's wiring case | No |
| `README.md` | References | No |
| `scripts/build_session.sh` | Writes the report on exit (34), and its comment | No |
| `tests/governance/test_build_session.py` | The report-on-exit cases | No |
| `observability/README.md` | References, and requirement 35 | No |
| `tests/governance/test_agent_builder.py` | New | No |
| `tests/governance/test_hooks.py` | Gate cases, and the `Phase:` trailer case | No |

Every protected file goes under `proposals/202612230851TW/` at the same relative path.

## Out of scope

- **The skill's comparison run,** and its record beside the baseline. That's a later
  plan, made when the owner chooses. Every build is measured, but no build compares
  itself with the baseline.
- **`app/`.** This change builds no agent.
- **Other skills' protection,** the dashboard and `build_phase.sh`. The launcher
  changes only as requirement 34 says.
- **The user-level `handoff` skill.** Pointing it at `docs/execution-plans/handoffs/` is
  the owner's edit.
- **Deleting the old local `governance/agent-purpose` branch.** The owner does it before
  the comparison run.

## Policies checked

### spec-security

Report on the draft, 2026-12-23, run again after requirements 32 to 37 were added.
The DATA-001 fix is applied in requirement 22.

- DATA-001: requirement 22 committed handoffs to the branch, which is pushed to GitHub,
  and GitHub isn't in `governance/allowlists/services.yaml` as a place for sessions. A
  handoff that quoted prompts, transcripts or telemetry rows would send session data
  there. Telemetry rows held `user_email`, `user_id` and `organization_id` until plan
  202612222048TW. Fix: a handoff holds status, decisions, commits and figures, and no
  prompt or reply text, transcript excerpts, raw telemetry rows or personal fields.
  The telemetry the launcher sends is unchanged. The file-records hook (33) writes only
  repo-relative paths, to gitignored `output/`, and never file content. The report
  (34) is committed and pushed, so it holds totals and repo paths only: no prompt or
  reply text, no session or agent IDs and no personal fields, and it reads only the
  fields its tables need. Its only network call is to Loki on `127.0.0.1:3100`, the
  allowlisted `telemetry_exporters` back end. No finding.
- SEC-002: no finding. The report's Loki query needs no credential. No credential's
  source changes, and `A02.3` keeps credentials in
  the harness, unchanged. The secrets stage of `verify.sh` is planned (A02), and the
  spec doesn't rely on it.
- SBX-001: no finding. `A02.1` to `A02.3` move unchanged. The control is planned (A02),
  and the spec doesn't rely on it.
- TOOL-001: no finding. `A01.1` keeps an entry for every tool, the framework's
  included, and the first proposal still comes before any code.
- DEP-001: no finding. The change adds no library, tool, action or service, and the
  report uses the standard library only. `/grill-me`
  is followed as a technique, and nothing is installed or fetched at run time. `A01.2`
  moves unchanged. Its runtime control is planned (A01).
- SEC-001: no finding. Nothing reads a `.env` file.

Not touched: FS-001.

### governance/rules.yaml

- **GOV-002.** Every protected file goes under `proposals/202612230851TW/` for the owner
  to apply. The skill becomes a protected path in all five places that enforce or
  report the list (requirement 25), so moving the build process into
  `.claude/skills/` doesn't weaken GOV-002.
- **GOV-003.** No rule is added, removed or changed. Only `rules.yaml`'s header comment
  changes.
- **GOV-004.** Every commit carries the `Governance:` and `Plan: 202612230851TW`
  trailers. The skill keeps the trailers for the agent's own commits, with its plan ID.
- **GOV-006.** The apply changes `governance/` (the header comment), so the hash
  changes. Before handing over the proposal, the plan writes and commits its `## Next
  session` section.
- **GOV-007.** This change runs on `governance/agent-builder-skill`. Each agent build
  gets its own `governance/agent-build-<name>` branch, and changes `governance/` through
  its first proposal.
- **SCOPE-001 and SCOPE-002.** The plan's `scope_paths` are the files table, plus
  `proposals/202612230851TW/**` and `docs/execution-plans/**`. An agent's plan gets the
  step file lists plus the backlog (requirement 13).
- **COST-001.** Building the skill makes no paid-model call. The new and changed tests
  are free. The paid-command `ask` rules and `branch_guard.sh` don't change. The
  owner's checks in requirement 37 run inside an ordinary session or the owner's
  terminal. The report reads Loki, not a model, and the launcher runs it after the
  session has gone, so it adds nothing to the run's cost.
- **EVID-001.** The raw events still stay in Loki for `retention_days`. The report adds
  a durable summary beside them and replaces nothing, so no evidence is summarised away
  within the retention period. The `Phase:` trailer adds to the GOV-004 trailers and
  removes none.
- **TOOL-001, SPEC-001, FS-001, SBX-001, VER-001, REV-001, DEP-001, MODEL-001,
  OBS-001, QUAL-001, EVID-001 and DATA-001, for the agent.** Their requirements stay in
  `agent_governance.md`, unchanged in meaning (requirement 2). The new test fails if a
  group loses its section, or if the skill stops citing one (requirement 29).
- **SEC-001.** Nothing reads a `.env` file.

### docs/records/security.md

No secrets or access change. The telemetry the launcher sends is unchanged. Two new
records hold build data: `files.jsonl`, local and gitignored, with repo paths only, and
`docs/records/builds/<run>.md`, committed, with totals and repo paths only (DATA-001
above).

### app/AGENTS.md

`app/` doesn't change.

## Concerns

1. **Slices may cost more, not less.** Five parts become four shared steps plus one per
   purpose tool. That's seven subagents for the baseline's agent with three purpose
   tools, each re-reading the rules, plan, spec and `step.md`. A01's $0.48 suggests a
   subagent's fixed cost is around half a dollar. Smaller per-step context is the
   expected saving, but only the comparison run shows which effect wins. Trust only a
   large difference.
2. **Only some phases compare directly.** `A02`, `A04` and `A05` match the baseline's
   parts. `skeleton` plus the slices match A01 plus A03 only as a sum. Build-session
   totals are the main comparison.
3. **With `purpose-inputs.md`, the grilling has little to ask.** So the comparison run
   barely tests the interview, and its MVP scoping is tested only on a new agent.
4. **Restating is caught by review, not by the test.** The test checks citations, not
   copied text. A skill file that paraphrases a requirement passes it.
5. **Doc facts from a summarised fetch.** The UserPromptSubmit `prompt` field, the IDE
   prefix, `disable-model-invocation`, `$0` and the 500-line guidance come from a
   model's summary of the Claude Code docs. The plan's first step checks them against
   the installed Claude Code.
6. **The design match is broad.** A prompt that only mentions `/agent-builder design`,
   such as "what does `/agent-builder design` do?", is gated and needs the launcher. That
   over-gates, but never lets a design through unmeasured.
7. **The other repo skills stay unprotected.** `intent`, `spec`, `spec-security`,
   `governance-check` and `adk-review` are outside the protected list. Claude Code's
   sandbox refuses shell writes to `.claude/skills/`, but no repo rule stops an Edit.
   The skill doesn't depend on them (see "Options rejected"). Whether to protect them is
   a separate governance change.
8. **`disable-model-invocation` also stops subagents preloading the skill.** Subagents
   don't load the skill. The orchestrator names `step.md` and the sections by path, so
   they read those files directly.
9. **More hook-input facts to check.** The file-records hook assumes PostToolUse input
   carries `tool_use_id`, `session_id` and `tool_input.file_path`, and that Loki's
   `tool_result` carries the same `tool_use_id`. The export shows the latter. The plan's
   first step checks the hook input against the installed Claude Code. If `tool_use_id`
   is missing, the join falls back to the session and the nearest time.
10. **The report runs on the build's machine.** `phases.jsonl` and `files.jsonl` are local
    files. A report run elsewhere, or after `output/` is cleared, has Loki's figures but
    no phases or files. It says so in place of those tables, rather than leaving them
    out silently.
11. **The run ends at the exit, not at the final report.** Anything done in the build
    session after its final report, before the owner exits, counts toward the run. The
    final report says to exit straight away. The 10-second wait is a guess at how long
    the collector takes to pass on the last events. The owner check confirms the last
    request is included, and the plan's first step can set the wait from what it
    finds.
12. **This goes beyond the accepted intent.** The intent asks only that a run be
    measured as the baseline was. Requirements 32 to 37 were added at the owner's
    request on 2026-12-23, in this spec. If the owner wants the intent to say so, that's
    the owner's edit, because the intent is accepted.
13. **A busy hour can hit Loki's 5,000-event limit.** The baseline's largest hour held
    2,111 events. The report stops rather than under-count, and the fix is a smaller
    window, which the plan can add only if a run needs it.
