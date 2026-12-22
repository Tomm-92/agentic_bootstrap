#!/bin/bash
# Spec 202612042212TW. On SubagentStop, record which build phase the subagent ran, so
# the build dashboard can join Claude Code's events to phases on agent_id. The phase is
# an explicit `Phase: <label>` line in the subagent's prompt, else its first part ID,
# else its agent type; nothing else from the transcript leaves this hook. It must never
# affect the session: it prints nothing, always exits 0, and any failure skips the
# record or the post.
input=$(cat)
{
  cd "$CLAUDE_PROJECT_DIR" || exit 0
  transcript=$(jq -r '.agent_transcript_path // empty' <<<"$input") || exit 0
  first=$(jq -cn 'first(inputs | select(.type == "user"))' "$transcript") || exit 0
  [[ -n $first ]] || exit 0
  record=$(jq -c --argjson first "$first" '
    def ms: (sub("\\.[0-9]+Z$"; "Z") | fromdateiso8601) * 1000
      + ((([capture("\\.(?<f>[0-9]+)Z$").f][0] // "0") + "00")[0:3] | tonumber);
    ($first.message.content
      | if type == "string" then . else map(select(.type == "text") | .text) | join("\n") end
    ) as $prompt
    | ($first.timestamp | ms) as $started
    | (now * 1000 | floor) as $now
    | {
        time: ($now / 1000 | floor | todate),
        session_id,
        agent_id,
        agent_type,
        phase: (
          [$prompt | match("(?m)^Phase: ([A-Za-z0-9._-]{1,40})$").captures[0].string][0]
          // [$prompt | match("\\bA0[1-5][a-z]?\\b").string][0]
          // .agent_type
        ),
        started: $first.timestamp,
        duration_ms: ($now - $started)
      }' <<<"$input") || exit 0
  mkdir -p output/build-telemetry && echo "$record" >>output/build-telemetry/phases.jsonl
  body=$(jq -c '{resourceLogs: [{
      resource: {attributes: [{key: "service.name", value: {stringValue: "build-phase"}}]},
      scopeLogs: [{logRecords: [{
        timeUnixNano: ((now * 1000 | floor | tostring) + "000000"),
        body: {stringValue: "build-phase"},
        attributes: [to_entries[] | {key, value: (
          if (.value | type) == "number" then {intValue: (.value | tostring)}
          else {stringValue: (.value | tostring)} end)}]
      }]}]
    }]}' <<<"$record") || exit 0
  curl -s --max-time 2 -H 'Content-Type: application/json' --data-binary "$body" \
    http://127.0.0.1:4318/v1/logs
} >/dev/null 2>&1
exit 0
