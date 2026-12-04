---
id: '202612042148TW'
rules: [SCOPE-001, SCOPE-002, GOV-002, GOV-004, GOV-006, GOV-007]
scope_paths:
  - README.md
  - docs/execution-plans/**
---

# Plan 202612042148TW: readme-run-example

## Goal

Intent: none (doc correction: the README doesn't tell a new user how to run the example agent)

Plan 202612042114TW replaced the placeholder agent with the dice-and-primes example. The
README's Getting started section still goes straight from cloning to designing your own
agent. The only run command is in "How it works > Runtime". It sits after a broken
sentence and doesn't say what the scripted run does or what `--real` needs.

After this change, step 2 of Getting started is "Run the example or design your own
agent". It gives the run command and says what to expect. The design steps become steps
3 to 6.

## Files that change

- `README.md`, Getting started:
  - Lines 24-25: the intro sentence says to set up the clone, then either run the example
    or design your own agent in four more steps.
  - New `### 2. Run the example or design your own agent`:
    - **Run the example.** The `.venv/bin/python -m scripts.local_session "..."`
      command and what it prints: a session ID, the roll, the primes and the root's
      summary. The scripted model ignores the prompt and always rolls a 6-sided die.
      `--real` follows the prompt and calls the paid `claude-haiku-5-5`. It needs
      `ANTHROPIC_API_KEY` and manual mode, because `branch_guard.sh` refuses it in auto
      mode (COST-001), and Claude Code asks before it runs. Sessions are written to
      `.sessions/sessions.db`.
    - **Design your own agent.** Steps 3 to 6 replace the example with your agent.
  - Renumber the old steps 2-5 as 3-6. Line 91's "the questions from step 2" becomes
    "step 3".
- `README.md`, How it works > Runtime (lines 334-340): fix the broken sentence. Replace
  the command with a link to step 2, so the README has one copy of it:
  "`app/governance.py` is the governance layer. [Run the example](#2-run-the-example-or-design-your-own-agent)
  to send one session through it to the durable log at `.sessions/sessions.db`."

Nothing outside the README refers to the README's step numbers or headings (grep of
`docs/`, `.claude/`, `AGENTS.md`, `ARCHITECTURE.md`).

## Order of work

- [x] Create branch `docs/readme-run-example` from `main`.
- [x] Write this plan to `docs/execution-plans/plan/active/202612042148TW-readme-run-example.md`.
- [x] Edit `README.md` as above.
- [x] Run the step 2 command as written, and check that the output matches the README.
- [x] ruff, mypy, vulture, and the unit and governance tests pass (the verifier).
- [x] Move this plan to `completed/`, and commit with the `Governance:` and
      `Plan: 202612042148TW` trailers.

## Risks

- A broken anchor link from Runtime to step 2. Check that the anchor matches the
  heading GitHub generates.
- The "Run the example" text describes the scripted run. If `ScriptedLlm` changes, the
  text goes stale. It points to the script rather than copying its logic.

## Proof

The step 2 command, taken from the edited README and run verbatim:

```text
$ .venv/bin/python -m scripts.local_session "Roll a 6-sided die and check if it's prime."
session 9bcb5c62-fbaa-4dca-a6ae-024f3ff5c9a1
{"status": "success", "roll": 2}
{"status": "success", "primes": [2]}
Checked the roll: {"status": "success", "primes": [2]}
```

Headings are numbered 1 to 6. The Runtime link
`#2-run-the-example-or-design-your-own-agent` matches the anchor GitHub generates for
`### 2. Run the example or design your own agent`.

The verifier ran `.claude/hooks/checks_on_stop.sh` with `force: true`, which ran ruff,
vulture, mypy and the tests. It exited 0 with no output. Nothing under `app/` changed, so
it didn't run a scripted session.

## Decisions

- Plan only, no intent or spec: the owner chose this route on 2026-12-04.
- Fold in the review findings (prompt ignored, broken Runtime sentence, `--real`
  requirements): the owner agreed, because they describe the same command.
- Out of scope: `.claude/agents/verifier.md` still uses the old demo prompt, which works
  because the prompt is ignored. `docs/records/governance_activation.md` mentions
  `--fake`, but it is a historical evidence record and stays as it is.
- `adk web` isn't added to step 2. It needs the paid model, and it isn't verified with
  the multi-agent tree.

## Owner actions

- Review the commit, then push, open a pull request and merge.
