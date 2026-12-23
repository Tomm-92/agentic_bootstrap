# Intent 202612231702TW: agent-csv-report

Author: Claude Code (`/agent-builder design`), from the owner's answers, 2026-12-23
Status: accepted
Accepted by: Thomas Wilkinson, 2026-12-23

<!-- Copy to docs/execution-plans/intent/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts the spec. -->

## Problem

The product agent in `app/` is still the bootstrap's dice-and-primes sample. It has no
purpose of its own, and the purpose keys in `governance/profile.yaml` are null or empty.
The runtime controls that depend on a purpose are `planned`, not built: SPEC-001,
SBX-001, VER-001 and REV-001, and parts of SEC-002, DATA-001, DEP-001 and MODEL-001.

The owner wants an agent that turns a CSV file into a short report whose numbers can be
trusted. Nothing does that today, and nothing would govern it if it did.

## Proposed outcome

A governed ADK agent in `app/`:

- **Purpose:** Analyses a CSV file the user names and writes a short Markdown report of
  its key statistics and findings.
- **Output:** a Markdown report file.

Once this is done:

1. **The user approves first.** The user and the planner agree an **Analysis request**,
   the intent artifact. The agent reads no CSV and writes no report before approval.

   | Field | Required | Default |
   | --- | --- | --- |
   | `csv_file` | yes | none |
   | `title` | yes | none |
   | `columns` | no | every column |
   | `questions` | no | a general overview |
   | `statistics` | no | count, missing, mean, median, min, max and top values |

2. **The tree is the smallest the fixed roles allow.**
   - `root_agent`, the planner, talks to the user. Its only tools are `propose_intent`
     and `approve_intent`.
   - `analyst_agent`, the one executor, receives only the approved request.
   - `run_verify` is a tool, not an agent.
   - `reviewer_agent` is read-only, and runs on `claude-sonnet-5-5`. The planner and
     executor run on `claude-haiku-5-5` (REV-001).
3. **Every tool has a tier** (TOOL-001).

   | Tool | Tier | What it does |
   | --- | --- | --- |
   | `propose_intent` | free | Stores the draft request in session state. |
   | `approve_intent` | confirm | On approval, opens `output/<work item>/`. |
   | `profile_csv` | free | Read-only. Computes the statistics with Python's standard `csv` and `statistics` modules, from `input/<file name>` only. |
   | `write_report` | confirm | Writes `report.md` and `stats.json`. The statistics come from state, never from the model. |
   | `run_verify` | confirm | Verifies the report in the sandbox. |
   | `read_report` | free | Read-only. The reviewer's only tool, limited to the work item. |

4. **The CSV comes only from a gitignored `input/` folder** at the repo root, so user
   data isn't committed and the agent can't read elsewhere.
5. **Every report is verified** in a sandbox with no credentials and no network, by three
   free, deterministic stages (SBX-001, VER-001).

   | Stage | Tool | Critical: blocks delivery | High: the user must acknowledge |
   | --- | --- | --- | --- |
   | `secrets` | gitleaks | Any finding | — |
   | `conformance` | a Python script | The approved title, or a requested column or question, is missing | — |
   | `content` | a Python script | A number is in neither `stats.json` nor the approved request | An email address, phone number or card number |

6. **The remaining agent controls are built:** the evals, intent telemetry, the quality
   score areas and the activation proposal (`A04`, `A05`). A control is proposed `active`
   only with passing evidence.

**The MVP is only this.** These features are left out, and each gets a row in
`docs/agent_feature_backlog.md` with Source `interview`:

| Feature | In the MVP instead |
| --- | --- |
| Redact secrets and personal data in CSV cells before the model sees them | Top values reach the model, session log and traces. See open question 2. |
| Charts, and other formats such as HTML or PDF | Markdown text only |
| A row, column or file-size limit on the CSV | `session_token_budget` is the only limit |
| An LLM judge in the content stage | A free, deterministic script |

## Affected users and systems

- **The agent's users** put a CSV in `input/`, and approve the request and the writes.
- **The owner** accepts this intent and its spec, applies the proposals, runs the owner
  batch, and signs off `docs/records/security.md`.
- **The product agent in `app/`:** the new tree replaces the dice/prime tree.
- **Protected paths, through `proposals/202612231702TW/`:**
  - `governance/profile.yaml` and `governance/tools.yaml`
  - `governance/thresholds.yaml`: `eval_runs` goes from 5 to 3
  - `governance/rules.yaml`: the final activation proposal
  - `.claude/settings.json`: an `ask` rule for the paid eval script
  - `app/AGENTS.md` and `.claude/skills/adk-review/SKILL.md`: the reviewer may set `model`
  - `.github/workflows/evals.yml`, which is new
- **Scripts, docs and tests:** the sandbox, `verify.sh`, the eval script, the output spec,
  `ARCHITECTURE.md`, `README.md`, the records, the trackers and the agent's tests.
- **Not affected:** the allowlists, the coding-agent evals, and the existing CI workflows.

## Constraints

- **COST-001, the paid-model approval.** Accepting this intent approves exactly:
  - **`A03`:** one end-to-end session on a sample CSV.
  - **`A04`:** one eval run of 5 cases × `eval_runs` = 3, which is 15 sessions.

  Each session is capped at `session_token_budget`, 200,000 tokens. Both run from the
  owner batch, in manual mode. The evals workflow's nightly and pull-request spending is
  not approved, and no other paid call is.
- **`eval_runs: 3` relaxes a threshold.** `scripts/check_governance.py` reports a lower
  value as a weakening until the owner accepts it in
  `governance/reviewed_baseline.yaml`. With `eval_pass_rate_floor` at 0.8, all 3 runs of
  a case must pass.
- **GOV-002, GOV-006 and GOV-007.** Protected paths change only through the proposal
  folder. All work is on `governance/agent-build-csv-report`, under this one plan.
  Applying the first proposal changes the governance hash, so the build is a new session.
- **FS-001 and DATA-001.** The agent writes only under `output/<approved work item>/`.
  CSV content goes only to `api.anthropic.com`, which is already allowlisted, and to the
  existing local session log and telemetry.
- **DEP-001.** No package ecosystems and no external targets, so there is no
  `add_dependency` tool. The runtime DEP-001 rows are `deferred` for that reason. The
  agent gains no third-party Python dependency.
- **No Docker in Claude Code sessions.** The sandbox integration tests, the end-to-end
  run and the eval gate go to the owner batch.
- **It must stay comparable with the baseline** in `docs/records/build-baseline/`: the
  same agent, from the same purpose inputs.

## Open questions

1. **CSV content is a prompt-injection path to the executor.** Column names and top
   values reach it through `profile_csv`, past the planner boundary.
   *Recommendation:* limit it and record what remains. Return only aggregates and a few
   shortened top values, keep every executor write `confirm` and inside the work item,
   and plant an instruction in a CSV cell in the injection eval case.
2. **Secrets and personal data in a CSV reach the model before any stage runs.**
   Verification protects the report, not the model's context.
   *Recommendation:* accept this for the MVP. Add it to the readiness checklist in
   `docs/records/security.md` for the owner to sign off, and tell users in `README.md` to
   keep such files out of `input/`.
3. **The agent can't be deployed yet.** `agent_governance.md` calls the MVP deployable
   through `agent_deployment.md`. That file refuses any agent with a `confirm` tool or
   the Docker sandbox, and these requirements need both.
   *Recommendation:* leave deployment out of scope. The sandbox gap is already in
   `docs/bootstrapper_tech_debt_tracker.md`. Add a row for the missing confirmation flow
   in `app/server.py`.
4. **When do the dice/prime entries leave `tools.yaml`?** The live agent uses them until
   the build replaces its tree.
   *Recommendation:* keep them in the first proposal, and remove them in the final one.
5. **Which operational requirements apply to a report that is never executed?**
   *Recommendation:* no secrets, grounded numbers, the requested columns and questions
   covered, and a length limit. The output spec marks the rest not applicable, with the
   reason.
