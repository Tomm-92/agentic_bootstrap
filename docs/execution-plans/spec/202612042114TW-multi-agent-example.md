# Spec 202612042114TW: multi-agent-example

Intent: [202612042114TW-multi-agent-example](../intent/202612042114TW-multi-agent-example.md)
Status: accepted
Accepted by: Tom Wilkinson, 2026-12-04

<!-- Copy to docs/execution-plans/spec/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts plan mode. -->

**Owner decision, 2026-12-04:** treat the example as a real agent and hold the
SPEC-001 trust boundary. The sub-agents are delegated `single_turn` agents that see
only their typed input, and nothing in the tree can transfer. This overrides the
intent's recommendation on question 4 (keep transfer). The sample's agents, tools
and roll-then-check behaviour are kept.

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
4. The trust boundary. Each sub-agent:
   a. sets `mode='single_turn'`, so the root calls it as a tool named after it;
   b. sets `input_schema` to a Pydantic model that carries everything it needs:
      `RollRequest(sides: int)` for `roll_agent`, `PrimeRequest(nums: list[int])`
      for `prime_agent`;
   c. sets `include_contents='none'`, so its model request holds only that input,
      not the conversation;
   d. sets `disallow_transfer_to_parent=True` and `disallow_transfer_to_peers=True`,
      so no agent in the tree is offered `transfer_to_agent`.
5. Only `root_agent` sets `model`, and it stays
   `AnthropicLlm(model='claude-haiku-5-5')`. Every agent has a `description` that
   says how it differs from its peers. The root's instruction says to roll with
   `roll_agent`, check with `prime_agent`, and pass the roll to `prime_agent` for
   "roll then check".
6. `app.app` still wraps `root_agent` in `App(name='app', ..., plugins=[GovernancePlugin(REPO)])`.
7. `proposals/202612042114TW/governance/tools.yaml` lists `roll_agent`,
   `prime_agent`, `roll_die` and `check_prime` at tier `free`, with empty `paths`
   and `targets`, and drops `get_project_status`. It has no `transfer_to_agent`
   entry, so a transfer would be denied (TOOL-001).
8. Unit tests, through the governed `App` and the scripted fake model, show that:
   a. "roll a die and check if it's prime" runs root → `roll_agent(sides=6)` →
      `roll_die` → root → `prime_agent(nums=[roll])` → `check_prime` → a final text
      reply, with no tool call denied;
   b. after an earlier user turn, each sub-agent's model requests contain only its
      input and its own tool calls, and none of the conversation;
   c. no agent's model request offers `transfer_to_agent`;
   d. `roll_die` stays in range and returns an error for `sides < 1`;
   e. `check_prime` handles 0, 1, 2, composites, primes and duplicates.
9. A convention test checks requirement 4 on every sub-agent of `root_agent`, so a
   later sub-agent can't silently drop the boundary.
10. `scripts/local_session.py`, run without `--real`, scripts the same
    roll-then-check conversation through the governed app. It spends nothing, and
    it prints both sub-agents' results and the final reply.
11. README's placeholder references (line 8, and the `local_session` example at line
    338) describe the example agent instead.
12. ruff, vulture, mypy and the unit tests pass, including the existing
    `test_adk_conventions.py` tests, unchanged.

## Design

**Agent tree.** The root talks to the user and holds the conversation. It reaches
each sub-agent only through a tool call that ADK builds from the sub-agent's
`input_schema` (`_SingleTurnAgentTool`, added in `LlmAgent` at
`agents/llm_agent.py:1365`). The sub-agent runs with that input as its only user
message, calls its own tool, and replies with text. The reply comes back to the root
as the tool's result, `{'result': '<text>'}`. For "roll then check", the root reads
the roll from `roll_agent`'s result and calls `prime_agent` with it.

**Verified in ADK 2.14.0** with a free scripted probe through `GovernancePlugin`:

| Setting | What the sub-agent's model request held |
| --- | --- |
| `single_turn`, `include_contents='default'` | The **whole conversation**, earlier turns included, plus the delegation input |
| `single_turn`, `include_contents='none'` | Only `{"sides": 6}` and its own tool calls |
| No disallow flags | Tools `transfer_to_agent` and `roll_die` |
| Both disallow flags | Tool `roll_die` only |

So `single_turn` alone doesn't hold the boundary. Requirements 4c and 4d are both
needed. The plugin applies to the sub-agents' tool calls too: with no tier for
`roll_die`, the call was denied.

**How the boundary maps to SPEC-001.** The rule has two halves:

- *The executor receives only the approved artifact.* Here, each sub-agent receives
  only its validated `input_schema` object. Requirements 4 and 8b–8c enforce it, and
  requirement 9 keeps it enforced.
- *Nothing is produced or changed until the user approves the intent artifact.* The
  example produces and changes nothing: no files, no external targets, only a die
  roll and arithmetic returned in chat. So there is nothing to approve, and the
  profile's `intent_artifact` stays null. See Concern 1.

**Adaptations from the sample**, each needed for the boundary, this repo's
conventions or ADK 2.14:

| Sample | Here | Why |
| --- | --- | --- |
| Chat-mode sub-agents reached by transfer | `single_turn`, `input_schema`, `include_contents='none'`, transfers disallowed | Owner decision: the SPEC-001 trust boundary |
| No `model`; Gemini default | `AnthropicLlm('claude-haiku-5-5')` on the root | MODEL-001 allowlist, and only the root sets a model |
| Gemini `safety_settings` on each agent | Removed | Gemini only, and has no effect on `AnthropicLlm` |
| `global_instruction` on the root | Folded into the root's `instruction` | Deprecated in ADK 2.14 |
| `ExampleTool` few-shot examples | Removed | Intent question 3. Its examples show transfer-style replies, which no longer apply |
| Sub-agent instruction "Return the prime number results to the root agent" | Dropped | A `single_turn` agent's reply returns to the root anyway |
| Tools return `int` / `str` | Return a dict with `status` | `app/AGENTS.md` tool convention |
| `random.randint` and a `PYTEST_CURRENT_TEST` check | `secrets.randbelow(sides) + 1`; tests assert the range | No test hooks in product code, and no Bandit `S311` suppression needed |
| One-line docstrings | `Args:` and `Returns:` sections | `test_tool_schemas_are_complete` |

**Attribution.** `app/agent.py` opens with a comment that names the source path and
tag, keeps Google's copyright line and Apache 2.0 notice, and says the file was
modified, as section 4(b) of the licence requires.

**Scripted session.** `ScriptedLlm` in `scripts/local_session.py` picks its reply
from the request: which tools it offers tells it which agent is asking, and the last
function response tells it which step comes next. Root: nothing yet →
`roll_agent(sides=6)`; `roll_agent` result → `prime_agent(nums=[roll])`;
`prime_agent` result → final text. Sub-agent: nothing yet → its own tool; tool
result → text. The unit test's `FakeLlm` uses a fixed script in the same order.

**Options rejected:**

- *Keeping transfer, as in the sample.* It gives the sub-agents the full
  conversation and lets the model route, which breaks the trust boundary.
- *`mode='task'`.* A task agent chats with the user, so the user's messages reach it
  directly. `single_turn` never does.
- *`output_schema` on the sub-agents.* It would make results typed, but with tools on
  `AnthropicLlm` it adds ADK's `set_model_response` tool, which needs its own tier.
  SPEC-001 bounds what the sub-agent receives, not what it returns. The root gets a
  short text result, and requirement 8a checks the roll reaches `prime_agent`.
- *A `Workflow` graph.* It fixes the order in code, but drops the sample's
  model-routed delegation, which is the multi-agent path to test. It would mean
  importing a different sample.
- *Copying the sample verbatim into a second package.* `test_adk_conventions.py`
  requires `app` to be the only agent folder, and the Gemini default model isn't
  allowlisted.

## Out of scope

- An intent-artifact approval step (`approve_intent`), and setting
  `governance/profile.yaml` purpose keys. See Concern 1.
- `context_cache_config` on the `App`.
- The deployment infrastructure itself.
- `docs/bootstrap-implementation/` mentions of the placeholder. Those are the
  historical build instructions.
- Real-model runs in the build session (COST-001).

## Policies checked

- `spec-security` report:
  - TOOL-001: no finding. Requirement 7 tiers all four tools the tree exposes,
    including the two delegation tools ADK names after the sub-agents. The default
    deny is untouched, and `transfer_to_agent` stays unlisted, so it is denied.
  - DEP-001: no finding. No library, tool or service is added. `secrets` is
    standard library.
  - DATA-001: no finding. The only data flow is the owner's `--real` session, which
    sends prompts to `api.anthropic.com`, already in `allowlists/services.yaml`. No
    new exporter or endpoint.
  - SEC-002: no finding. The model key still comes from the environment through
    `AnthropicLlm`. The tools handle no credentials.
  - FS-001: no finding. Neither tool writes files.
  - SBX-001: no finding. Nothing generated is executed or scanned.
  - Not touched: SEC-001.
  - No rule conflicts with another.
- `governance/rules.yaml`:
  - **SPEC-001**: the input half holds through requirements 4, 8b, 8c and 9. The
    approval half has nothing to gate. See Design and Concern 1. Its controls are
    still `planned` (A03), so the design doesn't rely on them: these are config and
    tests in this change.
  - **TOOL-001**: as in the report above.
  - **GOV-002 / GOV-007**: `tools.yaml` is protected, so it goes to
    `proposals/202612042114TW/`. Once the owner applies it, the branch changes a
    protected path, so it must be a `governance/` branch: rename
    `feature/multi-agent-example` to `governance/multi-agent-example` before the next
    commit.
  - **GOV-006**: applying the proposal changes the governance hash and ends the
    session that applied it.
  - **MODEL-001**: one model, `claude-haiku-5-5`, already allowlisted for `executor`.
  - **COST-001**: unit tests and the scripted session use fake models. The owner
    runs the one `--real` session in manual mode.
  - **DEP-001**: no new dependencies.
  - **SCOPE-001/002**: the plan's `scope_paths` are `app/agent.py`,
    `scripts/local_session.py`, `tests/unittests/test_agent.py`,
    `tests/unittests/test_adk_conventions.py`, `README.md`,
    `proposals/202612042114TW/` and the plan's own docs.
  - **FS-001, SBX-001, DATA-001**: the tools write no files, run no generated code
    and contact no service.
  - **GOV-005, EVID-001, OBS-001**: unchanged. The plugin covers every agent in the
    tree. The probe showed the sub-agents' tool calls pass through it.
  - **REV-001, VER-001**: the example has no reviewer and no output to verify.
- `docs/records/security.md`: no secrets, data stores, credentials or network access
  are added. Tool inputs are integers from the model.
- `app/AGENTS.md`: root-only model; descriptions; per-agent tools; sub-agents in
  `sub_agents` with `mode='single_turn'`, not `AgentTool`; an `input_schema` that
  carries everything; typed tools with `Args:`, `Returns:` and a `status` dict. The
  boundary is enforced by framework settings and a test, not only by instructions.
  The instructions hold no `{identifier}` placeholders.

## Concerns

1. **Only half of SPEC-001 has anything to apply to.** The example produces and
   changes nothing, so it has no intent artifact for the user to approve. Treating
   it fully as a real agent would mean inventing one (for example, a confirm-tier
   step before rolling), which adds a human-in-the-loop pause to every deployment
   test. Recommendation: don't add one. If you want the deployment test to cover a
   confirmation round-trip, say so and I'll add a `confirm` tier on `roll_die`
   instead, through `governed_tool`.
2. **Test 8a fails until the proposal is applied.** The build session can't apply
   it (GOV-002), and the stop hook blocks a turn whose tests fail. Recommendation:
   the owner applies the `tools.yaml` proposal before the build, in its own commit
   on this branch. The build then starts in a new session under the new hash, and
   no test needs an `xfail` marker.
3. **Routing is still the model's.** The root decides when to call each sub-agent
   and copies the roll into `prime_agent`'s input. A wrong call reaches only a
   free-tier tool that writes nothing, so the risk is a wrong answer, not a wrong
   action. The real model's routing is checked only by the owner's `--real` session.
