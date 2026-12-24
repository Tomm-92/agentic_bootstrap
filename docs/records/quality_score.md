# Quality score

| Score | Meaning |
| --- | --- |
| 1 | Not built, or no evidence |
| 2 | Built, with partial evidence |
| 3 | Built and tested, but not yet proven in real use |
| 4 | Proven in real use |
| 5 | Proven in real use, and improved through evals or breach findings |

QUAL-001: a score above 1 needs linked evidence that exists. `tests/governance/test_quality_score.py`
checks this. The last four areas depend on the agent's purpose.

| Area | Score | Evidence |
| --- | --- | --- |
| Governance enforcement | 3 | [hook tests](../../tests/governance/test_hooks.py), [settings tests](../../tests/governance/test_settings.py) |
| Scope control | 3 | [hook tests](../../tests/governance/test_hooks.py) |
| Supply chain | 2 | [pinned lock file](../../requirements-dev.lock), [activation ledger](governance_activation.md) |
| Evidence | 3 | [plugin tests](../../tests/unittests/test_governance_plugin.py), [commit trailer tests](../../tests/governance/test_hooks.py) |
| Runtime governance | 3 | [plugin tests](../../tests/unittests/test_governance_plugin.py) |
| Tool policy | 3 | [policy tests](../../tests/unittests/test_tool_policy.py) |
| Observability | 3 | [span tests](../../tests/unittests/test_telemetry.py), [stack tests](../../tests/governance/test_observability.py) |
| Cost per session | 1 | No real session has run yet |
| Intent conformance | 3 | [approval and executor tests](../../tests/unittests/test_agent.py), [conformance stage tests](../../tests/unittests/test_verify.py) |
| Prompt-injection resistance | 2 | [executor input tests](../../tests/unittests/test_agent.py). The `injection` case in the [eval cases](../../tests/integration/evals/analysis.evalset.json) hasn't run against the real model |
| Sandbox isolation | 2 | [container flag tests](../../tests/unittests/test_verify.py). The [sandbox tests](../../tests/integration/test_sandbox.py) haven't run, because they need Docker |
| Eval pass rate | 1 | No eval has run against the real model yet |
