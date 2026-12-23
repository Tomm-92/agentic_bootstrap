#!/bin/bash
# SBX-001: verifies a work item in a throwaway container with no network and no credentials.
# Usage: scripts/verify.sh <work_item_dir> <intent_artifact>
# Writes verify.sarif and verify_summary.json in <work_item_dir>/verify/. Exits 0 when the
# stages ran, whatever the gate, and non-zero when the sandbox failed.
set -euo pipefail
repo=$(cd "$(dirname "$0")/.." && pwd)
item=$(cd "$1" && pwd)
intent=$(cd "$(dirname "$2")" && pwd)/$(basename "$2")

names=$("$repo/.venv/bin/python" -c '
import sys, yaml
print(*yaml.safe_load(open(sys.argv[1]))["product_agent"]["verification"])
' "$repo/governance/profile.yaml")
[[ -n $names ]] || { echo 'profile.verification names no stage' >&2; exit 1; }
read -ra stages <<<"$names"

# The tag follows the image's sources, so a change to a stage rebuilds it.
image=csv-report-verify:$(cat "$repo"/scripts/sandbox/{Dockerfile,*.py} | shasum -a 256 | cut -c1-12)
docker image inspect "$image" >/dev/null 2>&1 || docker build -t "$image" "$repo/scripts/sandbox"

mkdir -p "$item/verify"
flags=(
  --rm
  --network none
  --read-only
  --cap-drop ALL
  --security-opt no-new-privileges
  --user "$(id -u):$(id -g)"
  --mount "type=bind,src=$item,dst=/work/item,readonly"
  --mount "type=bind,src=$intent,dst=/work/intent.json,readonly"
  --mount "type=bind,src=$repo/governance/thresholds.yaml,dst=/work/thresholds.yaml,readonly"
  --mount "type=bind,src=$item/verify,dst=/work/results"
)
docker run "${flags[@]}" "$image" "${stages[@]}"
