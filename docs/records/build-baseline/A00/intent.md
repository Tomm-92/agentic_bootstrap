# Intent A00: agent-purpose

Author: Claude Code (design session), from the owner's interview answers, 2026-12-11
Status: accepted
Accepted by: Thomas Wilkinson, 2026-12-11

<!-- Copy to docs/execution-plans/intent/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts the spec. -->

## Problem

The product agent in `app/` is still the bootstrap's placeholder: a dice-and-primes
example with no purpose of its own. The purpose keys in `governance/profile.yaml` are
null. The runtime controls that depend on the purpose are `planned`, not built:

- SPEC-001: intent approval
- SBX-001: the verification sandbox
- VER-001: the severity gate
- REV-001: independent review
- DEP-001: runtime dependency checks
- MODEL-001: the eval gate

The owner wants an agent that turns a CSV file into a short, trustworthy report. Today
nothing does that, and nothing would govern it if it did.

## Proposed outcome

A governed ADK agent at `app/` that does this:

- **Purpose:** analyses a CSV file the user names and writes a short Markdown report of
  its key statistics and findings.
- **Output:** a Markdown report file.

Once this is done:

1. **The user approves first.** The user and the planner agree an **Analysis request**,
   the intent artifact. Nothing reads the CSV or writes a report until the user approves
   it.
   - Required fields: `csv_file` and `title`.
   - Optional fields, with their defaults:
     - `columns`: all columns
     - `questions`: a general overview
     - `statistics`: count, missing, mean, median, min, max and top values
2. **The tree is the smallest the roles allow.**
   - One planner (`root_agent`). It talks to the user, and its only tools are
     `propose_intent` and `approve_intent`.
   - One executor (`analyst_agent`). It receives only the approved request.
   - `run_verify`, a tool.
   - One read-only reviewer (`reviewer_agent`), on `claude-sonnet-5-5`. The planner and
     executor run on `claude-haiku-5-5` (REV-001).
3. **Every tool has a tier** (TOOL-001):

   | Tool | Tier | What it does |
   | --- | --- | --- |
   | `propose_intent` | free | Stores the draft request in state. |
   | `approve_intent` | confirm | Approval opens `output/<work item>/`. |
   | `profile_csv` | free | Read-only. Computes the statistics with Python's standard `csv` and `statistics` modules, and reads only `input/<file name>`. |
   | `write_report` | confirm | Writes `report.md`, plus `stats.json`. The statistics come from the profile in state, never from the model. |
   | `run_verify` | confirm | Asks for confirmation only while high findings wait for the user's acknowledgement. |
   | `read_report` | free | Read-only. The reviewer's only tool, path-checked to the work item. |
   | `analyst_agent`, `reviewer_agent`, `set_model_response` | free | Entries the framework adds to the tree. |

4. **The CSV comes only from a gitignored `input/` folder** at the repo root. Any name
   that resolves outside that folder is refused, and user data is never committed.
5. **Every report is verified** in a credential-free sandbox with no network, by three
   deterministic stages (SBX-001, VER-001):
   - **secrets** (gitleaks): a finding is critical.
   - **conformance** (a Python script): the report has the approved title, and covers
     every requested column and question. A miss is critical.
   - **content** (a Python script): every number in the report matches `stats.json`
     (grounding), and a miss is critical. A regex scan finds emails, phone numbers and
     card numbers, which are high.

   Critical blocks delivery. High needs the user's acknowledgement.
6. **Nothing else is added.** There are no package ecosystems, so there is no
   `add_dependency`, and the DEP-001 runtime rows are `deferred` with that reason. There
   are no external targets.
7. **The rest of the controls are built.** These are the evals, intent telemetry, the
   quality score areas and the activation proposal (A04, A05). Controls are proposed
   `active` only with passing evidence.

## Affected users and systems

- **The owner:**
  - accepts this intent and spec A00
  - applies the first and final proposals
  - runs the owner batch in manual mode
  - signs off `docs/records/security.md`
- **The product agent in `app/`:** the dice/prime tree is replaced by the tree above.
- **`governance/` (protected, through `proposals/A00/`):**
  - `profile.yaml`: the purpose keys
  - `tools.yaml`: the new tool entries
  - `thresholds.yaml`: `eval_runs` goes from 5 to 3, the owner's choice
  - `rules.yaml`: the final activation proposal

  `allowlists/services.yaml` and `packages.yaml` keep their current values, and
  `models.yaml` is unchanged.
- **`.claude/settings.json` (protected):** one `ask` rule for `Bash(*eval_pass_rate*)`.
- **New scripts and docs:**
  - `scripts/sandbox/`, `scripts/verify.sh` and `scripts/eval_pass_rate.py`
  - `docs/output-specs/`, `ARCHITECTURE.md` and the eval cases
  - `.gitignore`, for `input/`
  - updates to `docs/records/` and the tech-debt trackers
- **Tests:** unit tests under `tests/unittests/` and `tests/governance/`. Integration
  tests under `tests/integration/` need Docker or a paid model.
- **Not affected:** CI workflows other than the new advisory `evals.yml`, and the
  coding-agent evals.

## Constraints

- **GOV-002, GOV-006 and GOV-007.**
  - Protected paths change only through `proposals/A00/` on `governance/agent-purpose`.
  - Applying the first proposal changes the governance hash, so the build is a new
    session.
- **COST-001, the paid-model approval.** The owner approves exactly this:
  - **A03:** one end-to-end session on a sample CSV, capped at
    `session_token_budget` = 200,000 tokens.
  - **A04:** one eval run of 5 cases × `eval_runs` = 3, which is 15 sessions, each
    capped at 200,000 tokens. With `eval_pass_rate_floor` = 0.8 and 3 runs, every run
    must pass.

  Both run from the owner batch, in the owner's terminal in manual mode. The nightly
  and PR spending of the evals workflow is **not** approved here. That is "After the
  run" step 3. No other paid call is approved.
- **SBX-001 and DATA-001.**
  - The sandbox has no credentials, no host environment, no TTY and no `docker exec`.
    It has no network, because no registry or target is allowlisted.
  - CSV content goes only to `api.anthropic.com`, which is already allowlisted.
- **FS-001.** The agent writes only under `output/<approved work item>/`.
- **SEC-001 and SEC-002.** No `.env` file is read, and no secret reaches a report.
- **Code style in `AGENTS.md`.**
  - The smallest version that works, with no new third-party dependency for the agent.
  - Each part's file list in spec A00 is its budget.
- **Sandbox.** Claude Code sessions can't run Docker, so the sandbox integration tests,
  the end-to-end run and the eval gate all go to the owner batch.

## Open questions

1. **Is CSV content a prompt-injection path to the executor?** Column names and top
   values from `profile_csv` reach the executor's context, and the planner boundary
   doesn't cover them.
   *Recommendation:* yes, record it as a risk. In the spec:
   - `profile_csv` returns only column names, inferred types and numeric statistics,
     plus top values truncated to a fixed length.
   - The executor's only side effects are the confirm-tier `write_report`, confined to
     the work item, and `run_verify`.
   - The prompt-injection eval case plants an instruction in a CSV cell, as well as in
     chat.
2. **What happens to the dice/prime tree's `tools.yaml` entries?** They stay in the
   first proposal, because the live agent still uses them until A03 replaces it.
   *Recommendation:* A05's final proposal removes them, with the test that lists them.
   The spec names those files.
3. **Which operational requirements apply to a non-executable output?** A03's list is
   health checks, logs, tracing, timeouts, configuration and no secrets in code.
   *Recommendation:* the output spec `docs/output-specs/markdown-report.md` keeps only
   these:
   - no secrets in the report
   - grounded numbers
   - the requested columns and questions covered
   - a size limit on the report

   It marks the rest not applicable, with the reason: a report isn't executed.
4. **How big a CSV can the agent take?** A very wide or long file can exhaust the
   token budget, or the time `profile_csv` takes.
   *Recommendation:* add no new limit or option. `profile_csv` streams rows with the
   standard library, and `session_token_budget` already caps the session. The
   budget-exhaustion eval case shows the refusal is clean. A real limit goes to the
   agent tech-debt tracker if it is needed.
5. **How does the reviewer get the report?**
   *Recommendation:* through `read_report`, free and path-checked to the work item.
   The reviewer has both an output schema and a tool, and `AnthropicLlm` doesn't declare
   `output_schema_and_tools`. So `set_model_response` needs a free entry. Spec A00
   confirms this against ADK 2.14.0.
