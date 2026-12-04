# Spec 202612042114TW: multi-agent-example

Intent: [202612042114TW-multi-agent-example](../intent/202612042114TW-multi-agent-example.md)
Status: draft
Accepted by: <owner>, <YYYY-MM-DD>

<!-- Copy to docs/execution-plans/spec/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts plan mode. -->

## Requirements

1. `app/agent.py` defines `root_agent` as an adaptation of ADK's
   `contributing/samples/multi_agent/hello_world_ma/agent.py` at tag `v2.14.0`. The
   root agent `root_agent` has two sub-agents, `roll_agent` and `prime_agent`. The
   placeholder agent and `get_project_status` are gone.
2. `roll_agent` has one tool, `roll_die(sides: int)`. It returns
   `{'status': 'success', 'roll': n}` with `1 <= n <= sides`, or
   `{'status': 'error', 'error': ...}` when `sides < 1`.
3. `prime_agent` has one tool, `check_prime(nums: list[int])`. It returns
   `{'status': 'success', 'primes': [...]}`, listing the primes in `nums` in input
   order without duplicates.
4. Only `root_agent` sets `model`, and it stays
   `AnthropicLlm(model='claude-haiku-5-5')`. Every agent has a `description` that
   says how it differs from its peers.
5. `app.app` still wraps `root_agent` in `App(name='app', ..., plugins=[GovernancePlugin(REPO)])`.
6. `proposals/202612042114TW/governance/tools.yaml` lists `roll_die`,
   `check_prime` and `transfer_to_agent` at tier `free`, with empty `paths` and
   `targets`, and drops `get_project_status`. Without the `transfer_to_agent` entry,
   the plugin denies every hand-off (checked: today it returns
   `TOOL-001: transfer_to_agent has no tier in governance/tools.yaml`).
7. Unit tests, through the governed `App` and the scripted fake model, show that:
   a. "roll a die and check if it's prime" runs root → `roll_agent` (`roll_die`) →
      `prime_agent` (`check_prime` with the rolled number) → a final text reply, with
      no tool call denied;
   b. `roll_die` stays in range and returns an error for `sides < 1`;
   c. `check_prime` handles 0, 1, 2, composites, primes and duplicates.
   Test 7a needs the proposal applied, so it lands with the build and fails until
   the owner applies `tools.yaml`. See Concerns.
8. `scripts/local_session.py`, run without `--real`, scripts the same
   roll-then-check conversation through the governed app. It spends nothing, and it
   prints both sub-agents' results and the final reply.
9. README's placeholder references (line 8, and the `local_session` example at line
   338) describe the example agent instead.
10. ruff, vulture, mypy and the unit tests pass, including
    `test_adk_conventions.py`, unchanged.

## Design

**Agent tree.** The three agents keep the sample's names, instructions and routing:
the root delegates rolls to `roll_agent` and prime checks to `prime_agent`, and chains
them for "roll then check". Sub-agents keep the default mode, so delegation happens
through LLM transfer (`transfer_to_agent`), as in the sample. ADK lets a sub-agent
transfer to its parent or a peer, which is how `roll_agent` hands the roll on to
`prime_agent`.

**Adaptations from the sample**, each needed for this repo's conventions or for
ADK 2.14:

| Sample | Here | Why |
| --- | --- | --- |
| No `model`; Gemini default | `AnthropicLlm('claude-haiku-5-5')` on the root | MODEL-001 allowlist, and only the root sets a model |
| Gemini `safety_settings` on each agent | Removed | Gemini only, and has no effect on `AnthropicLlm` |
| `global_instruction` on the root | Folded into the root's `instruction` | Deprecated in ADK 2.14 |
| `ExampleTool` few-shot examples | Removed | Intent question 3. The instructions carry the routing, and it is one less tool for the policy |
| Tools return `int` / `str` | Return a dict with `status` | `app/AGENTS.md` tool convention |
| `random.randint` and a `PYTEST_CURRENT_TEST` check | `secrets.randbelow(sides) + 1`; tests assert the range | No test hooks in product code, and no Bandit `S311` suppression needed |
| One-line docstrings | `Args:` and `Returns:` sections | `test_tool_schemas_are_complete` |

**Attribution.** `app/agent.py` opens with a comment that names the source path and
tag, keeps Google's copyright line and Apache 2.0 notice, and says the file was
modified, as section 4(b) of the licence requires.

**Scripted session.** `ScriptedLlm` in `scripts/local_session.py` replies by turn,
based on the last function response in the request: no response yet → transfer to
`roll_agent`; transfer response in `roll_agent` → `roll_die(6)`; `roll_die`
response → transfer to `prime_agent`; transfer response in `prime_agent` →
`check_prime([roll])`; `check_prime` response → text. The plan settles how it tells
the two transfer responses apart, from the request's agent context.

**Options rejected:**

- *Copying the sample verbatim into a second package.* `test_adk_conventions.py`
  requires `app` to be the only agent folder, the profile names one agent tree, and
  the Gemini default model isn't allowlisted.
- *`mode='single_turn'` sub-agents or a `Workflow` graph,* which the planned
  product agent uses (`agent_governance.md` disallows transfer on every sub-agent,
  so the executor sees only the approved intent, SPEC-001). The intent chose ADK's
  default transfer path, so the deployment test covers what most ADK agents use. A
  `Workflow` would mean importing a different sample.
- *Giving `transfer_to_agent` a policy bypass in `app/governance.py`* instead of a
  `tools.yaml` entry. That would hard-code an exception to TOOL-001. A tier entry
  keeps it visible and reviewable.
- *Keeping `ExampleTool`.* It works through a request processor, not a call, so the
  policy wouldn't deny it. But it adds tokens to every request for no test value.

## Out of scope

- Setting `governance/profile.yaml` purpose keys, or running `agent_governance.md`.
- `context_cache_config` on the `App`. ADK warns that transfers without it re-send
  the prompt uncached. That's a cost tuning for the real agent, not this fixture.
- The deployment infrastructure itself.
- `docs/bootstrap-implementation/` mentions of the placeholder. Those are the
  historical build instructions.
- Real-model runs in the build session (COST-001).

## Policies checked

- `spec-security` report:
  - TOOL-001: no finding. Requirement 6 tiers `roll_die`, `check_prime` and
    `transfer_to_agent` in `tools.yaml` through the proposal, and the default deny is
    untouched (the policy-bypass option is rejected in Design). The `free` tier on
    `transfer_to_agent` is carried as Concern 1.
  - DEP-001: no finding. No library, tool or service is added. `secrets` is
    standard library.
  - DATA-001: no finding. The only data flow is the owner's `--real` session, which
    sends prompts to `api.anthropic.com`, already in `allowlists/services.yaml`. No
    new exporter or endpoint.
  - SEC-002: no finding. The model key still comes from the environment through
    `AnthropicLlm`. The tools handle no credentials, and the sample's card-collecting
    alternative (`task_sub_agent`) was rejected in the intent.
  - FS-001: no finding. Neither tool writes files.
  - SBX-001: no finding. Nothing generated is executed or scanned.
  - Not touched: SEC-001.
  - No rule conflicts with another.
- `governance/rules.yaml`:
  - **TOOL-001**: every tool the tree calls, including ADK's `transfer_to_agent`,
    gets a tier through the `tools.yaml` proposal. No policy code changes.
  - **GOV-002 / GOV-007**: `tools.yaml` is protected, so it goes to
    `proposals/202612042114TW/`. Once the owner applies it, the branch changes a
    protected path, so it must be a `governance/` branch: rename
    `feature/multi-agent-example` to `governance/multi-agent-example` before the next
    commit. The plan's `## Next session` section is committed before the hand-over.
  - **GOV-006**: applying the proposal changes the governance hash and ends this
    session. Requirement 7a and the scripted-session run are checked in a new session.
  - **MODEL-001**: one model, `claude-haiku-5-5`, already allowlisted for `executor`.
  - **COST-001**: unit tests and the scripted session use fake models. The owner
    runs the one `--real` session in manual mode.
  - **DEP-001**: no new dependencies. `secrets` and `random` are standard library.
  - **SCOPE-001/002**: the plan's `scope_paths` are `app/agent.py`,
    `scripts/local_session.py`, `tests/unittests/test_agent.py`, `README.md`,
    `proposals/202612042114TW/` and the plan's own docs.
  - **FS-001, SBX-001, DATA-001**: the tools write no files, run no generated code
    and contact no service.
  - **GOV-005, EVID-001, OBS-001**: unchanged. The plugin covers every agent in the
    tree, so sub-agent events are stamped and traced like the root's.
  - **REV-001, SPEC-001, VER-001**: planned controls for the real product agent. This
    fixture has no reviewer or intent artifact, and the profile's purpose stays null.
- `docs/records/security.md`: no secrets, data stores, credentials or network access
  are added. Tool inputs are integers from the model.
- `app/AGENTS.md`: root-only model, descriptions, per-agent tools, typed tools with
  `Args:` and `Returns:` and a `status` dict all hold. Chat-mode transfer doesn't
  break the delegation convention, which bans `AgentTool` and doesn't rule out
  transfer. No callback enforces the routing, as in the sample.

## Concerns

1. **`transfer_to_agent` as a `free` tool.** Tiering ADK's built-in routing tool
   means any future sub-agent can be reached without confirmation. That's right for
   this fixture. The real agent's design (`agent_governance.md`) should revisit it,
   for example with `mode='task'` delegation, which needs no transfer.
2. **Test 7a fails until the proposal is applied.** The build session can't apply
   it (GOV-002), and the stop hook blocks a turn whose tests fail. Option A: the build
   session lands 7a marked `xfail(strict=True, reason='needs tools.yaml from
   proposal 202612042114TW')`, and the new session removes the marker after the owner
   applies the proposal. Option B: the owner applies the proposal before the build,
   in its own commit on this branch. Recommendation: **B**. It keeps the tests
   honest, the code edits need the new tiers anyway, and the build then starts in a
   new session under the new hash.
3. **Different from the planned product agent.** `agent_governance.md` builds the
   real agent with delegated sub-agents and transfer disallowed (SPEC-001). Once
   that runs, this example is replaced, and `transfer_to_agent` should come out of
   `tools.yaml` unless the new tree needs it.
