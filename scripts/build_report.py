"""Spec 202612230851TW: writes docs/records/builds/<run>.md, the durable report of one
measured build run, from Loki's events, the phase and file records and the branch's
commits. Usage: scripts/build_report.py <run>
"""

import json
import re
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path

Row = dict[str, str]
Commit = tuple[str, int, int, int]
LOKI = 'http://127.0.0.1:3100/loki/api/v1/query_range'
LIMIT = 5000
TELEMETRY = Path('output/build-telemetry')
MILESTONES = {
  'Intent': 'docs/execution-plans/intent/',
  'Spec': 'docs/execution-plans/spec/',
  'Plan': 'docs/execution-plans/plan/active/',
  'First proposal': 'proposals/',
}


def fetch(run: str, first_launch: datetime, retention_days: int, now: datetime) -> list[Row]:
  """The run's Loki events, one hour at a time."""
  query = f'{{service_name="claude-code"}} | build_run="{run}"'
  hour = max(first_launch, now - timedelta(days=retention_days)).replace(
    minute=0, second=0, microsecond=0
  )
  # 127.0.0.1 is never behind a proxy, whatever the environment says.
  opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
  events: list[Row] = []
  while hour < now:
    start = int(hour.timestamp()) * 10**9
    params = {'query': query, 'start': start, 'end': start + 3600 * 10**9 - 1}
    url = f'{LOKI}?{urllib.parse.urlencode({**params, "limit": LIMIT, "direction": "forward"})}'
    try:
      with opener.open(url, timeout=30) as response:
        results = json.load(response)['data']['result']
    except urllib.error.URLError as e:
      raise SystemExit(f'Loki did not answer on 127.0.0.1:3100: {e.reason}') from e
    found = [r['stream'] for r in results for _ in r['values']]
    if len(found) >= LIMIT:
      raise SystemExit(
        f'Loki returned its {LIMIT}-event limit for the hour from {hour:%H:00}, '
        'so the report would be short. Export that hour in smaller pieces.'
      )
    events += found
    hour += timedelta(hours=1)
  return events


def commits() -> list[Commit]:
  """The branch's commits since main: phase, files changed, lines added and removed."""
  log = subprocess.run(
    ['git', 'log', '--format=%x00%(trailers:key=Phase,valueonly)', '--numstat', 'main..HEAD'],  # noqa: S607 - git from PATH, as the launcher runs it
    capture_output=True,
    text=True,
    check=True,
  ).stdout
  found = []
  for chunk in log.split('\0')[1:]:
    phase, *lines = chunk.split('\n')
    # A binary file's numstat counts are '-'.
    stats = [[int(n) if n != '-' else 0 for n in line.split('\t')[:2]] for line in lines if line]
    found.append(
      (phase.strip() or '(none)', len(stats), sum(a for a, _ in stats), sum(r for _, r in stats))
    )
  return found


def _table(headings: list[str], rows: list[list[str]], empty: str) -> str:
  if not rows:
    return f'{empty}\n'
  lines = [headings, ['---'] * len(headings), *rows]
  return ''.join(f'| {" | ".join(line)} |\n' for line in lines)


def _cost(events: list[Row]) -> str:
  return f'${sum(float(e["cost_usd"]) for e in events):.2f}'


def _sum(events: list[Row], field: str) -> str:
  return f'{sum(int(e.get(field) or 0) for e in events):,}'


def _label(event: Row, phases: dict[str, Row]) -> str:
  if record := phases.get(event.get('agent_id') or ''):
    return record['phase']
  if event.get('agent_id'):
    return '(no phase record)'
  return 'design' if event['build_session'] == 'design' else 'orchestration'


def _by_session(requests: list[Row]) -> str:
  groups: dict[str, list[Row]] = defaultdict(list)
  for e in requests:
    groups[e['build_session']].append(e)
  rows = [
    [
      name,
      str(len(group)),
      _cost(group),
      _sum(group, 'input_tokens'),
      _sum(group, 'output_tokens'),
      _sum(group, 'cache_read_tokens'),
      _sum(group, 'cache_creation_5m_tokens'),
      _sum(group, 'cache_creation_1h_tokens'),
      min(e['event_timestamp'] for e in group)[:16].replace('T', ' '),
      max(e['event_timestamp'] for e in group)[:16].replace('T', ' '),
    ]
    for name, group in sorted(groups.items(), key=lambda g: min(e['event_timestamp'] for e in g[1]))
  ]
  rows.append(['**All**', str(len(requests)), _cost(requests), *[''] * 7])
  headings = [
    'Session',
    'Requests',
    'Cost',
    'Input',
    'Output',
    'Cache read',
    'Cache creation 5m',
    'Cache creation 1h',
    'First (UTC)',
    'Last (UTC)',
  ]
  return _table(headings, rows, 'No API requests for this run.')


def _by_phase(requests: list[Row], phases: dict[str, Row]) -> str:
  groups: dict[tuple[str, str, str], list[Row]] = defaultdict(list)
  for e in requests:
    record = phases.get(e.get('agent_id') or '')
    kind = record['agent_type'] if record else ('subagent' if e.get('agent_id') else 'main thread')
    groups[e['build_session'], _label(e, phases), kind].append(e)
  rows = []
  for (session, label, kind), group in sorted(
    groups.items(), key=lambda g: min(e['event_timestamp'] for e in g[1])
  ):
    agents = {e['agent_id'] for e in group if e.get('agent_id')}
    ms = sum(int(phases[a]['duration_ms']) for a in agents if a in phases)
    minutes = f'{ms / 60000:.1f}' if ms else '-'
    rows.append([session, label, kind, str(len(agents)), str(len(group)), _cost(group), minutes])
  headings = ['Session', 'Phase', 'Agent type', 'Subagents', 'Requests', 'Cost', 'Minutes']
  return _table(headings, rows, 'No API requests for this run.')


def _by_file(touches: list[tuple[Row, Row]], phases: dict[str, Row]) -> str:
  files: dict[str, dict[str, int]] = defaultdict(lambda: defaultdict(int))
  labels: dict[str, set[str]] = defaultdict(set)
  for record, result in touches:
    counts = files[record['path']]
    if record['tool'] == 'Read':
      counts['reads'] += 1
      counts['bytes'] += int(result.get('tool_result_size_bytes') or 0)
    else:
      counts['writes'] += 1
    labels[record['path']].add(_label(result, phases))
  top = sorted(files.items(), key=lambda f: -f[1]['bytes'])[:20]
  rows = [
    [
      f'`{path}`',
      str(c['reads']),
      str(c['writes']),
      f'{c["bytes"]:,}',
      ', '.join(sorted(labels[path])),
    ]
    for path, c in top
  ]
  return _table(
    ['Path', 'Reads', 'Writes', 'Bytes read', 'Phases'],
    rows,
    'No file records for this run: files.jsonl has no rows that match its events.',
  )


def _milestones(touches: list[tuple[Row, Row]]) -> str:
  rows = []
  for name, prefix in MILESTONES.items():
    times = [
      result['event_timestamp']
      for record, result in touches
      if result['build_session'] == 'design'
      and record['tool'] != 'Read'
      and record['path'].startswith(prefix)
    ]
    if times:
      rows.append([name, min(times)[:16].replace('T', ' ')])
  return _table(
    ['Milestone', 'First written (UTC)'],
    rows,
    'No design milestones: no file records of the design session.',
  )


def _waits(events: list[Row]) -> str:
  sessions = sorted({e['build_session'] for e in events if 'build_session' in e})
  rows = [
    [
      s,
      str(sum(e['event_name'] == 'user_prompt' and e['build_session'] == s for e in events)),
      str(
        sum(
          e['event_name'] == 'tool_decision'
          and e['build_session'] == s
          and e.get('source', '').startswith('user')
          for e in events
        )
      ),
    ]
    for s in sessions
  ]
  return _table(
    ['Session', 'Your prompts', 'Permission prompts you answered'], rows, 'No events for this run.'
  )


def _commits(found: list[Commit]) -> str:
  groups: dict[str, list[tuple[int, int, int]]] = defaultdict(list)
  for phase, files, added, removed in found:
    groups[phase].append((files, added, removed))
  rows = [
    [phase, str(len(group)), *(str(sum(column)) for column in zip(*group, strict=True))]
    for phase, group in groups.items()
  ]
  headings = ['Phase', 'Commits', 'Files changed', 'Lines added', 'Lines removed']
  return _table(headings, rows, 'No commits on this branch since main.')


def _failures(results: list[Row]) -> str:
  calls: dict[str, int] = defaultdict(int)
  failed: dict[str, int] = defaultdict(int)
  for e in results:
    calls[e['tool_name']] += 1
    failed[e['tool_name']] += e['success'] == 'false'
  rows = [
    [f'`{tool}`', str(n), str(calls[tool])]
    for tool, n in sorted(failed.items(), key=lambda t: -t[1])
    if n
  ]
  return _table(['Tool', 'Failures', 'Calls'], rows, 'No tool failures.')


def summarise(
  run: str,
  events: list[Row],
  phase_rows: list[Row],
  file_rows: list[Row],
  found_commits: list[Commit],
) -> str:
  """The report's Markdown, from the run's inputs. It names no session, agent or person."""
  phases = {p['agent_id']: p for p in phase_rows}
  requests = [e for e in events if e['event_name'] == 'api_request']
  results = [e for e in events if e['event_name'] == 'tool_result']
  by_use = {e['tool_use_id']: e for e in results if e.get('tool_use_id')}
  touches = [(r, by_use[r['tool_use_id']]) for r in file_rows if r['tool_use_id'] in by_use]
  sections = [
    ('By session', _by_session(requests)),
    ('By phase', _by_phase(requests, phases)),
    ('By file: the 20 with the most bytes read', _by_file(touches, phases)),
    ('Design milestones', _milestones(touches)),
    ('Waits', _waits(events)),
    ('Commits by phase', _commits(found_commits)),
    ('Tool failures', _failures(results)),
  ]
  intro = (
    "Written by `scripts/build_report.py`. Cost is Claude Code's estimate, from "
    "Loki's `api_request` events, not billing.\n"
  )
  return f'# Build report: {run}\n\n{intro}' + ''.join(f'\n## {h}\n\n{t}' for h, t in sections)


def _jsonl(path: Path) -> list[Row]:
  return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def main(run: str) -> Path:
  if not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]*', run):
    raise SystemExit(f'{run!r} is not a run label')
  launches = [r['time'] for r in _jsonl(TELEMETRY / 'runs.jsonl') if r['run'] == run]
  if not launches:
    raise SystemExit(f'{run} has no launch in {TELEMETRY}/runs.jsonl')
  thresholds = Path('governance/thresholds.yaml').read_text()
  days = next(
    int(line.split(':')[1].split('#')[0])
    for line in thresholds.splitlines()
    if line.startswith('retention_days:')
  )
  first = datetime.fromisoformat(min(launches))
  events = fetch(run, first, days, datetime.now(UTC))
  text = summarise(
    run, events, _jsonl(TELEMETRY / 'phases.jsonl'), _jsonl(TELEMETRY / 'files.jsonl'), commits()
  )
  path = Path(f'docs/records/builds/{run}.md')
  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(text)
  return path


if __name__ == '__main__':
  sys.stdout.write(f'Wrote {main(sys.argv[1])}\n')
