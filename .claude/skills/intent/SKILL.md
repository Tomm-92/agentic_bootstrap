---
name: intent
description: Draft a new intent from the template. Use whenever an intent is drafted for a change to this repo, by the owner or an agent. Not for small changes the README exempts (fixes that restore documented behaviour, doc corrections, dependency bumps), which start at the plan.
argument-hint: "[short name for the change]"
---

Draft an intent for the owner to accept. Never set `Status: accepted` or fill in
`Accepted by:`. Only the owner does.

## 1. ID and name

The ID is the UTC time now plus the author's initials in upper case, with no
separator, such as `202612041958TW`, so people on different branches don't take the
same one:

```bash
echo "$(date -u +%Y%m%d%H%M)$(git config user.name | awk '{for(i=1;i<=NF;i++) printf toupper(substr($i,1,1))}')"
```

Use `$ARGUMENTS` as the name, in kebab case. If there's no name, ask for one.

## 2. Write it

Copy `docs/execution-plans/templates/intent.md` to
`docs/execution-plans/intent/<ID>-<name>.md`. Fill in each section from the conversation
and the repo. Leave the header as `Status: draft` with the placeholder `Accepted by:`.
Give each open question a recommendation.

## 3. Hand over

Give the owner the path, and list the open questions. Don't write the spec until the
owner accepts the intent.
