# Example profiles

For the design session's interview, as the shape of an answer.

A REST API builder, with one executor. Conformance runs Schemathesis against the
approved OpenAPI document.

```yaml
product_agent:
  path: api_chatbot
  output_root: generated_apis
  purpose: Designs REST APIs with the user and generates them in Go or Python.
  output: REST API source code (Go/Gin or Python/FastAPI)
  intent_artifact: OpenAPI 3 document
  tools: [scaffold_api, write_file, add_dependency, run_verify]
  verification: [secrets, sast, sca, iac, structure, functional, conformance]
  package_ecosystems: [go, pypi]
  external_targets: []
```

An infrastructure change agent, with two executors: one writes Terraform, one opens the
pull request (`confirm`). `terraform apply` isn't a tool. The GitHub token lives in the
harness, not the sandbox (`A02.3`).

```yaml
product_agent:
  path: infra_agent
  output_root: proposed_changes
  purpose: Proposes Terraform changes for requested infrastructure and prepares them for review.
  output: Terraform module changes plus a plan summary
  intent_artifact: Change request (resources, environment, cost estimate, rollback plan)
  tools: [write_file, run_verify, open_pull_request]
  verification: [secrets, iac, policy, functional, conformance]
  package_ecosystems: [terraform]
  external_targets: [github.com/<org>/<infra repo>]
```
