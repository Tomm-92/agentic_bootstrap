#!/bin/bash
# Spec 202612230851TW. On PostToolUse for Read, Write and Edit in a measured session,
# record which file the tool touched, so the build report can rank files by the bytes
# read, joining Loki's tool_result event on tool_use_id. Only the repo-relative path
# leaves this hook, never file content, edit strings or the tool result. It must never
# affect the session: it prints nothing, always exits 0, and any failure skips the
# record.
[[ -n $BUILD_TELEMETRY_RUN && $BUILD_TELEMETRY_RUN != none ]] || exit 0
input=$(cat)
{
  cd "$CLAUDE_PROJECT_DIR" || exit 0
  record=$(.venv/bin/python -I -c '
import json, os, sys, time

event = json.loads(sys.argv[1])
# Not getcwd, which resolves symlinks that the tool'\''s file_path keeps.
root = os.path.normpath(os.environ["CLAUDE_PROJECT_DIR"])
path = os.path.normpath(os.path.join(root, event["tool_input"]["file_path"]))
print(json.dumps({
  "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
  "session_id": event["session_id"],
  "tool_use_id": event["tool_use_id"],
  "tool": event["tool_name"],
  "path": os.path.relpath(path, root) if path.startswith(root + os.sep) else "<outside>",
}))' "$input") || exit 0
  mkdir -p output/build-telemetry && echo "$record" >>output/build-telemetry/files.jsonl
} >/dev/null 2>&1
exit 0
