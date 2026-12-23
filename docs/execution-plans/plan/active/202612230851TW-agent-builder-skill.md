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
- [ ] **References:** the `rules.yaml`, `project_governance.md` and
      `agent_deployment.md` proposals, then `README.md` and `observability/README.md`.
- [ ] **Run the governance tests against the proposal,** with
      `HOOKS_DIR=proposals/202612230851TW/.claude/hooks`,
      `GITHOOKS_DIR=proposals/202612230851TW/.githooks`,
      `SETTINGS_PATH=proposals/202612230851TW/.claude/settings.json` and
      `AGENT_BUILDER_ROOT=proposals/202612230851TW`. Paste the output under Proof.
- [ ] ruff, mypy, vulture, and the unit and governance tests pass (verifier subagent).
      Paste the output under Proof.
- [ ] Record spec requirement 37 as `deferred`, in Proof and Owner actions.
- [ ] **Write `## Next session`,** because the apply changes the governance hash
      (GOV-006). Update `handover-agent-gov.md`'s "Where things stand". Commit, then stop
      for the owner to apply.
- [ ] **In a new session, after the apply commit:** remove decision 1's skips in one
      commit, changing no assertion. Run the checks against the live files.
- [ ] Move this plan to `completed/`, and commit.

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

(Filled in while building.)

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
     check that `/agent-builder design` in plain `claude` is blocked.

## Owner actions

1. Review `proposals/202612230851TW/`, then apply it in one commit, which also deletes
   the folder. The governance hash changes, so start a new session afterwards.
2. Spec requirement 37's checks, after the apply:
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
