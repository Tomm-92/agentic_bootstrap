# Is `dice-prime` ready to deploy?

**Not ready** (2026-12-19). The agent and its controls passed every check we could run. Five
things around it block the deployment.

| # | Type | Blocker |
| --- | --- | --- |
| B1 | Governance | The security checklist hasn't been signed. You made signing it a condition of the first deployment. |
| B2 | Governance | Nothing you have approved limits what the deployed agent can spend on the model. In `acme`, it would also share an API key with another agent. |
| B3 | Governance | The setup process that defines an agent's purpose and controls was never run for this agent. You can waive it for a test once B2 and B4 are fixed. |
| B4 | Infra | The target, `acme`, is set up as a production client holding personal data. You approved a non-production test. |
| B5 | Infra | `acme`'s infrastructure code loads the agent module from a version that doesn't exist. Its storage and repository names are also still placeholders. |

**Governance** means a decision, sign-off or limit is missing. **Infra** means agentic_infra,
the repo that deploys the agent, has to change.

**Start with** B5 and B4: make agentic_infra deployable, and add a separate test client.

How to fix each one, with the evidence: [deployment_readiness_fixes.md](deployment_readiness_fixes.md).
