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

- [x] Confirm `governance/tools.yaml` matches the proposal and `proposals/202612042114TW/` is gone.
- [x] Rewrite `app/agent.py`.
- [x] Rewrite `tests/unittests/test_agent.py` and add the convention test, in their own
  commit with the reason (AGENTS.md: a test change gets its own commit).
- [x] Update `scripts/local_session.py`, and run it without `--real` (free).
- [x] Update `README.md`.
- [x] ruff, mypy, vulture, and the unit and governance tests pass (the `verifier` subagent).
- [x] `/adk-review` on the diff.
- [x] Fill in Proof, and move this plan to `completed/`.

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

**`governance/tools.yaml`.** It matches the session 1 proposal byte for byte (`cmp`), and
`proposals/` holds only `.gitkeep`.

**Checks.** The `verifier` subagent's first run failed mypy:

```text
scripts/local_session.py:53: error: Value of type "dict[str, Any] | None" is not indexable  [index]
scripts/local_session.py:56: error: Value of type "dict[str, Any] | None" is not indexable  [index]
tests/unittests/test_agent.py:14: error: Module "app.agent" does not explicitly export attribute "secrets"  [attr-defined]
Found 3 errors in 2 files (checked 31 source files)
```

After the fixes (commits `804041d`, `6ebedb9`), the CI checks command exits clean, and the
unit and governance tests pass:

```text
$ echo '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh; echo "exit $?"
exit 0
$ .venv/bin/python -m pytest tests/unittests tests/governance -q
539 passed in 39.56s
```

**Scripted session** (free). The lines are `roll_agent`'s reply, `prime_agent`'s reply, and
the root's final reply:

```text
$ .venv/bin/python -m scripts.local_session "Roll a 6-sided die and check if it's prime."
session 960bb425-eb01-4b02-8ec9-df24ab224ba2
{"status": "success", "roll": 1}
{"status": "success", "primes": []}
Checked the roll: {"status": "success", "primes": []}
```

**Boundary probe** (fake model, after an earlier turn "My secret is banana."). The
sub-agents' requests held only their input and their own tool turns. The root's requests
offered only `prime_agent` and `roll_agent`, with no `transfer_to_agent`:

```text
REQ ['roll_die'] [('user', '{"sides": 6}')]
REQ ['roll_die'] [('user', '{"sides": 6}'), ('model', roll_die call), ('user', roll_die response)]
REQ ['check_prime'] [('user', '{"nums": [2]}')]
```

**`/adk-review`.** Aligned with `app/AGENTS.md`, with no findings. The descriptions say how
the sub-agents differ, each `input_schema` carries the whole input, each agent has one tool
or only its delegation tools, the tools return `status` dicts, "no transfer" is enforced by
the disallow flags and `tools.yaml` rather than only by instruction, and the layout is
unchanged.

**Real session** (owner action 2: the owner ran it in their own terminal, manual mode,
2026-12-04, session `8c820f30-4079-4553-80b8-dee6d4e29b09`). The replies printed:

```text
I rolled a 6-sided die and got a **6**.
The number 6 is not prime. The check returned an empty list of primes for the input [6].
I rolled a 6-sided die and got a **6**. The number 6 is not prime, since it is divisible by 2 and 3.
```

The tool calls, read from `.sessions/sessions.db`:

```text
root_agent  CALL roll_agent   {'sides': 6}
roll_agent  CALL roll_die     {'sides': 6}
roll_agent  RESP roll_die     {'status': 'success', 'roll': 6}
root_agent  RESP roll_agent   {'result': 'I rolled a 6-sided die and got a **6**.'}
root_agent  CALL prime_agent  {'nums': [6]}
prime_agent CALL check_prime  {'nums': [6]}
prime_agent RESP check_prime  {'status': 'success', 'primes': []}
root_agent  RESP prime_agent  {'result': 'The number 6 is not prime. The check returned an empty list of primes for the input [6].'}
```

Haiku called both sub-agents in order and passed the roll into `prime_agent`, so the "real
model may not chain" risk didn't happen and the root instruction needs no change. No tool
call was denied (TOOL-001). The run printed connection-refused errors for `localhost:4318`,
because the `observability/` collector wasn't running, so this run's telemetry wasn't
exported. An earlier attempt failed before any model call because `ANTHROPIC_API_KEY` wasn't
set. It spent nothing.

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
- Session 2: the root never sees `roll_die`'s response, only `roll_agent`'s text result. So
  in the scripted session each sub-agent replies with its tool's result as JSON, and the
  root reads the roll from that, not from `roll_die` as the plan said. Each sub-agent
  calls its tool with its JSON input as the arguments, because each `input_schema`
  matches its tool's parameters.
- Session 2: `check_prime` keeps the sample's trial division, but uses `dict.fromkeys`, so
  the primes come back in input order. The sample's `set` didn't keep order.

## Owner actions

1. After session 1: apply `proposals/202612042114TW/`, as `## Next session` says.
2. After session 2: in manual mode, run one real session (paid, COST-001):
   `.venv/bin/python -m scripts.local_session --real "Roll a 6-sided die and check if it's prime."`.
   Check that both sub-agents were called. Done 2026-12-04: see Proof.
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
