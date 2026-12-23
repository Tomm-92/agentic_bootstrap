# Agent feature backlog

Features left out of the product agent's MVP, kept so each can be picked up later as a
plan of its own. The agent-builder skill adds a row for each feature the design
interview leaves out, and for each addition a build step finds useful that the agent's
spec doesn't name. A gap in what the MVP does build goes in
`agent_tech_debt_tracker.md` instead.

To pick a row up, run `/intent` from it on its own branch from `main`.

- **Source** is `interview`, or the build step that found it.
- **Touches** names the tools and rule IDs the feature would add or change.
- **Branch** is `feature/<slug>`, or `governance/<slug>` when the feature adds a tool or
  changes `governance/` (GOV-007).

| Agent | Feature | Why | Source | Touches | Branch |
| --- | --- | --- | --- | --- | --- |
