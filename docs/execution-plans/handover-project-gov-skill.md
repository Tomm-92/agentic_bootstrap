# Handover: governance-check skill (202612042225TW)

Written 2026-12-04 at the end of the session that drafted the intent and spec. The next
session starts from here.

## Goal

Build a skill, backed by a deterministic script, that the owner can run at any time. It
checks that every control in `docs/bootstrap-implementation/project_governance.md` is:

- implemented;
- still backed by valid evidence;
- still enforced;
- not weakened or overlooked.

## Where it stands

| Step | State | File |
| --- | --- | --- |
| Intent | Accepted by Tom Wilkinson, 2026-12-04 | `docs/execution-plans/intent/202612042225TW-governance-check.md` |
| Spec | **Draft, awaiting the owner's acceptance** | `docs/execution-plans/spec/202612042225TW-governance-check.md` |
| Plan | Not started | |
| Branch | Not created. The session ran on `main`. | |
| Code | None written | |

Nothing is committed yet. The intent and spec are untracked files on `main`.

The untracked `202612042212TW-build-telemetry` intent and spec belong to a separate
change. Leave them alone, and don't commit them on this change's branch.

## Decisions made

The owner accepted every recommendation in the intent's open questions:

1. **A script plus a thin skill.** `scripts/check_governance.py` does the
   deterministic checks. `.claude/skills/governance-check/SKILL.md` runs it and adds
   judgement checks: `by` text against the code, "Known gaps" accuracy, and catalogue
   drift.
2. **Baseline.** The doc's catalogue plus git history. No stored snapshot.
3. **No live refusal attempts.** The report lists "After the run" step 3 as owner-run
   checks.
4. **`project_governance.md` controls only.** The `agent_governance.md` controls (A01 to
   A05) are listed as `not enforced yet`.
5. **No CI job** in this change.
6. **Terminal report only.** No record file.

The spec then made one change to decision 2, which the owner hasn't confirmed yet. It
uses one baseline, the earliest activation commit (the arming commit), with a
`--since <ref>` override. The intent recommended one baseline per control. The spec's
Design section explains the change: per-control baselines would report the same change
several times.

## What the spec defines

- **The script.** Read-only and free: no network, no paid calls, no `.env`. It
  reports `pass`, `fail` or `can't check` per active control, on these checks:
  - **Registry coverage.** A registry keyed by `(rule ID, by)` must match the active
    controls exactly.
  - **Evidence.** The control's ledger row is `pass`, and the paths and tests it cites
    exist. The cited tests run and pass, never with `-m integration`.
  - **Wiring.** Settings hooks, deny and ask rules, sandbox flags, `core.hooksPath`,
    workflow steps, and the protected paths read from `AGENTS.md`.
  - **Local settings.** `.claude/settings.local.json` is checked for overrides, reading
    only the keys checked (SEC-002).
  - **Weakening against the baseline.** Covers rules, thresholds, allowlists, tools,
    settings, workflows and `.githooks/`.
- **The skill.** Runs the script and pastes its output unchanged. Then it adds the ND
  checks and a summary table. It never edits files and starts no subagents.
- **Tests.** `tests/governance/test_check_governance.py`, covering:
  - each weakening kind;
  - each check kind;
  - Evidence-cell parsing;
  - the baseline lookup, in a temporary git repo;
  - registry coverage of the real catalogue;
  - a direction for every threshold key.
- **Files:**
  - `scripts/check_governance.py` (new);
  - `scripts/check_activation.py`, where `_proven` is renamed to `proven` for reuse;
  - `tests/governance/test_check_governance.py` (new);
  - `.claude/skills/governance-check/SKILL.md` (new);
  - one line in `README.md`.

  None of them is a protected path, so no proposal is needed.

`spec-security` found one issue: settings files can hold an `env` block with
credentials. The spec now fixes it in requirement 7. SEC-001, DATA-001 and DEP-001 had
no findings.

## Open concerns (from the spec)

1. **Owner-approved relaxations keep reporting `fail`.** They do so until the owner
   passes a newer `--since`. The report names the commits behind each finding.
2. **The history is one squashed commit,** so today's baseline is `Initial commit`.
3. **Activating or rewording a control now needs a registry entry,** or the unit tests
   fail. `governance/README.md` is protected, so documenting this step would need a
   proposal.
4. **The first run will fail on four stale ledger rows.** They cite
   `proposals/0001/.github/workflows/governance.yml`, which is now at
   `.github/workflows/governance.yml`. Correcting the ledger is an owner action.
5. **Each run takes tens of seconds,** because it runs the cited hook tests.

## Next steps

**Owner:**

1. Review the spec. In particular, confirm the single-baseline change and concerns 1
   and 3. Then set `Status: accepted` and fill in `Accepted by:`.
2. Start a new Claude Code session in **plan mode**: `claude --permission-mode plan`.
   Auto mode is allowed only once the spec is accepted (README, "When to use auto
   mode").

**Next session (agent):**

1. Read `AGENTS.md`, `governance/rules.yaml`, this handover, and the intent and spec.
2. Check that the spec says `Status: accepted`. If not, stop and ask.
3. In plan mode, plan from the spec. Write the plan, once approved, to
   `docs/execution-plans/plan/active/202612042225TW-governance-check.md` from
   `docs/execution-plans/templates/plan.md`. Its `scope_paths` are the five files above
   plus `docs/execution-plans/**`. Its rules are GOV-002, GOV-004, GOV-007, SCOPE-001,
   SCOPE-002, EVID-001 and COST-001.
4. Create the branch `feature/governance-check` from `main`. Commit the intent, spec,
   plan and this handover together, with these trailers:

   ```text
   Governance: <git rev-parse HEAD:governance>
   Plan: 202612042225TW
   ```

5. Build in this order:
   1. the `proven` rename;
   2. the script's check kinds and weakening comparisons, with their tests;
   3. the registry, with its coverage test;
   4. the skill;
   5. the README line.
6. Run the script on the repo. Record its findings in the plan, and list the stale
   ledger rows as owner actions.
7. Run the checks, or ask the `verifier` subagent to, and paste the output into the
   report. Then move the plan to `docs/execution-plans/plan/completed/` and delete this
   handover.
