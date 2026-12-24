"""Spec 202612230851TW: build_report.py reproduces the baseline record from its committed
exports, joins the file records on tool_use_id, stops at Loki's limit, and names no
session, agent or person."""

import json
import os
import subprocess
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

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


def _loki(monkeypatch, times):
  """A Loki that holds one event at each time, in seconds, and returns at most LIMIT of them."""
  monkeypatch.setattr(build_report, 'LIMIT', 3)

  def get(_, params):
    found = [t for t in times if params['start'] <= t * build_report.SECOND < params['end']]
    return [{'stream': {'t': t}, 'values': [['0', '']]} for t in found[: params['limit']]]

  monkeypatch.setattr(build_report, '_get', get)


def test_an_hour_over_lokis_limit_is_fetched_in_halves(monkeypatch):
  times = [1, 2, 3, 4, 1800, 3000, 3599]
  _loki(monkeypatch, times)
  found = build_report.fetch('r', 0, 3600 * build_report.SECOND)
  assert [r['stream']['t'] for r in found] == times


def test_fetch_stops_when_one_second_reaches_lokis_limit(monkeypatch):
  _loki(monkeypatch, [5, 5, 5])
  with pytest.raises(SystemExit, match='in one second'):
    build_report.fetch('r', 0, 3600 * build_report.SECOND)


@pytest.fixture
def stack(tmp_path, monkeypatch):
  """A run launched two hours ago, with one event in each hour, and another run's records."""
  now = datetime.now(UTC).replace(microsecond=0)
  hours = [now - timedelta(hours=2), now - timedelta(hours=1)]
  folder = tmp_path / 'output/build-telemetry'
  folder.mkdir(parents=True)
  (tmp_path / 'governance').mkdir()
  (tmp_path / 'governance/thresholds.yaml').write_text('retention_days: 30  # days\n')
  launches = [{'run': run, 'time': hours[0].isoformat()} for run in ('r', 'other')]
  records = [{'session_id': 's', 'agent_id': 'a'}, {'session_id': 'other', 'agent_id': 'b'}]
  for name, rows in {'runs': launches, 'phases': records, 'files': []}.items():
    (folder / f'{name}.jsonl').write_text(''.join(f'{json.dumps(r)}\n' for r in rows))
  events = [
    event('api_request', f'{t:%Y-%m-%dT%H:%M:%SZ}', session_id='s', cost_usd='1.5') for t in hours
  ]
  answers: dict[str, list[Any]] = {
    build_report.LOKI: list(zip([int(t.timestamp()) for t in hours], events, strict=True)),
    build_report.PROMETHEUS: [{'metric': {'job': 'j'}, 'values': [[0, '1']]}],
  }

  def get(url, params):
    if url == build_report.PROMETHEUS:
      return answers[url]
    return [
      {'stream': stream, 'values': [['0', '']]}
      for t, stream in answers[url]
      if params['start'] <= t * build_report.SECOND < params['end']
    ]

  monkeypatch.chdir(tmp_path)
  monkeypatch.setattr(build_report, '_get', get)
  monkeypatch.setattr(build_report, 'commits', list)
  return folder, answers


def test_a_run_is_exported_with_only_its_own_records(stack):
  folder, _ = stack
  assert build_report.main('r') == Path('output/build-telemetry/r/report.md')
  assert '| **All** | 2 | $3.00 |' in (folder / 'r/report.md').read_text()
  assert len(list((folder / 'r').glob('loki-r-*.json.gz'))) == 2
  assert (folder / 'r/prometheus-r.json.gz').exists()
  assert [json.loads(row)['run'] for row in (folder / 'r/runs.jsonl').open()] == ['r']
  assert [json.loads(row)['agent_id'] for row in (folder / 'r/phases.jsonl').open()] == ['a']


def test_a_later_exit_keeps_the_hours_loki_has_lost(stack):
  folder, answers = stack
  build_report.main('r')
  answers[build_report.LOKI] = answers[build_report.LOKI][1:]
  answers[build_report.PROMETHEUS] = []
  build_report.main('r')
  assert '| **All** | 2 | $3.00 |' in (folder / 'r/report.md').read_text()
  assert (folder / 'r/prometheus-r.json.gz').exists()
