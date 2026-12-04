---
id: '202612042114TW'
rules: [SPEC-001, TOOL-001, MODEL-001, COST-001, GOV-002, GOV-004, GOV-006, GOV-007, SCOPE-001, SCOPE-002]
scope_paths:
  - docs/execution-plans/**
  - proposals/202612042114TW/**
  - app/agent.py
  - scripts/local_session.py
  - tests/unittests/test_agent.py
  - tests/unittests/test_adk_conventions.py
  - README.md
---

# Plan 202612042114TW: multi-agent-example

## Goal

Intent: [202612042114TW-multi-agent-example](../../intent/202612042114TW-multi-agent-example.md)
Spec: [202612042114TW-multi-agent-example](../../spec/202612042114TW-multi-agent-example.md)

Replace the placeholder agent in `app/` with ADK's `multi_agent/hello_world_ma` sample
(v2.14.0), adapted to hold the SPEC-001 trust boundary. The root agent delegates to
`roll_agent` and `prime_agent`, which are `single_turn` sub-agents. Each sees only its
typed input, and nothing in the tree can transfer. The owner uses it to test deployment
infrastructure with a multi-agent flow.

It takes two sessions, because the tool tiers live in protected `governance/tools.yaml`.
Applying them changes the governance hash (GOV-006), and the full-flow test needs them
(spec Concern 2).

## Files that change

**Session 1 (this one)**

- `proposals/202612042114TW/governance/tools.yaml`: the live file with
  `get_project_status` replaced by `roll_agent`, `prime_agent`, `roll_die` and
  `check_prime`, each `{tier: free, rules: [TOOL-001], paths: [], targets: []}`. There is
  no `transfer_to_agent` entry. The header comment says the delegation tools are named
  after the sub-agents.
- `docs/execution-plans/plan/active/202612042114TW-multi-agent-example.md`: this plan,
  with `## Next session`.

**Session 2**

- `app/agent.py`, rewritten:
  - A header naming `google/adk-python` `contributing/samples/multi_agent/hello_world_ma/agent.py`
    at `v2.14.0`, Google's copyright and Apache 2.0 notice, and "Modified by this
    project: see spec 202612042114TW".
  - `roll_die(sides: int) -> dict[str, str | int]`: `secrets.randbelow(sides) + 1`.
    It returns an error status for `sides < 1`.
  - `check_prime(nums: list[int]) -> dict[str, str | list[int]]`: primes in input
    order, deduplicated, using the sample's trial division.
  - `RollRequest(sides: int)` and `PrimeRequest(nums: list[int])` Pydantic models,
    with `Field` descriptions, since they become the delegation tools' schemas.
  - `roll_agent` and `prime_agent`: `mode='single_turn'`, `input_schema`,
    `include_contents='none'`, `disallow_transfer_to_parent=True`,
    `disallow_transfer_to_peers=True`, one tool each, and the sample's instructions
    without the "return to the root agent" line. Their descriptions say how each
    differs from the other.
  - `root_agent`: `AnthropicLlm(model=MODEL_ID)`, and `sub_agents=[roll_agent, prime_agent]`.
    Its instruction is the sample's, with `global_instruction`'s identity folded in. It
    says to call `roll_agent` and `prime_agent`, not delegate or transfer, and to pass
    the roll into `prime_agent` for "roll then check".
  - `app = App(...)` unchanged. `REPO` and `MODEL_ID` kept.
- `tests/unittests/test_agent.py`, rewritten. The current test exercises the deleted
  placeholder, so the plan states that this behaviour changes:
  - `test_roll_then_check_prime` (8a): the governed `agent.app` with
    `InMemoryRunner(app=agent.app)` and `fake_llm`, scripted
    `call('roll_agent', sides=6)`, `call('roll_die', sides=6)`, `say('Rolled a 2.')`,
    `call('prime_agent', nums=[<roll>])`, `call('check_prime', nums=[...])`,
    `say(...)`, `say(final)`. `roll_die` is random, so the test patches
    `secrets.randbelow` in `app.agent` to give 2 with `monkeypatch`. It asserts every
    function response has no `TOOL-001` error, the final text, and that
    `check_prime` got `[2]`.
  - `test_sub_agents_see_only_their_input` (8b, 8c): the same run, after an earlier
    user turn. It inspects `fake_llm.requests`. Requests whose tools are `roll_die` or
    `check_prime` contain no text from either user message, and their first content is
    the JSON input. No request's `tools_dict` has `transfer_to_agent`.
  - `test_roll_die` (8d): parametrized sides, result in `1..sides`, error for 0 and -1.
  - `test_check_prime` (8e): `[0, 1, 2, 4, 7, 7, 9, 11]` gives `[2, 7, 11]`.
- `tests/unittests/test_adk_conventions.py`: one added test,
  `test_sub_agents_hold_the_trust_boundary` (requirement 9). For every non-root agent
  in `_all_agents()`, it checks `mode == 'single_turn'`, `input_schema is not None`,
  `include_contents == 'none'`, and both disallow flags. The existing tests stay
  unchanged.
- `scripts/local_session.py`: `ScriptedLlm.generate_content_async` picks its reply as
  the spec's Design describes. It tells which agent is asking from
  `llm_request.tools_dict` (`roll_die`, `check_prime`, or the root's delegation tools),
  and the next step from the last function response's name. It parses the roll from
  `roll_die`'s response when calling `prime_agent`. The default prompt in README
  becomes `"Roll a 6-sided die and check if it's prime."`.
- `README.md`: line 8 describes the example agent, and the line 338 command uses the new
  prompt.

## Order of work

Session 1:

- [x] Write this plan to `active/`, and the `tools.yaml` proposal.
- [x] Write `## Next session`, and commit both (trailers: governance hash, Plan
  202612042114TW). Hand over the owner action, then stop.

Session 2, after the owner applies the proposal:

- [ ] Confirm `governance/tools.yaml` matches the proposal and `proposals/202612042114TW/` is gone.
- [ ] Rewrite `app/agent.py`.
- [ ] Rewrite `tests/unittests/test_agent.py` and add the convention test, in their own
  commit with the reason (AGENTS.md: a test change gets its own commit).
- [ ] Update `scripts/local_session.py`, and run it without `--real` (free).
- [ ] Update `README.md`.
- [ ] ruff, mypy, vulture, and the unit and governance tests pass (the `verifier` subagent).
- [ ] `/adk-review` on the diff.
- [ ] Fill in Proof, and move this plan to `completed/`.

## Risks

- **Fake script order.** If ADK orders the sub-agent's requests differently from the
  script, `FakeLlm` hands the wrong reply to the wrong agent, and the test fails with
  a tool or schema mismatch. The session 1 probe showed this order: root, sub-agent,
  sub-agent, root.
- **Request inspection is tied to ADK internals.** Test 8b reads `llm_request.contents`.
  An ADK upgrade that changes how `single_turn` input is shaped breaks the test, which
  is the point: the boundary must be rechecked on upgrade.
- **The real model may not chain.** Haiku might answer "roll then check" without
  calling `prime_agent`. Only the owner's `--real` run shows this. If it happens, tighten
  the root instruction. That's no spec change.
- **Stale branch config.** The sandbox couldn't update `.git/config` when the branch
  was renamed. There's a leftover `branch.feature/multi-agent-example.vscode-merge-base`
  entry, which is harmless.

## Proof

Filled in by session 2: verifier output, the scripted `local_session` transcript, and the
`/adk-review` result.

## Decisions

- **Owner, 2026-12-04:** hold the SPEC-001 trust boundary, with delegated `single_turn`
  sub-agents and no transfer. This overrides the intent's question 4 recommendation.
- **Owner, 2026-12-04:** no approval step. The example produces and changes nothing
  (spec Concern 1).
- **Owner, 2026-12-04:** apply `tools.yaml` before the build (spec Concern 2, option B),
  so no test needs `xfail`.
- The branch is renamed to `governance/multi-agent-example`, because the owner's apply
  commit changes `governance/` (GOV-007).
- Randomness is patched in the test, not hooked in the product code.
- A sub-agent request is identified by its tool set, in both the scripted session and
  the test. That needs no ADK internals beyond `LlmRequest.tools_dict`.

## Owner actions

1. After session 1: apply `proposals/202612042114TW/`, as `## Next session` says.
2. After session 2: in manual mode, run one real session (paid, COST-001):
   `.venv/bin/python -m scripts.local_session --real "Roll a 6-sided die and check if it's prime."`.
   Check that both sub-agents were called.
3. Push the branch and open the pull request.

## Next session

**Where it stands.** Session 1 has committed the intent, the accepted spec, this plan
and `proposals/202612042114TW/governance/tools.yaml` on `governance/multi-agent-example`.
No code has changed. Nothing has been pushed.

**The owner applies:**

```bash
cp -R proposals/202612042114TW/. . && rm -rf proposals/202612042114TW
git add -A && git commit -m "202612042114TW: apply the tools.yaml proposal" \
  -m "Governance: $(git rev-parse HEAD:governance)
Plan: 202612042114TW"
```

The governance hash changes, so this session can't continue (GOV-006).

**The new session's first steps:** start Claude Code at the repo root, in manual or auto
mode (auto mode is allowed: the spec is accepted, the work is inside `scope_paths`, and
tests cover it). Say *"Build plan 202612042114TW from the Session 2 steps."* It reads
this plan and the spec, confirms the applied `tools.yaml`, then works through Session 2.
