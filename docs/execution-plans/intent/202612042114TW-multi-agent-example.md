# Intent 202612042114TW: multi-agent-example

Author: Tom Wilkinson (drafted by Claude Code)
Status: accepted
Accepted by: Thomas Wilkinson, 2026-12-04
<!-- Copy to docs/execution-plans/intent/<ID>-<name>.md. Only the owner sets Status: accepted.
Acceptance starts the spec. -->

## Problem

The owner needs to test deployment infrastructure, and that needs an agent with more
than one agent in it. `app/` holds only the placeholder: one agent with one tool,
`get_project_status`. A deployment that passes with it says nothing about how a
multi-agent tree behaves once deployed: transfers between agents, a sub-agent's tool
calls, and the governance plugin seeing events from several agents in one session.

## Proposed outcome

`app/` holds a working multi-agent example taken from Google ADK's own sample,
`contributing/samples/multi_agent/hello_world_ma` at tag `v2.14.0` (the pinned ADK
version). A root agent delegates to two sub-agents: `roll_agent`, which rolls a die
with `roll_die`, and `prime_agent`, which checks numbers with `check_prime`. The root
can chain them: roll a die, then check whether the result is prime.

It runs here, under this repo's controls:

- The governance plugin loads it and fails closed as it does today.
- Both tools are tiered in `governance/tools.yaml`, so the tool policy allows them
  (TOOL-001).
- It uses the allowlisted model, `claude-haiku-5-5`, on the root agent only (MODEL-001).
- A free scripted session (`scripts/local_session.py`) runs a roll-then-check-prime
  conversation through both sub-agents, and the unit tests cover the tools and the
  delegation.
- The checks (ruff, vulture, mypy, unit tests) pass.

The placeholder agent and its tool are removed, since the profile allows one agent
tree.

## Affected users and systems

- `app/agent.py`: the placeholder replaced by the example.
- `governance/tools.yaml`: protected. `roll_die` and `check_prime` added, and
  `get_project_status` removed, through a proposal the owner applies (GOV-002).
- `scripts/local_session.py` and `tests/unittests/test_agent.py`: rewritten for the
  new agent's scripted conversation.
- `README.md` and `app/AGENTS.md`, where they describe the placeholder. `app/AGENTS.md`
  is protected, so any change there goes through the proposal.
- The owner's deployment infrastructure, which deploys `app/`.

## Constraints

- Adapted to this repo's conventions rather than copied verbatim. The sample sets
  Gemini safety settings on every agent, which don't apply to `AnthropicLlm`; its
  tools return bare values without docstring `Args:`/`Returns:` sections; and it
  reads `PYTEST_CURRENT_TEST` inside a tool. `app/AGENTS.md` requires typed tools that
  return a dict with `status`, a model on the root agent only, and no test hooks in
  product code.
- The sample is Apache 2.0. Keep its copyright and licence notice on the copied code
  and say where it came from.
- No new dependencies (DEP-001). Everything the sample uses ships with
  `google-adk==2.14.0`.
- Unit tests and the scripted session spend nothing. A real-model run spends credits,
  so it needs the owner's approval and runs in manual mode (COST-001).
- `governance/profile.yaml` purpose keys stay null. This is a test fixture, not the
  product agent's purpose, which `agent_governance.md` still sets.

## Open questions

1. **Which sample?** Recommendation: `hello_world_ma`. It is ADK's smallest
   multi-agent sample, with two tools that need no network or credentials. The
   alternatives are `multi_agent/task_sub_agent`, which collects card numbers
   (unsuitable even as a mock), and `patterns/workflow_triage`, which needs more
   agents and state for the same test value.
2. **Replace the placeholder, or sit beside it?** Recommendation: replace it. The
   profile allows one agent tree at `app`, and deployment deploys `app/`. A second
   package would need its own governance wiring.
3. **Keep `ExampleTool`?** The sample gives the root agent few-shot examples through
   `ExampleTool`, which isn't a callable tool. Recommendation: drop it, unless the
   spec finds the tool policy accepts it unchanged. The instructions alone carry the
   routing.
4. **Transfer or `mode='single_turn'`?** The sample uses LLM transfer to
   sub-agents. `app/AGENTS.md` prefers `mode='single_turn'` or `mode='task'`.
   Recommendation: keep transfer, as in the sample, so the deployment test covers
   ADK's default multi-agent path, and record the departure in the spec. If the owner
   wants a `Workflow` graph instead, the sample to import changes to one under
   `workflows/`.
5. **Real-model confirmation?** Recommendation: the owner runs one
   `scripts/local_session.py --real` session in manual mode after the build, since
   only a real model shows the routing works. The build session makes no paid calls.
