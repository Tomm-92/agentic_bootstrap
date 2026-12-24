#!/bin/bash
# Spec 202612042212TW. Starts an /agent-builder design or build session with Claude
# Code's telemetry on. Claude Code ignores OTEL exporter variables in the repo's settings,
# so they go in this process's environment only, which leaves other repos untouched.
# BUILD_TELEMETRY_RUN is the marker governance_gate.sh checks, because hooks don't see
# OTEL_* variables.
set -euo pipefail
usage='usage: scripts/build_session.sh <design|build> [<run> | --no-collector] [claude args...]'
session=${1:-}
[[ $session == design || $session == build ]] || {
  echo "$usage" >&2
  exit 2
}
shift
for tool in curl jq; do
  command -v "$tool" >/dev/null || {
    echo "build_session: needs $tool on PATH" >&2
    exit 1
  }
done
cd "$(dirname "$0")/.."
runs=output/build-telemetry/runs.jsonl

# Prompts, tool inputs and replies stay out of the telemetry, whatever the shell holds.
unset OTEL_LOG_USER_PROMPTS OTEL_LOG_TOOL_DETAILS OTEL_LOG_TOOL_CONTENT \
  OTEL_LOG_ASSISTANT_RESPONSES OTEL_LOG_RAW_API_BODIES

# Spec 202612240818TW: output/ is git-ignored, so name each exported run with no record on main.
remind() {
  local report exported
  for report in output/build-telemetry/*/report.md; do
    exported=$(basename "$(dirname "$report")")
    [[ -f $report && $exported != *-post ]] || continue
    git cat-file -e "main:docs/records/builds/$exported/README.md" 2>/dev/null && continue
    echo "build_session: $exported has no record on main. When its build ends, run this on the agent's branch:" >&2
    echo "  .venv/bin/python -m scripts.archive_build $exported <kept|discarded> \"<reason>\"" >&2
  done
}
remind

if [[ ${1:-} == --no-collector ]]; then
  shift
  export BUILD_TELEMETRY_RUN=none
  exec claude "$@"
fi

if ! curl -s -o /dev/null --max-time 2 http://127.0.0.1:4318; then
  echo 'build_session: the collector is not answering on 127.0.0.1:4318. Start it with' >&2
  echo '  docker compose -f observability/compose.yaml up -d' >&2
  echo 'or pass --no-collector to run this session unmeasured.' >&2
  exit 1
fi

if [[ -n ${1:-} && $1 != -* ]]; then
  run=$1
  shift
elif [[ $session == build && -s $runs ]]; then
  # A build session continues the run its design session started.
  run=$(tail -1 "$runs" | jq -r .run)
else
  run=run-$(date -u +%Y%m%d%H%M)
fi
mkdir -p "$(dirname "$runs")"
jq -cn --arg run "$run" --arg session "$session" \
  '{time: (now | todate), run: $run, session: $session}' >>"$runs"

export CLAUDE_CODE_ENABLE_TELEMETRY=1
export OTEL_METRICS_EXPORTER=otlp OTEL_LOGS_EXPORTER=otlp
export OTEL_EXPORTER_OTLP_PROTOCOL=grpc OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
export OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE=cumulative
export OTEL_METRICS_INCLUDE_ACCOUNT_UUID=false
export OTEL_RESOURCE_ATTRIBUTES=build.run=$run,build.session=$session
export BUILD_TELEMETRY_RUN=$run
echo "Build telemetry run $run, $session session."
# Spec 202612230851TW: not exec, so that when claude exits the launcher writes the run's
# report. A relaunch rewrites it with the run so far.
status=0
claude "$@" || status=$?
sleep 10 # The collector batches, so let the session's last events reach Loki.
.venv/bin/python scripts/build_report.py "$run" ||
  echo "build_session: the report failed. Once Loki answers, run: .venv/bin/python scripts/build_report.py $run" >&2
remind
exit "$status"
