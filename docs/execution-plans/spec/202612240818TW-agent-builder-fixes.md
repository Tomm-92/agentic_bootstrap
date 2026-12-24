# Spec 202612240818TW: agent-builder-fixes

Intent: [202612240818TW-agent-builder-fixes](../intent/202612240818TW-agent-builder-fixes.md)
Status: accepted
Accepted by: Thomas Wilkinson, 2026-12-24

The work is two plans, built one after the other. Plan 1 covers the agent-builder and its
telemetry (problems 1 to 9), and plan 2 the session limits (problems 10 to 12). See "The
two plans" under Design.

## Requirements

### Plan 1: the agent-builder

**Reviews (problems 1 and 3)**

1. After the `verifier` passes for `skeleton`, `A02`, each `slice-<tool>` and `A04`, a new
   `reviewer` subagent reviews that step's diff before the next step starts. It isn't the
   step's author, and is given only the diff, the spec, the cited sections and `review.md`,
   never the author's report.
2. Before `A05`, a `reviewer` reviews the whole branch's diff from `main`. After `A05`, and
   before the final report, another reviews the final proposal against the spec, the code
   and the ledger's evidence.
3. The `reviewer` can't change anything: its tools are `Read`, `Grep` and `Glob`. It stops
   after 20 turns.
4. Each finding names a file and line, the rule or spec clause it breaks, and the input that
   makes it fail. A fresh builder subagent then tries to reproduce it in a free test:
   - **Reproduced:** the test is committed as `xfail(strict=True)`, with a reason that starts
     with the rule IDs it breaks, such as `VER-001: `. The fix is a second commit.
   - **Not reproduced:** the plan records why, and the final report lists it.
5. The next step doesn't start while a reproduced bug is unfixed. If the fix needs a file
   outside the step's list, or a decision, the step stops and asks the owner.
6. `scripts/check_activation.py` refuses to make a control `active` while a test in `tests/`
   is marked `xfail` with its rule ID in the reason. `scripts/check_governance.py` reports
   an already active one as failed evidence.

**The proposal, tested as applied (problems 2, 5 and 8)**

7. `scripts/check_proposal.sh <plan ID>` clones the committed branch to a temporary folder,
   applies `proposals/<plan ID>/` there, commits it, and runs every check the Stop hook runs,
   `check_activation.py --since` against `main`'s rules, and `check_governance.py --since`
   `main`. It changes nothing in the working repo.
8. It exits non-zero if a check fails, or if the governance check reports anything other than
   a weakening. It ignores one message, that the clone's `core.hooksPath` isn't set. It
   prints every weakening since `main`.
9. `A05` isn't ticked until `check_proposal.sh` exits 0. It runs again after any fix that
   follows the proposal's review.
10. The final report includes every weakening `check_proposal.sh` printed, and every finding
    still open.
11. `A05.4` requires the final proposal to hold `scripts/check_governance.py` with a
    `REGISTRY` entry for each control it activates.

**The requirements (problems 4, 6 and 7)**

12. `agent_governance.md` requires these, each with a named test:

    | Section | Requirement | Test shows |
    | --- | --- | --- |
    | `A03.3` | Every executor model call carries only the approved intent, including after a confirmation resumes it | A resumed executor's request has the approved intent and no chat text |
    | `A03.4` | A confirmation accepts only the findings it listed. New or changed high findings need a new one | An old approval doesn't accept newer findings |
    | `A03.5` | The last review is cleared before the reviewer runs, and an empty review is an error | An empty second review isn't recorded with the first one's verdict |
    | `A02.4` | The sandbox has a time limit, set in the agent's spec. Reaching it stops the container and returns the error status | A sandbox that hangs returns an error, and the gate stays closed |

13. For each file a step changes, the spec's author searches `tests/`, `scripts/` and every
    Markdown page outside `docs/execution-plans/` and `docs/records/` for its name. Each hit
    goes in the step's file list, or is dismissed with a reason. `A04`'s list always
    includes `observability/README.md`.
14. `A04.3`, step 3 of "After the run" in `SKILL.md`, and `README.md` all name the evals
    secret `EVALS_ANTHROPIC_API_KEY`. A test fails if one of them doesn't.

**The archive (problem 9)**

15. At each measured exit, the launcher writes the run's report, Loki events, Prometheus
    samples and matching rows of `phases.jsonl`, `files.jsonl` and `runs.jsonl` to the
    git-ignored `output/build-telemetry/<run>/`. A later exit never replaces an exported
    hour with an empty one. An hour that reaches Loki's 5,000-event limit is fetched in
    halves instead of failing.
16. The owner runs `scripts/archive_build.py <run> <kept|discarded> "<reason>"` in their
    terminal. In a temporary worktree from `main`, it commits
    `docs/records/builds/<run>/` to a new branch, `docs/build-<run>`. The folder holds:
    - `README.md`: the outcome, reason, plan ID, tag, governance hash and cost
    - `report.md` and `telemetry/`, including the `<run>-post` label
    - `design/`: the agent's intent, spec, plan and handoffs, copied from its branch
17. That branch passes the commit hooks and CI's trailer, branch, scope and chain checks. It
    carries its own completed plan, with `Intent: none (records of a finished build)`.
18. The command also tags the agent's last commit `build/<run>`, and prints the push
    commands. It never pushes.
19. It stops, and commits nothing, if any of these is true:
    - The telemetry has a field that isn't on the script's list of known, content-free
      fields, or a `prompt`, `prompt_text` or `response` other than `<REDACTED>`.
    - The telemetry holds the owner's git name, email address or home folder.
    - gitleaks finds a secret, or isn't installed.
    - The compressed telemetry is over 2 MB, or the branch or record already exists.
20. The launcher names every exported run that has no record on `main`, at each start and
    exit, with the command that archives it.
21. `check_trailers.sh <range>` looks for a commit's plan in that commit's own files, not in
    the working tree. So a build's tag can be pushed from any branch (finding 1). A commit
    whose plan is missing from its own files is still refused.

### Plan 2: the session limits

**Paid commands (problem 10)**

22. Outside manual mode, `branch_guard.sh` refuses a command that runs a paid one, including
    through `sh -c`, `bash -c`, `$(…)`, a heredoc fed to a shell, or a wrapper such as
    `timeout`. It allows one that only names a paid one: `git add` or `grep` on the eval
    script, or a heredoc or commit message that mentions the launcher.
23. A command the guard can't parse is judged by today's text match, so it fails closed.
24. A sandboxed command can't reach `api.anthropic.com`, and doesn't get
    `ANTHROPIC_API_KEY`, `ANTHROPIC_AUTH_TOKEN`, `CLAUDE_CODE_OAUTH_TOKEN` or
    `REVIEWER_API_KEY`. Claude Code's own sign-in and the owner's terminal are unchanged.
25. `pytest.ini` defines a `docker` marker for free tests that need Docker. The default run
    leaves them out, and neither the guard nor an ask rule matches `pytest -m docker`.
    `A02`'s sandbox tests use it.
26. CI runs `pytest -m docker` on each pull request, and passes when there are none. The job
    has read-only repo access and no secrets.
    `check_governance.py` says a cited `docker` test runs in CI, not that it's paid.
27. Every current ask rule stays. `A01.1`'s rule for the eval script becomes
    `Bash(*python*eval_pass_rate*)`, so `git add` on it doesn't prompt.
28. The guard allows any command that only reads `core.hooksPath`, including with a redirect,
    inside `$(…)`, or with `--local` or `--show-origin` (finding 2). It refuses every write,
    including `git config set` and `git config unset`, and a write that follows a read.
    Today it allows those three.

**Reads (problem 11)**

29. Outside this repo, a session's file tools and shell can't read the home folder, other
    users' folders, mounted volumes or `/Applications`, except what git, Python, the hooks
    and Claude Code need. Each exception is listed in the plan with the tool that needs it.
30. Under those settings, the full checks, a commit, `/governance-check`, `check_proposal.sh`
    and a measured launch all work.

**The governance hash (problem 12)**

31. `governance_gate.sh` compares the hash with the session's pin before every edit and
    shell command, and refuses on a difference. It still allows `git status`, and
    `git switch <branch>` or `git switch -` as the whole command.
32. `commit-msg` refuses a commit when `CLAUDE_CODE_SESSION_ID` is set and either `HEAD`'s
    hash differs from that session's pin, or the checkout has no pin for it. Without the
    variable, it behaves as today, so the owner's commits pass.
33. A session's shell can't write to `.claude/.session_governance/`, where the pins are.

**The record of the limits**

34. `governance/rules.yaml` gains one control for each new limit, and each gets a ledger row:

    | Rule | Control | Proven by |
    | --- | --- | --- |
    | GOV-006 | The gate refuses edits and shell commands on a hash change | Tests |
    | GOV-006 | `commit-msg` refuses a session's commit under another hash | Tests |
    | COST-001 | The sandbox blocks the model API and removes its keys | Tests, then the owner's live check |
    | SEC-001 | The settings and sandbox block reads outside the repo | Tests, then the owner's live check |

    The last two stay `planned` until the live check passes.
35. `check_governance.py` reports the loss of any new setting as a weakening. The reference
    copies in `project_governance.md` and `codequality.md` change with the live files.

### Both plans

36. Every changed behaviour has a free test. Finding 1, finding 2 and problem 12 are bugs, so
    each first gets a strict `xfail` test, and the change that fixes it removes the marker.
37. Each plan's proposal passes `check_proposal.sh` before it is handed to the owner.
38. Each plan removes the tracker rows it closes: nine in plan 1, four in plan 2. The two rows
    the intent leaves out stay.

## Design

### The two plans

| | Plan 1 | Plan 2 |
| --- | --- | --- |
| Covers | Problems 1 to 9, finding 1 | Problems 10 to 12, finding 2 |
| Plan ID | `202612240818TW`, the intent's | A new UTC ID, taken when it starts |
| Branch | `governance/agent-builder-fixes`, this one | `governance/session-limits`, from `main` after plan 1 merges |
| Changes `governance/` | No, so the owner's apply doesn't block the session | Yes, so it needs a `## Next session` section (GOV-006) |

**Plan 1 goes first** because plan 2 uses its `check_proposal.sh`, and because both change
`SKILL.md`, `agent_governance.md` and `check_governance.py`. In parallel they would conflict.

**GOV-007.** The hooks and CI compare the `Plan:` trailers on a branch. Plan 1's commits, with
the intent's and this spec's, all carry `202612240818TW`. Plan 2 can't reuse that ID:
`check_scope.py` would read whichever plan file it found first. Its own ID and branch meet the
rule. Both branches change protected paths, as a `governance/` branch must.

**`scripts/check_chain.py`** checks each plan file a pull request adds. It needs links to an
accepted intent and spec, but not that their IDs match the plan's. So both plans link to this
intent and this spec. Plan 2's file is first added on its own branch, not queued on plan 1's.
Plan 1 adds a line to the plan template saying that a second plan from one spec takes a new ID.

### Files

`P` marks a protected path, delivered through `proposals/<plan ID>/`.

| File | Plan | Change |
| --- | --- | --- |
| `.claude/skills/agent-builder/SKILL.md` `P` | 1, 2 | Reviews, `check_proposal.sh`, archive, file search, secret. Plan 2: paid and Docker checks |
| `.claude/skills/agent-builder/step.md` `P` | 1 | How to reproduce and fix a finding |
| `.claude/skills/agent-builder/review.md` `P` | 1 | New: what the `reviewer` reads and reports |
| `.claude/skills/agent-builder/profiles.md` `P` | 1 | New: "Example profiles", moved out of `SKILL.md` |
| `docs/bootstrap-implementation/agent_governance.md` `P` | 1, 2 | Requirements 11, 12 and 14. Plan 2: 25 and 27 |
| `.githooks/check_trailers.sh` `P` | 1 | Requirement 21 |
| `.claude/agents/reviewer.md` | 1 | New: the read-only subagent |
| `scripts/check_proposal.sh`, `scripts/archive_build.py` | 1 | New |
| `scripts/build_session.sh`, `scripts/build_report.py` | 1 | Export at exit, and name unarchived runs |
| `scripts/check_activation.py` | 1 | Requirement 6 |
| `scripts/check_governance.py` | 1, 2 | Plan 1: open bugs. Plan 2: new settings, `docker` tests, `REGISTRY` |
| `README.md`, `observability/README.md` | 1, 2 | The new steps, the secret and the limits |
| `docs/execution-plans/templates/plan.md` | 1 | A second plan's ID |
| `.claude/hooks/branch_guard.sh`, `.claude/hooks/governance_gate.sh` `P` | 2 | Requirements 22, 23, 28 and 31 |
| `.claude/settings.json` `P` | 2 | Requirements 24, 29, 31 and 33 |
| `.githooks/commit-msg` `P` | 2 | Requirement 32 |
| `governance/rules.yaml` `P` | 2 | Requirement 34 |
| `pytest.ini`, `AGENTS.md`, `.github/workflows/checks.yml` `P` | 2 | The `docker` marker and its CI job |
| `docs/bootstrap-implementation/project_governance.md` `P`, `codequality.md` | 2 | Reference copies |
| `scripts/agent_evals.py` | 2 | Lets the eval clones read the shared `.venv` |
| `docs/records/governance_activation.md` | 2 | Ledger rows |
| `docs/bootstrapper_tech_debt_tracker.md`, `tests/governance/` | 1, 2 | Rows removed, and tests |

A test that only passes with a protected change goes in the proposal too, at its own path. So
it lands with the change it tests, and nothing needs a temporary skip.

`SKILL.md` is at its tested limit of 300 lines, and stays there: moving the example profiles
out frees about 40. `agent_governance.md` is at its limit of 350, which rises to 380.

### Reviews

The orchestrator writes each diff to a file in the git-ignored `output/`, because the
`reviewer` has no shell. Its prompt starts with the step's `Phase:` label, `review` for the
whole branch, or `A05` for the proposal. The build report already splits cost by phase and
agent type, so review cost shows without new code.

**Budget: about $9 a build, on top of the first run's $26.05.**

| Review | Number | Each | Total |
| --- | --- | --- | --- |
| Step | 6, with three purpose tools | $0.75 | $4.50 |
| Whole branch | 1 | $3.00 | $3.00 |
| Final proposal | 1 | $1.50 | $1.50 |

The guide is the one subagent in the first run's follow-up session that wasn't a `verifier`.
It cost $2.74 over 12 main-model requests, and finished shortly before the six bugs were
committed. The other two figures are estimates. Claude Code has no spending limit for one
subagent, so the turn limit is the only hard stop. Fixes cost extra. If reviews pass $9, the
final report says so.

A fix isn't reviewed on its own. The whole-branch review covers it, which stops a loop of
reviews and fixes.

### Testing a proposal as applied

The approach was tried by hand on 2026-12-24. A clone in the session's temporary folder accepts
writes to the protected paths, and a clone of this branch passes all the Stop hook's checks, in
67 seconds. The governance check then failed only on `core.hooksPath`, which is a setting of each
clone and which agents must not set (GOV-004). Requirement 8 ignores that message.

### The archive

The export stays outside git until the owner has decided the agent's fate. The archive command
runs in the owner's terminal, because a build session can't do this work. `main` has another
governance hash than the agent's branch, so switching to it breaks GOV-006, and the sandbox
blocks `git worktree add`.

`docs/records/builds/<run>.md` is no longer written or committed on the agent's branch. A kept
agent is archived the same way as a discarded one. The build handoff carries the lessons, and
the owner can add more to `README.md` before pushing.

Finding 1's fix was tried on the discarded build. Its 23 commits all fail today's check from
this branch, and all pass when each commit's own files are searched.

### Paid commands

Three layers, strongest first:

1. **The sandbox** (requirement 24) uses `sandbox.network.deniedDomains` and
   `sandbox.credentials.envVars` with mode `deny`. It holds however the command is worded.
2. **The guard** splits a command into simple commands with Python's `shlex`, as the gate
   already runs Python, and does the same to what a shell is given to run. A command whose
   program only handles text or files, such as `git`, `grep`, `cat` or `ruff`, is free.
   Any other is refused if its words include a paid command. So an unknown wrapper is
   refused, not missed.
3. **The ask rules** stay as they are.

The push and commit checks also run on what a shell is given, so `sh -c 'git push'` is refused.

### Reads

`permissions.blockReadsOutsideWorkingDirectories` stops the file tools from reading outside the
repo. With the sandbox on, it also stops shell commands reading `/Users`, the home folder,
`/Volumes` and similar places, and re-opens the repo, the session's temporary folder and the
parts of `~/.claude` that commands need. `sandbox.filesystem.denyRead` adds `/Applications`,
where the stray scan was stopped.

While that setting is on, Claude Code ignores `allowRead` in a repo's settings. So an exception
such as `~/.gitconfig` goes in the owner's `~/.claude/settings.json`. Plan 2 starts with a
trial session, which finds the exceptions before anything else is built on them.

### The governance hash

The Bash matcher gets the gate as a second hook. For a shell command it checks only the hash,
not the plan's scope. The commit hook covers a switch and commit in one command, which the gate
can't see. `CLAUDE_CODE_SESSION_ID` was checked in this session: it is set in shell commands,
and matches the name of the session's pin file.

### The intent's open questions

| # | Answer | Against the recommendation? |
| --- | --- | --- |
| 1 | Two plans, agent-builder first | No. But they do share files, so they can't run in parallel |
| 2 | One read-only review for each step, and one for the branch, within $9 | No |
| 3 | The launcher exports, and the owner's command makes the `docs/` branch | **Yes.** The build's last step can't: see "The archive" |
| 4 | Raw telemetry goes in git, up to 2 MB compressed for each run. The first run's is 0.34 MB | No |
| 5 | Remove the keys, and block the model API | **Yes, in part.** Removing the key isn't enough. `claude auth status` in this session's sandbox reports a stored login, with no key set |
| 6 | CI runs the Docker tests | No |
| 7 | The guard looks inside `sh -c` and `bash -c` | No |
| 8 | The marker is `CLAUDE_CODE_SESSION_ID` | No |

### Options rejected

- **One plan.** The limits need an owner trial and a governance change, which would hold back
  the agent-builder fixes.
- **The built-in `Explore` agent as reviewer.** It has a shell, so it isn't read-only.
- **An empty `ANTHROPIC_API_KEY` in the settings' `env`.** It would also reach Claude Code
  itself, and could change how the owner signs in.
- **`Read(...)` deny rules for the home folder,** as the tracker suggests. The repo is inside
  the home folder, and an allow rule can't make an exception to a deny rule.
- **`denyRead` and `allowRead` alone.** They don't cover the file tools.
- **Running Docker tests in a session with `excludedCommands`.** Those commands run outside the
  sandbox, and `test_settings.py` forbids it.
- **Copying the archive to `main` only for discarded agents.** Two paths, and a kept agent's
  raw telemetry would still be lost.

## Out of scope

- The two tracker rows the intent names: counter alerts that miss a first count, and the
  missing confirmation flow in `app/server.py`.
- Fixing the six bugs in the discarded agent.
- Changes to the product agent in `app/`.
- Commits on `main` or pushes by agents other than Claude Code, and shell writes outside a
  plan's scope. Both keep their tracker rows.
- Running the agent-builder again to measure the result.

## Policies checked

### `spec-security`

Run on 2026-12-24. It made two findings, and both fixes are now in the requirements.

- DATA-001: requirement 19 first stopped only on known personal fields, so a new field from a
  Claude Code upgrade could carry content into git: fixed, an unknown field now stops the
  archive.
- SBX-001: requirement 26 didn't say what the CI job for sandbox tests can reach: fixed, it has
  no secrets and read-only repo access. The rule's own control is still `planned` (A02), and
  this spec doesn't rely on it.
- SEC-002: no finding. Requirement 24 takes keys away from session commands, and requirement 19
  scans the archive before it is committed.
- SEC-001: no finding. Nothing reads a `.env` file. A clone holds only committed files, and
  requirement 29 narrows what a session can read.
- DEP-001: no finding. No package, action or service is added. gitleaks is already one of the
  bootstrap's local tools.

Not touched: TOOL-001 and FS-001. No rule here conflicts with another.

### `governance/rules.yaml`

- **GOV-002.** Every `P` file goes through `proposals/<plan ID>/`, and the owner applies it. No
  agent sets a control to `active`.
- **GOV-003.** Each new control has a type, and a ledger row (requirement 34).
- **GOV-004.** Requirements 21 and 28 make the checks more accurate, and neither allows a commit
  without trailers or a change to `core.hooksPath`.
- **GOV-006.** Requirements 31 to 33 extend it to the whole turn. Plan 2 writes `## Next session`
  before its handover.
- **GOV-007.** One plan for each branch: see "The two plans".
- **SCOPE-001 and SCOPE-002.** Each plan's `scope_paths` are its rows in "Files", plus its
  proposal folder and `docs/execution-plans/**`. An archive branch carries its own plan.
- **EVID-001.** Raw telemetry is kept past Loki's 30 days, and the report doesn't replace it.
- **COST-001.** Building this makes no paid call. Every paid command keeps its guard and its ask
  rule. One ask rule in the requirements is narrowed, before any live setting has it
  (requirement 27).
- **SPEC-001, VER-001 and REV-001.** Requirement 12 closes a gap in each for the next agent.
  Their controls stay `planned`.
- **OBS-001.** `A04` keeps `observability/README.md` up to date.

### `docs/records/security.md`

No new data leaves the machine, except content-free build telemetry committed to this repo, as
the first run's was. Session access to files, keys and the model API gets narrower.

### `app/AGENTS.md`

`app/` doesn't change.

## Concerns

1. **Paid commands will no longer run inside a session, even when you approve one.** The
   sandbox can't make an exception for one command. You would run it in your own terminal, or
   type it with `!` in the session, which Claude Code's docs say runs outside the sandbox "in
   most sessions". `README.md` and `SKILL.md` will say so.
2. **The read limits and the network block rest on documentation, not a test.** A session can't
   start a sandbox inside its own, so only a session under the new settings can prove them. Some
   details come from a model's summary of the docs. The docs also don't say whether a denied
   domain beats a host that a command declares in auto mode. If the trial fails, plan 2 stops
   and asks you before choosing a weaker design.
3. **"Only this repo and what its tools need" isn't fully met.** `/opt`, `/Library`, `/etc` and
   the shared temporary folders stay readable, because the tools live there or use them.
4. **A session could still avoid the hash check on purpose.** `env -u CLAUDE_CODE_SESSION_ID`
   hides it from the commit hook. A single command that switches branch, edits with the shell
   and switches back isn't seen either. The checks stop accidents, not a session trying to get
   round them. CI still checks each commit's trailer.
5. **An ask rule can still prompt for a harmless command.** The rules match text, so a commit
   message with "build_session.sh build" in it prompts. Fixing that means narrowing or removing
   ask rules, which the intent rules out. This falls short of one outcome: I recommend
   accepting it.
6. **The guard's new parser hasn't been tried.** The live guard refused the prototype, because
   its test cases name paid commands. Plan 2 builds it test-first, with every current guard
   test kept.
7. **Reviews are judgement, and cost about a third more for each build.** They may miss bugs.
   The budget rests on one earlier review.
8. **Archiving depends on you.** The launcher reminds you, but nothing forces it. The raw data
   is safe in `output/` until then, on one Mac. A discarded agent's code is kept only by its
   tag, so push the tag before deleting the branch.
9. **`main` still names the wrong evals secret.** The tracker says `README.md` is right, but
   that fix is only on the discarded branch. Until plan 1 merges, don't add the secret that
   "Apply the final proposal" in `README.md` names: `ANTHROPIC_API_KEY` turns on the paid
   `ai-review`.
10. **The agent evals need one paid run to prove plan 2 didn't break them.** Their clones share
    this repo's `.venv`, which the read limits would block without the change to
    `agent_evals.py`. That run is yours to start (COST-001).
