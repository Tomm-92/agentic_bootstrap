# Output spec: Markdown report

What every `report.md` the product agent writes must satisfy.

## Quality requirements

- WHEN a report is written THE SYSTEM SHALL contain no secret.
- WHEN a report states a number THE SYSTEM SHALL take it from `stats.json` or the approved
  request.
- WHEN columns or questions are requested THE SYSTEM SHALL name each one in the report.
- WHEN a report is written THE SYSTEM SHALL use the approved title as its first heading, and
  SHALL keep to 200 lines.

## Operational requirements

Not applicable, because a report isn't executed: health checks, structured logs, tracing,
timeouts and configuration from the environment.
