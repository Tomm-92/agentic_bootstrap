"""Spec 202612230851TW: build_report.py reproduces the baseline record from its committed
exports, joins the file records on tool_use_id, stops at Loki's limit, and names no
session, agent or person."""

import io
import json
import os
import subprocess
import urllib.request
from datetime import UTC, datetime
from pathlib import Path

import pytest

from scripts import build_report

BASELINE = Path(__file__).parent.parent.parent / 'docs/records/build-baseline/telemetry'
EVENTS = [
  r['stream']
  for f in sorted(BASELINE.glob('loki-baseline-*.json'))
  for r in json.loads(f.read_text())['data']['result']
  for _ in r['values']
]
PHASES = [json.loads(line) for line in (BASELINE / 'phases.jsonl').read_text().splitlines()]


def section(report, heading):
  return report.split(f'\n## {heading}')[1].split('\n## ')[0]


def test_it_reproduces_the_baseline_record():
  report = build_report.summarise('baseline', EVENTS, PHASES, [], [])
  assert '| **All** | 535 | $30.66 |' in report
  assert '| design | 88 | $5.69 |' in section(report, 'By session')
  assert '| build | A03 | general-purpose | 1 | 98 | $5.11 | 13.0 |' in report
  assert 'No file records for this run' in section(report, 'By file')
  assert 'No commits on this branch since main.' in report


def test_it_names_no_session_agent_or_person():
  report = build_report.summarise('baseline', EVENTS, PHASES, [], [])
  for event in EVENTS:
    assert event['session_id'] not in report
    assert not event.get('agent_id') or event['agent_id'] not in report
  assert 'user_email' not in report
  assert '<REDACTED>' not in report  # the prompt and reply fields


def event(name, time, **fields):
  return {'event_name': name, 'event_timestamp': time, 'build_session': 'design', **fields}


def test_file_records_join_their_tool_results():
  events = [
    event(
      'tool_result',
      '2026-12-11T16:40:00Z',
      tool_use_id='t1',
      tool_name='Read',
      tool_result_size_bytes='900',
      success='true',
    ),
    event(
      'tool_result',
      '2026-12-11T16:41:00Z',
      tool_use_id='t2',
      tool_name='Write',
      tool_result_size_bytes='10',
      success='true',
    ),
    event(
      'tool_result',
      '2026-12-11T16:42:00Z',
      tool_use_id='t3',
      tool_name='Read',
      tool_result_size_bytes='5',
      success='false',
    ),
  ]
  files = [
    {'tool_use_id': 't1', 'tool': 'Read', 'path': 'AGENTS.md'},
    {'tool_use_id': 't2', 'tool': 'Write', 'path': 'docs/execution-plans/intent/1-a.md'},
    {'tool_use_id': 't3', 'tool': 'Read', 'path': 'AGENTS.md'},
    {'tool_use_id': 'other-run', 'tool': 'Read', 'path': 'README.md'},
  ]
  report = build_report.summarise('r', events, [], files, [])
  assert '| `AGENTS.md` | 2 | 0 | 905 | design |' in report
  assert 'README.md' not in report
  assert '| Intent | 2026-12-11 16:41 |' in section(report, 'Design milestones')
  assert '| `Read` | 1 | 2 |' in section(report, 'Tool failures')


def test_commits_are_grouped_by_their_phase_trailer(tmp_path, monkeypatch):
  env = {**os.environ, 'GIT_CONFIG_GLOBAL': os.devnull, 'GIT_CONFIG_NOSYSTEM': '1'}
  env |= {
    f'GIT_{who}_{what}': value
    for who in ('AUTHOR', 'COMMITTER')
    for what, value in (('NAME', 't'), ('EMAIL', 't@example.com'))
  }

  def git(*args):
    subprocess.run(  # noqa: S603 - fixed git commands in a temporary repo
      ['git', *args],  # noqa: S607 - git from PATH, as the tests in test_hooks.py run it
      cwd=tmp_path,
      check=True,
      capture_output=True,
      env=env,
    )

  git('init', '-q', '-b', 'main')
  git('commit', '-q', '--allow-empty', '-m', 'root')
  git('switch', '-q', '-c', 'b')
  for name, phase in [('a', 'A02'), ('b', 'A02'), ('c', '')]:
    (tmp_path / name).write_text('1\n2\n')
    git('add', name)
    git('commit', '-q', '-m', f'm\n\nPhase: {phase}' if phase else 'm')
  monkeypatch.chdir(tmp_path)
  found = build_report.commits()
  assert sorted(found) == [('(none)', 1, 2, 0), ('A02', 1, 2, 0), ('A02', 1, 2, 0)]
  assert '| A02 | 2 | 2 | 4 | 0 |' in build_report.summarise('r', [], [], [], found)


def test_fetch_stops_at_lokis_limit(monkeypatch):
  def opener(_):
    full = {'data': {'result': [{'stream': {}, 'values': [['0', '']] * build_report.LIMIT}]}}
    return type('Opener', (), {'open': lambda *_, **__: io.BytesIO(json.dumps(full).encode())})

  monkeypatch.setattr(urllib.request, 'build_opener', opener)
  start = datetime(2026, 12, 11, 16, 30, tzinfo=UTC)
  with pytest.raises(SystemExit, match='limit for the hour from 16:00'):
    build_report.fetch('r', start, 30, datetime(2026, 12, 11, 18, tzinfo=UTC))
