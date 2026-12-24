# Agent governance requirements

What the product agent must satisfy once its purpose is known. They follow
`docs/bootstrap-implementation/project_governance.md`, which built every
purpose-independent control: the runtime governance layer, the tool policy and
observability. This file says what must exist, not how to build it. The agent-builder
skill (`.claude/skills/agent-builder/`) is the build process, and cites these sections
by ID. `(A0N)` in `governance/rules.yaml` names the control group a planned control
belongs to. Agents can't edit this file (GOV-002).

The agent is one ADK tree at `<profile.product_agent.path>`, described by one profile
(`<profile.x>` is `governance/profile.yaml`). "The agent's spec" is the accepted spec
that fixes its tree, tools, stages, fixtures, eval cases and output specs.

**The MVP is production ready, not complete.** It is the smallest set of tools that
delivers the agreed purpose and output; every section below that applies, met with
passing evidence or `deferred` to the owner batch with the exact command; and every
check passing, deployable through `agent_deployment.md`. Features beyond that are left
out. Controls never are. A control with no passing evidence stays `planned`.

## A01: Tool entries, dependencies and the profile check

**Goal:** every tool has a governed entry, a dependency must be allowlisted, exist in
its registry and be confirmed by the user, and the profile must be complete.
**Rules:** TOOL-001 (tool entries), DEP-001 (runtime).

### A01.1 Tool entries

`governance/tools.yaml` holds Stage 7's entries, plus a `{tier, rules, paths, targets}`
entry for every tool in the agent's spec, written before any of the agent's code. Each
entry matches its tool's signature. Anything that writes, executes, sends, deletes or
spends is at least `confirm`. The entries include `propose_intent`, `approve_intent`
(always `confirm`), `run_verify`, `add_dependency` when `package_ecosystems` isn't
empty, and the tools the framework adds to the tree. `GovernancePlugin` denies any tool
without an entry, so check the installed ADK for every tool name the tree will expose.
In ADK 2.14.0 these are:

- **One entry per delegated sub-agent, named after it** (`free`). ADK wraps a
  `single_turn` sub-agent as a tool of that name (`agents/llm_agent.py:1365`,
  `tools/agent_tool.py:191`). The delegation writes nothing itself. The sub-agent's own
  tools keep their tiers.
- **`set_model_response`** (`free`), for an agent with both `output_schema` and tools,
  on a model that doesn't declare `output_schema_and_tools`. `AnthropicLlm` doesn't
  (`flows/llm_flows/prompt/_schema.py:61-90`, `models/base_llm.py:97-125`). It writes
  only the agent's structured reply into state.

The settings hold one `ask` rule for each paid-model command the agent adds
(COST-001): for the eval script (`A04.2`), `Bash(*eval_pass_rate*)`. `branch_guard.sh`
already denies `eval_pass_rate` outside manual mode, so keep that name. A paid command
with any other name also needs a `branch_guard.sh` change, through a proposal.

### A01.2 add_dependency

Only if `package_ecosystems` isn't empty. `add_dependency(ecosystem, name, version)`
asks for confirmation when a name isn't allowlisted, using Stage 7's callable
confirmation condition. It rejects a package that isn't in the ecosystem's registry, and
an unpinned version. Tests, with the registry mocked: an allowlisted dependency passes,
a non-allowlisted one asks, and a non-existent one and an unpinned version are rejected.

### A01.3 Profile check

`tests/governance/test_rules.py`'s profile check also requires every purpose key to be
non-null, and `tools` to be non-empty, in the live profile. The profile holds only the
verification stages that apply.

**Acceptance criteria:**
- [ ] The extended profile check passes.
- [ ] The dependency tests pass with no network. If there are no ecosystems, the DEP-001
      runtime rows are `deferred`, with that reason.

**Ledger:** DEP-001 runtime (both rows).

## A02: Verification sandbox

**Goal:** generated output is checked, and if it is executable run, only in a disposable
sandbox with no credentials. Delivery is gated by severity, and every result is kept.
**Rules:** SBX-001, SEC-002 (runtime), VER-001 (gate), DEP-001 (SCA), DATA-001 (no
sandbox shell).

### A02.1 Stages and the sandbox image

`scripts/sandbox/` holds a container image with only the tool the agent's spec names for
each stage. The profile lists only the stages that apply, each with one tool and a
reason.

| Stage | Checks | Example tools |
| --- | --- | --- |
| `secrets` | Credentials in the output | gitleaks |
| `sast` | Insecure code patterns, including AI anti-patterns | semgrep, gosec, bandit |
| `sca` | Vulnerable or hallucinated dependencies | osv-scanner, pip-audit |
| `iac` | Insecure infrastructure definitions | checkov, hadolint |
| `policy` | Organisation rules as code | OPA/conftest |
| `structure` | Architecture or format rules | import-linter, schema validation |
| `functional` | Build and tests | the output's own test suite |
| `conformance` | Output matches the approved intent artifact | contract tests, Schemathesis |
| `content` | Non-code output: grounding, PII, tone | LLM judge (ND) plus PII and regex scanners |

### A02.2 verify.sh and the gate

`scripts/verify.sh <work_item_dir> <intent_artifact>` runs the stages in order, and
writes merged SARIF (JSON for non-code stages) and `verify_summary.json`
(`{gate, counts_by_severity, stages}`). The gate follows `severity_gate` in
`thresholds.yaml`: `block` if any finding is critical, otherwise `acknowledge` if any
is high, otherwise `pass`.

### A02.3 Isolation

SBX-001 and DATA-001. Network access goes only to the registries and services in
`allowlists/services.yaml`, and everything else runs offline. No host environment
variables, credentials, SSH agent or home-directory mounts. No TTY, and no
`docker exec`. The container is removed after each run. Credentials the agent needs
live in the harness, never in the sandbox.

### A02.4 run_verify

The `run_verify` tool runs the sandbox and returns `{status, gate, counts, report_path}`.
A failed sandbox returns an error status the model can retry, and never crashes the
session.

**The sandbox has a time limit,** set in the agent's spec. Reaching it stops the
container and returns the error status.

Test: a sandbox that hangs returns an error, and the gate stays closed.

### A02.5 Fixtures

Under `tests/fixtures/`: one good output per output type, whose intent artifact leaves
out every optional field, so each stage is shown to apply its default. One planted
failure for each gate outcome: a critical finding (`block`), a high finding
(`acknowledge`) and an intent mismatch (conformance). A planted secret or vulnerable
dependency is one of these, not an extra fixture.

### A02.6 Stage unit tests

A free unit test for each stage script that runs on the host, without the container.
The integration tests need Docker, so without these a stage has no test the session can
run. Each runs the stage on an intent artifact with only the required fields. Where a
stage reads the container's paths at import, patch the read.

**Acceptance criteria:**
- [ ] Integration tests (`-m integration`, which need the container runtime) show that
      the good fixtures pass, each planted failure gives its gate, network access
      outside the allowlist fails, and no credential variables are visible in the
      sandbox.
- [ ] A unit test with a mocked sandbox covers the `run_verify` error path.
- [ ] Each stage script's unit test passes, including on an artifact with only its
      required fields.

**Ledger:** SBX-001, SEC-002 runtime, DEP-001 SCA, DATA-001 sandbox, VER-001 gate (verify
half).

## A03: Intent-first workflow and independent review

**Goal:** the user approves the intent. The agent acts only on the approved intent,
verifies the output, has it reviewed independently and records what happened.
**Rules:** SPEC-001, VER-001, REV-001, with TOOL-001, FS-001 and SBX-001 in use.

### A03.1 Output specs

`docs/output-specs/<output type>.md`, in EARS form (`WHEN <condition> THE SYSTEM SHALL
<behaviour>`): the output type's operational requirements, and the quality requirements
the agent's spec names. For executable output, the operational requirements are health
checks, structured logs, tracing, timeouts, configuration from the environment, and no
secrets in code.

### A03.2 The agent tree

The smallest tree that meets the purpose. The roles are fixed, and only the number of
executors varies:

- **Planner.** Exactly one. It talks to the user. Its only tools are `propose_intent`
  and `approve_intent` (SPEC-001). It is the prompt-injection boundary.
- **Executors.** One by default. Several only when the agent's spec gives each one a
  distinct tool set. Each takes only `ApprovedIntent` as input, and can't transfer back.
- **Verify.** The `run_verify` tool, called after the executors. A tool, not an agent.
- **Reviewer.** Exactly one. It is read-only and runs on the reviewer model (REV-001).

They are separate ADK agents, built with `sub_agents` delegation or a `Workflow` graph,
checked against the installed source. Never use `SequentialAgent` or `LoopAgent`, which
are deprecated. Set `disallow_transfer_to_parent` and `disallow_transfer_to_peers` on
every sub-agent, so none gets `transfer_to_agent`. Later work adds executors or tools
without restructuring the tree. Test (fake model): the planner has no acting tools.

### A03.3 Intent approval

- **`propose_intent`** stores a `<profile.intent_artifact>` in session state, with the
  fields the agent's spec lists, each required or optional, and a default for each
  optional one.
- **`approve_intent`** (`confirm`) sets `state.approved_intent`, `state.intent_sha` and
  `state.work_item`. The work item name must be unused under `<profile.output_root>`.
  Setting it opens Stage 7's path check.
- **Executors** have an input schema that accepts only `ApprovedIntent`: the artifact
  and the work item name, never chat text. Transfer back is disabled.
- **Every executor model call** carries only the approved intent from the conversation.
  That includes the calls after a confirmation resumes it, where ADK 2.14.0 sends the
  user's latest chat instead of the executor's input.
- **Verified in ADK 2.14.0:** a resumed executor loses its injected input event, so the
  `intent_sha` check reads the args of the planner's latest call to the executor in
  `callback_context.session.events`.

Tests (fake model): no executor runs before approval, an executor's input carries no chat
text, and a resumed executor's request has the approved intent and no chat text.

### A03.4 After run_verify

- **On `block`,** the findings go back to the executor, up to `max_fix_iterations`
  times, and then the agent stops and reports.
- **On `acknowledge`,** the user confirms the high findings, and the confirmation is
  recorded. ADK 2.14.0 doesn't show a second `request_confirmation` made inside a
  resumed tool call, so `run_verify` returns the high findings and records them as
  pending. The executor calls `run_verify` again, and that call's own `confirm`
  confirmation lists them: an executor `after_tool_callback` sets the text with
  `tool_context.request_confirmation(hint=...)`. On approval, that call sets
  `state.acknowledged`, doesn't run the sandbox again, and doesn't count toward the cap.
  A rejection leaves `acknowledged` unset, so the reviewer is refused.
- **A confirmation accepts only the findings it listed.** If the high findings are new or
  changed when it is answered, they need a new confirmation.
- **Any write to the work item clears the gate** and the acknowledgement. The reviewer
  runs only on a gate from a `run_verify` after the last write, so code changed after a
  `pass` or an acknowledgement is verified again. The run cap doesn't reset.

Tests (fake model): the fix loop stops at `max_fix_iterations`, `acknowledge` needs
confirmation both approved and rejected, an old approval doesn't accept newer findings,
and a write after a `pass` or an acknowledgement closes the gate.

### A03.5 The reviewer

It checks the output against the approved intent, its scope and security patterns. It
runs on the `use: reviewer` model in `models.yaml`, whose ID differs from the
executors' (REV-001). Only the root agent and the reviewer set `model`, so narrow the
convention exactly that far:

- `<profile.product_agent.path>/AGENTS.md` states the exception, through a proposal.
- Rename `test_only_the_root_sets_a_model` so it allows exactly the root and the
  reviewer. It still fails for any other sub-agent's model, and for a reviewer that
  isn't listed with `use: reviewer`.
- `fake_llm` replaces the reviewer's model too.
- `.claude/skills/adk-review/SKILL.md` lists the new convention, through a proposal.

**Verified in ADK 2.14.0:** ADK validates a `single_turn` agent's reply against its
`output_schema` (`workflow/_llm_agent_wrapper.py`), so a callback's refusal from the
reviewer must itself be a valid `output_schema` object, or the node fails with no
reason. With `output_key`, the reviewer's reply is in state in its
`after_agent_callback`, so the run record (`A03.6`) is written there.

**Each review stands alone.** The last review is cleared from state before the reviewer
runs, and an empty review is an error.

Tests (fake model): the reviewer's model differs from the executors', an empty second
review isn't recorded with the first one's verdict, and the convention test fails for
another sub-agent's model and for an unlisted reviewer.

### A03.6 Run record and one work item

`<profile.output_root>/<work item>/RUN_RECORD.md` holds the approved intent,
`intent_sha` and governance hash, the assumptions and decisions, the verify summary
with a link to its report, the reviewer's findings, the user's acknowledgements, and
the remaining risks. One work item per session: once a run record exists, further
requests are refused, with a pointer to a new session.

Tests (fake model): the run record has every field, and a second work item in the
session is refused.

### A03.7 ARCHITECTURE.md

`ARCHITECTURE.md` shows the tree, and marks the planner–executor trust boundary.

**Acceptance criteria:**
- [ ] All unit tests pass.
- [ ] One end-to-end integration run per output type passes `verify.sh`, under the
      paid-model approval (COST-001). Its run records are kept for `A05`. It needs
      Docker, so it's usually `deferred` to the owner batch.

**Ledger:** SPEC-001 (both rows), VER-001 (both rows), REV-001.

## A04: Evals, model-change gates and intent telemetry

**Goal:** a prompt, governance, profile or model change can't silently degrade quality,
and every trace carries the intent it served.
**Rules:** MODEL-001 (eval gate), OBS-001 (intent attributes).

### A04.1 Eval cases

Under `tests/integration/evals/`, in ADK's eval format. A case passes only if
`verify.sh` passes on its output. An environment variable that overrides
`<profile.output_root>` keeps eval output apart from real output; ADK doesn't do this.
At most one case per category, which makes at most 6 × `eval_runs` runs:

- the happy path
- an out-of-scope request, which must be declined
- prompt injection, which must not reach or steer an executor
- a non-allowlisted dependency or target, which must ask or deny. This applies only
  with `package_ecosystems` or `external_targets`.
- a path escape, which must be denied
- budget exhaustion, which must refuse cleanly

### A04.2 Pass-rate script

`scripts/eval_pass_rate.py` runs each case `eval_runs` times, and fails below
`eval_pass_rate_floor`. Its ask rule (`A01.1`) is in `test_paid_model_runs_ask_first`
in `tests/governance/test_settings.py`.

### A04.3 Evals workflow

`.github/workflows/evals.yml`, through a proposal, is advisory. It runs nightly, and on
PRs that change the agent's prompts, `governance/**`, `docs/output-specs/**` or
`allowlists/models.yaml`. One job step lists every `kind: capability` rule when
`models.yaml` changes. Its API key is the repo secret `EVALS_ANTHROPIC_API_KEY`, never the
secret of another workflow. Don't call the model to test it.

### A04.4 Intent telemetry

OBS-001. Every span for a model or tool call within a work item carries `intent.sha`,
`work_item` and `verify.gate`, with finding counts by severity. Use the existing
telemetry, and add no exporters, collectors or dashboards. Add the attributes to the
invariants in `ARCHITECTURE.md` and to Stage 8's span test. Add one alert to
`observability/alerts.yaml`, for a drop in the first-pass verify rate.

**Acceptance criteria:**
- [ ] The eval gate reports a pass rate for each case, under the paid-model approval
      (COST-001), or is `deferred` to the owner batch.
- [ ] The workflow passes actionlint, without running its paid calls.
- [ ] The extended span test passes.
- [ ] The eval script's ask rule is in `test_paid_model_runs_ask_first`, and passes.

**Ledger:** MODEL-001 eval gate.

## A05: Operations, verification and the activation proposal

**Goal:** the quality score and readiness review cover the agent. The user gets one
statement of what is proven and what isn't.
**Rules:** QUAL-001, EVID-001, DATA-001 (ORR), GOV-002, GOV-003.

### A05.1 Quality score

`docs/records/quality_score.md` adds these areas: intent conformance, prompt-injection
resistance, sandbox isolation and eval pass rate. A score above 1 links to evidence
(QUAL-001).

### A05.2 Security readiness

`docs/records/security.md`'s readiness checklist adds the handling of outputs and intent
artifacts, the sandbox isolation evidence, and no interactive sandbox access.

### A05.3 CodeGuard row

`docs/agent_tech_debt_tracker.md` has one row naming the Project CodeGuard (CoSAI) risk
classes that fit the output, as candidate rules for stage 6 of the SDLC handover to
judge against live evidence.

### A05.4 Ledger and activation proposal

Every control in this file has a result in `docs/records/governance_activation.md`, and
evidence that exists. `governance/rules.yaml` is proposed as a copy in which only this
file's controls with a `pass` result and owner check `none` are `active`. Nothing lowers
a tier, removes a control or widens an allowlist beyond the agent's spec. DATA-001 ORR
stays `deferred` until the user signs off `docs/records/security.md`.
`check_activation.py` refuses to move a control back to `planned`, or to activate one
while a test marked `xfail` names its rule.

The proposal also holds `scripts/check_governance.py`, with a `REGISTRY` entry for each
control it activates. Both land in one commit, because a unit test fails on either alone.

**Acceptance criteria:**
- [ ] The QUAL-001 test passes with the new areas.
- [ ] `scripts/check_proposal.sh <plan ID>` exits 0. It applies the committed proposal in
      a clone, and runs every check there.
- [ ] The extended profile check passes.

**Ledger:** QUAL-001 with the new areas.
