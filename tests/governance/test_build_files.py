"""Spec 202612230851TW: in a measured session the PostToolUse hook records which file each
Read, Write and Edit touched, and nothing else from its input, without ever affecting the
session."""

import json
import os
import subprocess
from pathlib import Path

import pytest

PROJECT = Path(__file__).parent.parent.parent
HOOKS = Path(os.environ.get('HOOKS_DIR', '.claude/hooks'))
HOOKS = HOOKS if HOOKS.is_absolute() else PROJECT / HOOKS
HOOK = HOOKS / 'build_files.sh'
PRIVATE = 'private file content'
# Plan 202612230851TW, decision 1: the hook is a proposal until the apply.
pytestmark = pytest.mark.skipif(not HOOK.exists(), reason='build_files.sh is not applied yet')


def run(tmp_path, stdin, run_label='run-1'):
  project = tmp_path / 'project'
  if not project.exists():
    project.mkdir()
    (project / '.venv').symlink_to(PROJECT / '.venv')
  inherited = {k: v for k, v in os.environ.items() if k != 'BUILD_TELEMETRY_RUN'}
  env = {**inherited, 'CLAUDE_PROJECT_DIR': str(project)}
  if run_label is not None:
    env['BUILD_TELEMETRY_RUN'] = run_label
  return subprocess.run(  # noqa: S603 - the hook under test, with fixed inputs
    [HOOK], input=stdin, text=True, capture_output=True, check=False, env=env
  )


def use(tool, file_path, **tool_input):
  payload = {
    'hook_event_name': 'PostToolUse',
    'session_id': 's1',
    'tool_use_id': 'toolu_1',
    'tool_name': tool,
    'tool_input': {'file_path': str(file_path), **tool_input},
    'tool_response': {'content': PRIVATE},
  }
  return json.dumps(payload)


def records(tmp_path):
  path = tmp_path / 'project/output/build-telemetry/files.jsonl'
  return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []


def test_a_read_is_recorded_with_a_repo_relative_path(tmp_path):
  result = run(tmp_path, use('Read', tmp_path / 'project/app/agent.py'))
  assert (result.returncode, result.stdout, result.stderr) == (0, '', '')
  [record] = records(tmp_path)
  assert record.keys() == {'time', 'session_id', 'tool_use_id', 'tool', 'path'}
  assert (record['session_id'], record['tool_use_id']) == ('s1', 'toolu_1')
  assert (record['tool'], record['path']) == ('Read', 'app/agent.py')


@pytest.mark.parametrize(
  'file_path',
  ['/etc/hosts', '{project}/../elsewhere/x.py', '{project}-other/x.py'],
  ids=['absolute', 'dot-dot', 'sibling prefix'],
)
def test_a_path_outside_the_repo_is_not_named(tmp_path, file_path):
  run(tmp_path, use('Read', file_path.format(project=tmp_path / 'project')))
  assert [r['path'] for r in records(tmp_path)] == ['<outside>']


def test_no_content_from_the_input_is_recorded(tmp_path):
  edit = use('Edit', tmp_path / 'project/a.py', old_string=PRIVATE, new_string=PRIVATE)
  write = use('Write', tmp_path / 'project/b.py', content=PRIVATE)
  run(tmp_path, edit)
  run(tmp_path, write)
  text = (tmp_path / 'project/output/build-telemetry/files.jsonl').read_text()
  assert len(records(tmp_path)) == 2
  assert PRIVATE not in text


@pytest.mark.parametrize('run_label', [None, '', 'none'])
def test_an_unmeasured_session_records_nothing(tmp_path, run_label):
  result = run(tmp_path, use('Read', tmp_path / 'project/a.py'), run_label)
  assert result.returncode == 0
  assert records(tmp_path) == []


@pytest.mark.parametrize('stdin', ['', 'not json', '{"tool_name": "Read"}'])
def test_bad_input_exits_zero_silently(tmp_path, stdin):
  result = run(tmp_path, stdin)
  assert (result.returncode, result.stdout, result.stderr) == (0, '', '')
  assert records(tmp_path) == []
