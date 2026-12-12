# Contract request 202612061123TM: otlp-http-port

Agent: dice-prime, and every agent built from this bootstrap
Pinned contract: agent-manifest-v1.0.0 (commit fee9687549a322c1ac5d2f16178ccef911878382)
Status: draft

## The need

The agent's traces and metrics must reach the ADOT sidecar. agent-service sets
`OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317`. ADK builds only OTLP/HTTP exporters
(`opentelemetry-exporter-otlp-proto-http`), and those send HTTP to that endpoint. Port 4317
is the sidecar's gRPC receiver, so every export fails.

## Class

Module only. The schema is unchanged: no manifest field or capability is involved.

## Why the pinned contract can't express it

At the tag, `modules/agent-service/main.tf` configures the ADOT receivers as gRPC on
`0.0.0.0:4317` and HTTP on `0.0.0.0:4318`. It then sets the app container's
`OTEL_EXPORTER_OTLP_ENDPOINT` to `http://localhost:4317`. The manifest can't change a
variable the module sets after merging `env`.

Until this is fixed, the image sets `OTEL_EXPORTER_OTLP_TRACES_ENDPOINT` and
`OTEL_EXPORTER_OTLP_METRICS_ENDPOINT` to the HTTP receiver on 4318. Those take precedence
over the generic variable. This isn't a schema workaround: it relies on the sidecar's own
HTTP receiver, which the tag declares.

## Proposed change in agentic_infra

- Schema: none.
- Policy: none.
- Modules: in `modules/agent-service`, set `OTEL_EXPORTER_OTLP_ENDPOINT` to
  `http://localhost:4318` and `OTEL_EXPORTER_OTLP_PROTOCOL` to `http/protobuf`. Or keep 4317
  and set `OTEL_EXPORTER_OTLP_PROTOCOL=grpc`, but then every agent needs a gRPC exporter,
  which ADK doesn't build. The first is recommended.

## Version

No `agent-manifest` tag: the schema doesn't change. The module gets a new
`agent-service-vX.Y.Z` tag.

## Rollout

1. A human reviews and merges the agentic_infra pull request, and tags the module.
2. The client stacks bump `?ref=` to the new module tag.
3. A plan here then drops the two OTLP variables from the `Dockerfile`, and the test that
   pins them.
