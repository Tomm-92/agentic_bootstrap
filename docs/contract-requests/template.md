# Contract request <ID>: <name>

Agent: <manifest name>
Pinned contract: <tag in deploy/infra-contract.yaml>
Status: draft

<!-- Copy to docs/contract-requests/<ID>-<name>.md, with the active plan's ID. Write one
whenever an agent needs more services or capabilities than the pinned schema allows. Never
work around the schema: an env var that stands in for a capability, an egress entry that
reaches an AWS service, or a field the schema doesn't declare. Terraform drops an undeclared
field silently, so a workaround can pass every check and still deploy without the thing it
asked for. -->

## The need

What the agent must do that it can't today, and for which users.

## Class

One of these, with the reason:

- **client.yaml**: the client lacks a data store or setting. Change `clients/<client>/client.yaml`.
- **Manifest**: the pinned schema already allows it. No contract change: fix the manifest.
- **New capability**: a new `capabilities[].type`, mapped in `modules/capabilities`.
- **New field**: a new manifest property, read by `modules/agent-service`.
- **Module only**: the schema is fine, but a module does the wrong thing.

## Why the pinned contract can't express it

Quote the schema, policy or module lines at the pinned tag.

## Proposed change in agentic_infra

- Schema (`schemas/agent-manifest.schema.json`):
- Policy (`policy/agent.rego`):
- Modules:

## Version

- **Minor** (`agent-manifest-vX.Y+1.0`): every existing manifest still passes.
- **Major** (`agent-manifest-vX+1.0.0`): some existing manifest no longer passes.

Never move a tag.

## Rollout

1. A human reviews and merges the agentic_infra pull request, and tags it.
2. The module change rolls out to every client stack before any manifest uses the new field
   or capability.
3. A plan of its own here bumps `deploy/infra-contract.yaml`: the tag, the commit and the
   schema's sha256.
4. Only then does a manifest use the change.
