# Agent tech-debt tracker

Gaps specific to the agent or agents that `docs/bootstrap-implementation/agent_governance.md`
builds, deferred on purpose, and what closes them: their tools, output types, verification
stages, evals and run records, and anything the run recorded instead of building. Gaps in
the bootstrap itself go in `bootstrapper_tech_debt_tracker.md`.

| Gap | Rule | Close by |
| --- | --- | --- |
| No rules cover the Project CodeGuard (CoSAI) risk classes that fit a report built from user data: data exposure, personal data in outputs, and prompt injection through data. The stages catch secrets and three kinds of personal data in the report, but nothing checks the CSV for any of these before the model sees it. | DATA-001, SEC-002, SPEC-001 | Stage 6 of the SDLC handover judges these classes as candidate rules, against live evidence |
| A review can leave no `RUN_RECORD.md`, or an old one. ADK reports a node error, and no record is written, when the reviewer replies in plain text that isn't JSON or the session goes over budget during the review. A report rewritten after its review keeps the old record until the next review. | EVID-001 | `write_report` deletes the old record, and a failed review still writes one that says it failed |
