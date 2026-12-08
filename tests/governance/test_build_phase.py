"""Spec 202612042212TW: the SubagentStop hook records each subagent's phase, and nothing else
from its prompt, without ever affecting the session."""

import json
import os
import subprocess
from pathlib import Path

import pytest

PROJECT = Path(__file__).parent.parent.parent
HOOKS = Path(os.environ.get('HOOKS_DIR', '.claude/hooks'))
HOOKS = HOOKS if HOOKS.is_absolute() else PROJECT / HOOKS
HOOK = HOOKS / 'build_phase.sh'
PRIVATE = 'private prompt text'
STARTED = '2026-12-08T19:51:18.553Z'

# Plan 202612042212TW decision 3: removed once the owner applies the proposal.
pytestmark = pytest.mark.skipif(
  not HOOK.exists(), reason='no build_phase.sh in HOOKS_DIR until the proposal is applied'
)


def transcript(tmp_path, content):
  path = tmp_path / 'agent.jsonl'
  lines = [
    {'type': 'user', 'timestamp': STARTED, 'message': {'role': 'user', 'content': content}},
    {
      'type': 'assistant',
      'timestamp': STARTED,
      'message': {'role': 'assistant', 'content': [{'type': 'text', 'text': 'Phase: reply'}]},
    },
  ]
  path.write_text(''.join(json.dumps(line) + '\n' for line in lines))
  return path


def run(tmp_path, stdin, curl_exit=0):
  # A stub curl keeps the post off the network and saves its body and URL.
  bin_dir = tmp_path / 'bin'
  bin_dir.mkdir(exist_ok=True)
  curl = bin_dir / 'curl'
  curl.write_text(
    f'#!/bin/bash\nprintf %s "${{@: -2:1}}" >{tmp_path}/body\n'
    f'printf %s "${{@: -1}}" >{tmp_path}/url\nexit {curl_exit}\n'
  )
  curl.chmod(0o755)
  project = tmp_path / 'project'
  project.mkdir(exist_ok=True)
  env = {
    **os.environ,
    'PATH': f'{bin_dir}:{os.environ["PATH"]}',
    'CLAUDE_PROJECT_DIR': str(project),
  }
  return subprocess.run(  # noqa: S603 - the hook under test, with fixed inputs
    [HOOK], input=stdin, text=True, capture_output=True, check=False, env=env
  )


def stop(tmp_path, content, **fields):
  payload = {
    'hook_event_name': 'SubagentStop',
    'session_id': 's1',
    'agent_id': 'a1',
    'agent_type': 'verifier',
    'agent_transcript_path': str(transcript(tmp_path, content)),
    **fields,
  }
  return run(tmp_path, json.dumps(payload))


def records(tmp_path):
  log = tmp_path / 'project/output/build-telemetry/phases.jsonl'
  return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []


def phase(tmp_path, content):
  result = stop(tmp_path, content)
  assert (result.returncode, result.stdout) == (0, '')
  return records(tmp_path)[0]['phase']


def test_an_explicit_label_wins_over_a_part_id(tmp_path):
  assert phase(tmp_path, 'Build A02 and A01 for this slice.\nPhase: slice-search_1.0\n') == (
    'slice-search_1.0'
  )


@pytest.mark.parametrize(
  'label', ['Phase: two words', 'Phase: semi;colon', 'Phase: ' + 'a' * 41, '  Phase: indented']
)
def test_a_bad_label_is_ignored(tmp_path, label):
  assert phase(tmp_path, f'{label}\nRun part A03b.') == 'A03b'


def test_the_first_part_id_when_there_is_no_label(tmp_path):
  content = [{'type': 'text', 'text': 'Run part A03b of plan A00, then A01. Not XA02.'}]
  assert phase(tmp_path, content) == 'A03b'


@pytest.mark.parametrize('content', ['Run the checks.', 'Parts A00 and A06 only.'])
def test_the_agent_type_when_there_is_neither(tmp_path, content):
  assert phase(tmp_path, content) == 'verifier'


def test_the_record_has_every_field_and_no_prompt_text(tmp_path):
  stop(tmp_path, f'Phase: A01\nThe key is {PRIVATE}.')
  [record] = records(tmp_path)
  assert set(record) == {
    'time',
    'session_id',
    'agent_id',
    'agent_type',
    'phase',
    'started',
    'duration_ms',
  }
  assert record['session_id'] == 's1'
  assert record['agent_id'] == 'a1'
  assert record['started'] == STARTED
  assert record['duration_ms'] > 0
  body = (tmp_path / 'body').read_text()
  assert PRIVATE not in json.dumps(record)
  assert PRIVATE not in body
  assert (tmp_path / 'url').read_text() == 'http://127.0.0.1:4318/v1/logs'
  [log] = json.loads(body)['resourceLogs']
  assert log['resource']['attributes'] == [
    {'key': 'service.name', 'value': {'stringValue': 'build-phase'}}
  ]
  attributes = log['scopeLogs'][0]['logRecords'][0]['attributes']
  assert {a['key'] for a in attributes} == set(record)


def test_a_down_collector_still_leaves_the_record(tmp_path):
  payload = {
    'session_id': 's1',
    'agent_id': 'a1',
    'agent_type': 'verifier',
    'agent_transcript_path': str(transcript(tmp_path, 'A02')),
  }
  result = run(tmp_path, json.dumps(payload), curl_exit=7)
  assert (result.returncode, result.stdout, result.stderr) == (0, '', '')
  assert records(tmp_path)[0]['phase'] == 'A02'


@pytest.mark.parametrize(
  'stdin',
  [
    'not json',
    '{}',
    json.dumps({'session_id': 's1', 'agent_id': 'a1', 'agent_transcript_path': '/nonexistent'}),
  ],
  ids=['bad input', 'no transcript path', 'missing transcript'],
)
def test_bad_input_never_affects_the_session(tmp_path, stdin):
  result = run(tmp_path, stdin)
  assert (result.returncode, result.stdout, result.stderr) == (0, '', '')
  assert records(tmp_path) == []
