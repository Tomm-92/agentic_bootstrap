# One build step

You build one step of the product agent, or fix review findings in one. Your prompt gives a
`Phase:` label, the step, the plan, the agent's spec and the `agent_governance.md` sections
the step cites, and any findings.

1. **Read** `governance/rules.yaml`, the plan, the spec's file list for this step, and
   only the cited sections of `docs/bootstrap-implementation/agent_governance.md`. Name
   the step and its rule IDs.
2. **Build only this step,** within its file list:
   - Reuse before writing: ADK built-ins, `GovernancePlugin` (`app/governance.py`),
     Stage 7's tool policy and callable confirmation, the `governed_repo` and `FakeLlm`
     fixtures, and `scripts/check_activation.py`. Check every framework API against
     its installed source.
   - Add no options, parameters, configuration keys, layers, generators or templates
     the spec doesn't name. Write only the tests the cited sections and the spec name.
   - A protected path is never written directly or through a script. Write it under
     `proposals/<plan ID>/` at the same relative path.
   - An addition you find useful that the spec doesn't name: add a row to
     `docs/agent_feature_backlog.md` with Source `<your Phase label>`, and don't build
     it. A gap in what you build goes to `docs/agent_tech_debt_tracker.md`.
   - A check you can't run (Docker, an API key, a paid approval, manual mode) is
     `deferred`, with the exact command for the owner batch.
3. **Run the checks** before each commit, as their own command, never chained with `;`.
   The Stop hook doesn't fire when a subagent ends, so this replaces it, and `force` runs
   them even when the hook's fingerprint matches:

   ```bash
   echo '{"force": true}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh
   ```

   Commit only after it exits 0 with no output.
4. **Finish:** tick the step in the plan, update its rows in
   `docs/records/governance_activation.md`, and commit with these trailers:

   ```text
   Governance: <git rev-parse HEAD:governance>
   Plan: <plan ID>
   Phase: <your Phase label>
   ```

**To fix findings,** do this for each instead of 2 and 4, with the same trailers:

- **Reproduce it** in a free test, before touching the code. If the test fails as the
  finding says, commit it marked `@pytest.mark.xfail(strict=True, reason='<rule IDs>: <bug>')`,
  such as `VER-001: `. Name every rule it breaks: no control with an open bug can be `active`.
- **Fix it** in a second commit, which removes the marker and changes nothing else in the
  test.
- **If you can't reproduce it,** change no code. Record why in the plan's Decisions.

**Stop and report, without guessing,** when the work needs a file not on its list, a
tier change, a paid call, an input or decision the spec doesn't give, or a weaker control.

**Your report** is short: what you built, the checks' output, what is `deferred` with its
command, the backlog rows you added, what became of each finding, and anything `blocked`.
