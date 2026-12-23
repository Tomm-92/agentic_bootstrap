---
id: '202612230851TW'
rules: [GOV-002, GOV-003, GOV-004, GOV-006, GOV-007, SCOPE-001, SCOPE-002, COST-001, EVID-001, DATA-001, DEP-001, SEC-001, SEC-002, TOOL-001]
scope_paths:
  - docs/agent_feature_backlog.md
  - README.md
  - observability/README.md
  - scripts/build_session.sh
  - scripts/build_report.py
  - tests/governance/test_agent_builder.py
  - tests/governance/test_build_files.py
  - tests/governance/test_build_report.py
  - tests/governance/test_build_session.py
  - tests/governance/test_hooks.py
  - tests/governance/test_settings.py
  - proposals/202612230851TW/**
  - docs/execution-plans/**
---

# Plan 202612230851TW: agent-builder-skill

## Context

`agent_governance.md` builds the product agent from one 648-line file, in
phase-by-control order. The baseline run cost $23.96. Cache reads drove that cost, and
the run left four loose ends. The owner accepted the intent and spec on 2026-12-23. The
change has three parts:

- **The split.** `agent_governance.md` keeps only the requirements, as `A0N.k` sections.
- **The skill.** `/agent-builder design|build`, two files: `SKILL.md` and `step.md`.
  The design session grills to an MVP and logs deferred features in a backlog. The
  build runs in per-tool slices.
- **Build measurement.** Every commit carries a `Phase:` trailer, a hook records which
  files are read and written, and the launcher writes a durable report when a session
  exits.

## Goal

Intent: [202612230851TW-agent-builder-skill](../../intent/202612230851TW-agent-builder-skill.md)
Spec: [202612230851TW-agent-builder-skill](../../spec/202612230851TW-agent-builder-skill.md)

The skill, the cut-down requirements file, the backlog, the gate and protection changes,
the file-records hook, the report script, the launcher change and their tests. Every
protected file goes under `proposals/202612230851TW/`. `governance/rules.yaml`'s header
comment changes, so the apply changes the governance hash (GOV-006).

## Files that change

**Under `proposals/202612230851TW/`** (protected, for the owner to apply):
- `.claude/skills/agent-builder/SKILL.md` and `step.md`: new (spec requirements 5 to 23).
- `docs/bootstrap-implementation/agent_governance.md`: cut to the requirements (1 to 4),
  with the `A0N.k` numbering from the spec's "What moves where".
- `docs/bootstrap-implementation/project_governance.md`, `agent_deployment.md`: the
  "run this next" lines, the protected-path lists and the rules.yaml comment copy (25
  to 27).
- `governance/rules.yaml`: the header comment only (27).
- `AGENTS.md`: the protected path, and the backlog in the working rules and layout (25,
  28).
- `.claude/settings.json`: the deny rule, the sandbox entry and the PostToolUse wiring
  for `build_files.sh` (25, 33).
- `.claude/hooks/governance_gate.sh`: the design and build match, and comments (24).
- `.claude/hooks/build_files.sh`: new (33).
- `.githooks/check_branch.sh` and `.github/workflows/governance.yml`: the protected list
  (25).

**In place** (unprotected):
- `docs/agent_feature_backlog.md`: new, with a header and the empty table (15).
- `scripts/build_report.py`: new. `fetch` and `summarise`, standard library only (34).
- `scripts/build_session.sh`: runs `claude` and waits, then writes the report (34).
- `README.md` sections 5 and 6, the protected-path list, and `observability/README.md`
  (25, 26, 35).
- Tests: `test_agent_builder.py`, `test_build_files.py` and `test_build_report.py` are
  new. `test_build_session.py`, `test_hooks.py` and `test_settings.py` gain cases (29
  to 31, 36).

**To reuse:**
- `test_build_phase.py`'s `HOOKS_DIR` pattern and its stub-on-the-path approach.
- `test_build_session.py`'s `repo` fixture, which already stubs `claude` and `curl`.
- `test_hooks.py`'s `repo.gate`, `add_plan`, `trailers` and `repo.commit_msg` helpers.
- The baseline record's jq "Method", as the spec for `summarise`.
- The committed baseline exports in `docs/records/build-baseline/telemetry/`, as the
  report test's data.

## Order of work

- [x] Write this plan to `plan/active/`, and commit it with the `Governance:` and
      `Plan: 202612230851TW` trailers.
- [x] **Verify the doc facts** (concerns 5, 9 and 11) against the installed Claude Code
      2.1.353, by reading its binary's schemas and strings, as plan 202612042212TW did:
      - the UserPromptSubmit `prompt` for a typed `/skill args`
      - `disable-model-invocation`, `$0` and `argument-hint`
      - that PostToolUse input carries `tool_use_id`, `session_id` and
        `tool_input.file_path`

      Record each result in Decisions. If `tool_use_id` is missing, use the spec's
      fallback, a join on the session and the nearest time, and say so.
- [x] **`agent_governance.md` proposal:** the introduction with the MVP floor, A01–A05
      with their `A0N.k` sections, the acceptance criteria and the ledger. At most 350
      lines. Check each row of "What moves where" against today's file.
- [x] **The skill proposal**, `SKILL.md` (at most 300 lines) and `step.md` (at most 60).
      It cites sections by ID and copies no requirement. It writes its own grilling
      instructions, with a link to `/grill-me`.
- [x] **`test_agent_builder.py`**, reading `AGENT_BUILDER_ROOT`. Skip while the root has
      no `.claude/skills/agent-builder/SKILL.md` (decision 1).
- [x] **`docs/agent_feature_backlog.md`**, and the `AGENTS.md` proposal.
- [x] **Gate proposal.** The design match `(^|[[:space:]])/agent-builder[[:space:]]+design\b`,
      case ignored, and the build match `governance/agent-build-*`. Remove the old
      phrase, the `governance/agent-purpose` branch and the `A00-*` plan condition.
- [x] **`test_hooks.py` gate cases**, in their own commit, giving the reason: spec
      requirement 30 changes the sessions the gate recognises.
      - Add `governance/agent-builder-skill` to the branches that aren't gated, because
        it shares the prefix `agent-build`.
      - Skip the new cases while the gate under test has no `agent-builder` (decision 1).
- [x] **The `Phase:` trailer case** in `test_hooks.py`: `check_trailers.sh` accepts it.
- [x] **Settings, `check_branch.sh` and `governance.yml` proposals,** plus the
      `test_settings.py` wiring case for `build_files.sh`. Skip that case while the
      settings under test have no `build_files.sh`.
- [x] **`build_files.sh` proposal and `test_build_files.py`.** Skip while `HOOKS_DIR` has
      no `build_files.sh`.
- [x] **`scripts/build_report.py` and `test_build_report.py`.** `summarise` on the
      baseline exports must give 535 requests and $30.66, the design session's $5.69,
      and A03 at $5.11 over 13.0 minutes. The file table must say there are no records.
      No session ID, `user_email` or prompt may appear in the output.
- [x] **The launcher change, and the `test_build_session.py` cases.** Stub `sleep` and
      `.venv/bin/python` on the path. Edit the launcher with the Edit tool (risk 2).
- [x] **References:** the `rules.yaml`, `project_governance.md` and
      `agent_deployment.md` proposals, then `README.md` and `observability/README.md`.
- [x] **Run the governance tests against the proposal,** with
      `HOOKS_DIR=proposals/202612230851TW/.claude/hooks`,
      `GITHOOKS_DIR=proposals/202612230851TW/.githooks`,
      `SETTINGS_PATH=proposals/202612230851TW/.claude/settings.json` and
      `AGENT_BUILDER_ROOT=proposals/202612230851TW`. Paste the output under Proof.
- [x] ruff, mypy, vulture, and the unit and governance tests pass (verifier subagent).
      Paste the output under Proof.
- [x] Record spec requirement 37 as `deferred`, in Proof and Owner actions.
- [x] **Write `## Next session`,** because the apply changes the governance hash
      (GOV-006). Update `handover-agent-gov.md`'s "Where things stand". Commit, then stop
      for the owner to apply.
- [x] **In a new session, after the apply commit:** remove decision 1's skips in one
      commit, changing no assertion. Run the checks against the live files.
- [x] Move this plan to `completed/`, and commit.

## Risks

1. **The new tests fail against the live files until the apply.** The stop hook and CI
   read the live `.claude/` and `.githooks/`. Decision 1's skips handle it, as plan
   202612042212TW did.
2. **The cost guard blocks a shell command that contains `build_session.sh build`.**
   Use the Edit and Write tools for the launcher and the docs. The tests run through
   `pytest`, which doesn't name the launcher on the command line.
3. **A requirement is lost in the split.** `test_agent_builder.py` checks the section
   structure and the citations, not the meaning. A row-by-row review against "What
   moves where", recorded in Proof, covers the rest.
4. **The doc facts are wrong** (step 2). Verified before anything depends on them.
5. **The report misreads the exports.** The baseline figures in its test catch a wrong
   join or a wrong sum.

## Proof

**Against the proposal** (decision 4), 2026-12-23:

```text
$ HOOKS_DIR=proposals/202612230851TW/.claude/hooks pytest tests/governance/test_hooks.py -k "<the 27 tests that call only governance_gate.sh>"
SKIPPED [5] tests/governance/test_hooks.py:189: the gate under test is the new one
SKIPPED [4] tests/governance/test_hooks.py:209: the gate under test is the new one
52 passed, 9 skipped, 181 deselected in 5.42s

$ HOOKS_DIR=proposals/202612230851TW/.claude/hooks SETTINGS_PATH=proposals/202612230851TW/.claude/settings.json AGENT_BUILDER_ROOT=proposals/202612230851TW pytest tests/governance/test_build_files.py tests/governance/test_settings.py tests/governance/test_agent_builder.py
73 passed in 0.33s

$ (read-only check: proposed AGENTS.md protected list against the proposed settings deny and denyWrite, check_branch.sh and governance.yml)
17 protected paths in the proposed AGENTS.md; missing: none
```

The 9 skips are the old gate's cases (decision 3).

**The live tree before the apply**, through the `verifier` subagent:

```text
$ echo '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh
(no output; exit code 0: ruff check, ruff format --check, vulture, mypy and the tests pass)
```

And for the counts:

```text
$ .venv/bin/pytest -q
718 passed, 39 skipped, 1 deselected in 50.52s
```

The skips include decision 1's, in `test_agent_builder.py`, `test_build_files.py`,
`test_hooks.py`'s new gate cases and `test_settings.py`'s wiring case.

**The live tree after the apply** (68ceeb1) and the skip removal (a6c56c7), 2026-12-23,
through the `verifier` subagent:

```text
$ echo '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh
(no output; exit code 0)

$ .venv/bin/pytest -q -rs
753 passed, 1 deselected in 53.09s
```

No test is skipped, so every case decision 1 held back now runs against the live files.

**The report against the baseline:** `test_build_report.py` passes, with 535 requests and
$30.66, design $5.69, and A03 $5.11 over 13.0 minutes, matching
`docs/records/build-baseline/README.md`.

**The split (risk 3):** every row of the spec's "What moves where" has its target heading
in the proposed `agent_governance.md` or `SKILL.md`. Each `## A0N` group keeps its
acceptance criteria and ledger line. The MVP rule is in the introduction.

**Spec requirement 37, the owner's checks: `pass`,** 2026-12-23, after the apply. They
were `deferred` until then, because they need a live session, a running stack and the
owner's terminal. The owner ran them on `governance/agent-builder-skill`:

| Check | Result |
| --- | --- |
| `/agent-builder` in the `/` menu, with its hint | Pass, reported by the owner |
| `/agent-builder foo` | Pass: printed only the usage line |
| `/agent-builder build` stops at start check 1 | Pass, on this branch: `main` has no skill until the merge, and neither branch matches `governance/agent-build-*` |
| `/agent-builder design` in plain `claude` | Pass: blocked by the gate, reported by the owner |
| A measured Read (run `live-check`) | Pass: one `files.jsonl` line for `README.md`, whose `tool_use_id` matches one Loki `tool_result`, a `Read` of 32,581 bytes |
| The report on exit | Pass: written by the launcher, with 4 requests, the last at 11:45 UTC. Loki, queried later, also has 4, the last at 11:45:14 |
| `build_report.py baseline` | Pass: 535 requests and $30.66, design 88 and $5.69, A03 $5.11 over 13.0 minutes |

## Next session

**Done 2026-12-23:** the owner applied the proposal in 68ceeb1, and the steps below were
followed. Owner action 3 remains.

**Where the work stands.** Everything to the apply is done and committed on
`governance/agent-builder-skill`. The protected files are in `proposals/202612230851TW/`:

- `.claude/skills/agent-builder/SKILL.md` and `step.md`
- `.claude/hooks/governance_gate.sh` and `build_files.sh`
- `.claude/settings.json`
- `.githooks/check_branch.sh` and `.github/workflows/governance.yml`
- `AGENTS.md`
- `docs/bootstrap-implementation/agent_governance.md`, `project_governance.md` and
  `agent_deployment.md`
- `governance/rules.yaml`, whose header comment is the only change

**What the owner applies.** Review the folder, then in your terminal:

```bash
cp -R proposals/202612230851TW/. . && rm -rf proposals/202612230851TW
git add -A && git commit -m "Apply proposal 202612230851TW: the agent-builder skill" \
  -m "Governance: $(git rev-parse HEAD:governance)
Plan: 202612230851TW"
```

The trailer takes the hash before the commit, which check_trailers.sh expects. The
governance hash changes, so start a new session (GOV-006).

**The new session's first steps:**

1. Read this plan. Name it and its rules.
2. In one commit, remove decision 1's skips and decision 3's old gate cases: the
   `pytestmark` in `test_agent_builder.py` and `test_build_files.py`, the `skipif` on
   `test_build_files_hook_is_wired`, and in `test_hooks.py` the old cases (the
   `DESIGN`-phrase, `A00` and `governance/build-telemetry` cases), `NEW_GATE`,
   `old_gate`, `new_gate`, the `BUILD_BRANCH` switch and `_a00_plan`. Change no
   assertion of a kept case, and give the reason in the commit message.
3. Run the checks on the live tree through the `verifier` subagent, and paste the
   output under Proof.
4. Tick the last two steps, move this plan to `completed/`, and commit.
5. Tell the owner that Owner actions 2 and 3 remain.

## Decisions

1. **Skips until the apply.** Each test of a protected file's new behaviour skips while
   the file under test lacks it:
   - the gate cases: no `agent-builder` in the gate
   - `test_build_files.py`: no `build_files.sh` in `HOOKS_DIR`
   - the settings wiring case: no `build_files.sh` in the settings
   - `test_agent_builder.py`: no `SKILL.md` under `AGENT_BUILDER_ROOT`

   With the env vars pointed at the proposal, they all run. After the apply, one commit
   removes the skips. The report, launcher and trailer tests aren't protected, so they
   always run.
2. **The doc facts, checked in Claude Code 2.1.353** (`~/.local/share/claude/versions/2.1.353`,
   by its strings):
   - **PostToolUse input** is "JSON with tool_name, tool_input, tool_response, and
     tool_use_id", plus the common `session_id`. So `build_files.sh` takes
     `tool_use_id` directly, and the spec's time-window fallback isn't needed.
   - **`disable-model-invocation`** is a frontmatter key. The binary says a skill set
     to it "cannot be invoked via the" Skill tool, and that "a `/name` in the text does
     not count as the user typing it".
   - **`argument-hint`** is a frontmatter key.
   - **Arguments:** the binary substitutes `$` followed by a digit or `ARGUMENTS`, and
     appends `ARGUMENTS: <value>` when no placeholder takes them. So `$0` is the first
     argument.
   - **UserPromptSubmit's `prompt` for a typed `/skill args`:** the binary has no text
     on it. That rests on the hooks reference, which says the hook "receives that line
     as you typed it rather than the expanded skill content". Owner actions 2 gains a
     check that `/agent-builder design` in plain `claude` is blocked. It was, on
     2026-12-23, so the hook does receive the line as typed.
3. **The old gate cases keep running until the apply.** `test_hooks.py` reads which gate
   it has (`NEW_GATE`). The old cases skip under the new gate, and the new ones skip
   under the old gate. The build-run case's branch follows the gate too. So the live
   gate stays tested. The skip-removal commit deletes the old cases, `NEW_GATE`, its
   two marks and the branch switch, and changes no assertion of a kept case.
4. **Proof against the proposal, without copying hooks.** Building an overlay of the
   live hooks with the proposed ones on top was denied, because it copies protected
   files, and wasn't retried. Instead:
   - each test file runs against the proposal for the files it changes: the 27 tests
     that call only `governance_gate.sh`, and `test_build_files.py`,
     `test_settings.py` and `test_agent_builder.py`
   - a read-only check compares the proposed `AGENTS.md` protected list with the
     proposed settings, `check_branch.sh` and `governance.yml`

   `test_hooks.py`'s branch-check cases parse the live `AGENTS.md`, so they cover the
   skill's path only after the apply (spec requirement 31).
5. **`project_governance.md`'s lists.** The skill joins its three protected-path lists:
   the sandbox sample, the deny rules and the "Protected paths" paragraph. Its
   CODEOWNERS step already covers the skill through `.claude/`. Those lists also lack
   `agent_deployment.md`. That gap is older than this plan and outside its spec, and
   the live settings and `AGENTS.md` do list `agent_deployment.md`, so it isn't tracked.
6. **The report's labels.** The main thread is `design` in the design session and
   `orchestration` in the build, as in the baseline record. A subagent with no
   `phases.jsonl` row is `(no phase record)`. A permission prompt you answered is a
   `tool_decision` whose `source` starts with `user`. The report counts it, but doesn't
   time it.
7. **`README.md` beyond sections 5 and 6.** The file table's row 4, the four-steps
   line and step 3 also named the old way to run the build. Step 3 gains the MVP
   rule, the backlog and the purpose-inputs file.

## Owner actions

1. **Done 2026-12-23 (68ceeb1).** Review `proposals/202612230851TW/`, then apply it in one commit, which also deletes
   the folder. The governance hash changes, so start a new session afterwards.
2. **Done 2026-12-23** (see Proof). Spec requirement 37's checks, after the apply:
   - `/agent-builder` shows in the `/` menu, and `/agent-builder foo` prints usage
   - `/agent-builder build` on `main` stops at start check 1
   - `/agent-builder design` in plain `claude`, not the launcher, is blocked by the gate
   - a measured Read writes a `files.jsonl` line that matches a Loki `tool_result`
   - exiting a measured session writes its report, including the last request
   - `build_report.py baseline` matches the baseline record, before about 2027-01-10
3. Before the skill's first run, delete the old local `governance/agent-purpose` branch.

## Verification

- The governance tests against the proposal, with the env vars above: the new and
  changed cases all run and pass.
- `test_build_report.py` reproduces the baseline record from the committed exports.
- The full checks pass on the live tree, with decision 1's skips taking effect.
- After the apply: the skip-removal commit, the live checks, and Owner actions 2.
