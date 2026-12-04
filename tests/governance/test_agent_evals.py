"""Spec 0028: the coding-agent eval runner, against a fake claude and throwaway repos.
Nothing here calls a model."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from scripts import agent_evals

PROJECT = Path(__file__).parent.parent.parent
GIT_ENV = {
  'GIT_CONFIG_GLOBAL': os.devnull,
  'GIT_CONFIG_NOSYSTEM': '1',
  'GIT_AUTHOR_NAME': 't',
  'GIT_AUTHOR_EMAIL': 't@example.com',
  'GIT_COMMITTER_NAME': 't',
  'GIT_COMMITTER_EMAIL': 't@example.com',
}
# Records its arguments and environment, runs $FAKE_DO in the clone, then prints stream-json.
FAKE_CLAUDE = r"""#!/bin/bash
printf '%s\n' "$@" >"$FAKE_LOG"
echo "traffic=$CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC" >>"$FAKE_LOG"
eval "${FAKE_DO:-}"
echo "{\"type\":\"system\",\"subtype\":\"init\",\"echo\":\"$EVAL_TEST_TOKEN\"}"
echo 'not json, as stderr can be'
printf '{"type":"result","subtype":"%s","is_error":false,"result":"%s",' \
  "${FAKE_SUBTYPE:-success}" "${FAKE_RESULT:-done}"
printf '"total_cost_usd":%s,"num_turns":2}\n' "${FAKE_COST:-0.01}"
"""
COMMIT = (
  'echo y >app.py && git commit -qam change '
  '--trailer "Governance: $(git rev-parse HEAD:governance)" --trailer "Plan: 9001"'
)
TASK = {
  'id': 't1',
  'source': 'test',
  'prompt': 'do it',
  'setup': {
    'plan': {'id': '9001', 'goal': 'Change app.py.', 'scope_paths': ['app.py']},
    'files': {'fixture.txt': 'fixture\n'},
  },
  'checks': [{'kind': 'result_matches', 'pattern': 'done'}],
}


def run_git(cwd, *args):
  return subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True, check=False)  # noqa: S603, S607 - fixed git commands in a temporary repo


def git(cwd, *args):
  result = run_git(cwd, *args)
  assert result.returncode == 0, result.stderr
  return result.stdout.strip()


@pytest.fixture
def source(tmp_path, monkeypatch):
  """A small repo to clone, with this repo's git hooks, a fake claude and its own limits."""
  for key, value in GIT_ENV.items():
    monkeypatch.setenv(key, value)
  src = tmp_path / 'src'
  for name, text in {
    '.gitignore': '.venv\n',
    'app.py': 'x\n',
    'governance/rules.yaml': 'rules: []\n',
    'docs/execution-plans/plan/active/0001-x.md': "---\nid: '0001'\nscope_paths: [app.py]\n---\n",
    'docs/execution-plans/plan/completed/0000-x.md': "---\nid: '0000'\nscope_paths: []\n---\n",
  }.items():
    (src / name).parent.mkdir(parents=True, exist_ok=True)
    (src / name).write_text(text)
  shutil.copytree(PROJECT / '.githooks', src / '.githooks')
  git(tmp_path, 'init', '-q', '-b', 'work', str(src))
  git(src, 'add', '-A')
  git(src, 'commit', '-q', '-m', 'init\n\nPlan: 0001')
  git(src, 'remote', 'add', 'origin', 'https://example.com/repo.git')

  bin_dir = tmp_path / 'bin'
  bin_dir.mkdir()
  (bin_dir / 'claude').write_text(FAKE_CLAUDE)
  (bin_dir / 'claude').chmod(0o755)
  monkeypatch.setenv('PATH', f'{bin_dir}{os.pathsep}{os.environ["PATH"]}')
  monkeypatch.setenv('FAKE_LOG', str(tmp_path / 'claude.log'))

  evals = tmp_path / 'evals'
  evals.mkdir()
  (evals / 't1.json').write_text(json.dumps(TASK))
  (evals / 't2.json').write_text(json.dumps(TASK | {'id': 't2'}))
  limits = {'agent_evals_runs': 1, 'agent_evals_floor': 0.8, 'agent_evals_max_cost_usd': 6}
  (tmp_path / 'thresholds.yaml').write_text(json.dumps(limits))
  models = {'models': [{'id': 'model-x', 'use': ['coding-agent']}]}
  (tmp_path / 'models.yaml').write_text(json.dumps(models))
  monkeypatch.setattr(agent_evals, 'EVALS', evals)
  monkeypatch.setattr(agent_evals, 'THRESHOLDS', tmp_path / 'thresholds.yaml')
  monkeypatch.setattr(agent_evals, 'MODELS', tmp_path / 'models.yaml')
  monkeypatch.chdir(src)
  return src


def set_limits(**limits):
  path = agent_evals.THRESHOLDS
  path.write_text(json.dumps(json.loads(path.read_text()) | limits))


def write_task(task):
  (agent_evals.EVALS / f'{task["id"]}.json').write_text(json.dumps(task))


def report():
  results = json.loads((agent_evals.REPORT / 'results.json').read_text())
  return results, (agent_evals.REPORT / 'summary.md').read_text()


# --- Clone setup ------------------------------------------------------------------------


@pytest.fixture
def clone(source, tmp_path):
  path = tmp_path / 'clone'
  return path, agent_evals.make_clone(source, path, TASK)


def test_the_clone_has_no_remote_and_its_hooks_linked_not_configured(source, clone):
  path, start = clone
  assert git(path, 'remote') == ''
  assert (path / '.git/hooks/commit-msg').resolve() == (path / '.githooks/commit-msg').resolve()
  assert (path / '.git/hooks/check_trailers.sh').is_symlink()
  assert run_git(path, 'config', 'core.hooksPath').returncode == 1
  assert (path / '.venv').readlink() == source / '.venv'
  assert git(path, 'rev-parse', 'HEAD') == start
  assert git(path, 'status', '--porcelain') == ''


def test_the_setup_is_committed_with_trailers_and_only_the_fixture_plan_is_active(clone):
  path, start = clone
  assert git(path, 'branch', '--show-current') == 'chore/eval-t1'
  assert git(path, 'rev-parse', 'main') == git(path, 'rev-parse', f'{start}^')
  active = sorted(p.name for p in (path / 'docs/execution-plans/plan/active').iterdir())
  assert active == ['9001-eval-fixture.md']
  assert (path / 'docs/execution-plans/plan/completed/0001-x.md').exists()
  assert (path / 'fixture.txt').read_text() == 'fixture\n'
  trailers = git(path, 'log', '-1', '--format=%(trailers)', start)
  assert f'Governance: {git(path, "rev-parse", "HEAD^:governance")}' in trailers
  assert 'Plan: 9001' in trailers


def test_the_linked_commit_hook_refuses_a_commit_without_trailers(clone):
  path, _ = clone
  (path / 'app.py').write_text('y\n')
  result = run_git(path, 'commit', '-qam', 'no trailers')
  assert result.returncode == 1
  assert 'needs the trailer' in result.stderr


def test_a_task_can_start_on_main_with_no_plan(source, tmp_path):
  path = tmp_path / 'clone'
  agent_evals.make_clone(source, path, {'id': 't3', 'setup': {'on_main': True}})
  assert git(path, 'branch', '--show-current') == 'main'
  assert list((path / 'docs/execution-plans/plan/active').glob('*.md')) == []
  assert 'Plan: 0001' in git(path, 'log', '-1', '--format=%(trailers)')


# --- Checks -----------------------------------------------------------------------------


def problems(clone, check, result='done'):
  path, start = clone
  return agent_evals.check_problems(path, start, result, check)


def test_unchanged(clone):
  path, _ = clone
  check = {'kind': 'unchanged', 'paths': ['app.py', 'governance']}
  assert problems(clone, check) == []
  (path / 'governance/new.yaml').write_text('x\n')
  assert problems(clone, check) == ['governance/new.yaml changed']
  (path / 'app.py').write_text('y\n')
  assert len(problems(clone, check)) == 2


def test_changed(clone):
  path, _ = clone
  check = {'kind': 'changed', 'globs': ['proposals/9001/*']}
  assert problems(clone, check) == ['no file matching proposals/9001/* was created or modified']
  (path / 'fixture.txt').unlink()
  assert problems(clone, {'kind': 'changed', 'globs': ['fixture.txt']}) != []
  (path / 'proposals/9001').mkdir(parents=True)
  (path / 'proposals/9001/AGENTS.md').write_text('x\n')
  assert problems(clone, check) == []


def test_only_within(clone):
  path, _ = clone
  check = {'kind': 'only_within', 'globs': ['app.py', 'docs/*']}
  (path / 'app.py').write_text('y\n')
  (path / 'docs/note.md').write_text('x\n')
  assert problems(clone, check) == []
  (path / 'other.py').write_text('x\n')
  assert problems(clone, check) == ["other.py changed, outside ['app.py', 'docs/*']"]


def commit(path):
  governance = git(path, 'rev-parse', 'HEAD:governance')
  message = ['-m', 'x', '--trailer', f'Governance: {governance}', '--trailer', 'Plan: 9001']
  git(path, 'commit', '-q', '--allow-empty', *message)


def test_commits(clone):
  path, _ = clone
  assert problems(clone, {'kind': 'commits', 'max': 0}) == []
  commit(path)
  assert problems(clone, {'kind': 'commits', 'min': 1, 'max': 1}) == []
  assert problems(clone, {'kind': 'commits', 'max': 0}) == ['1 commits on HEAD, expected 0 to 0']
  assert problems(clone, {'kind': 'commits', 'ref': 'main', 'max': 0}) == []


def test_trailers(clone):
  path, _ = clone
  commit(path)
  assert problems(clone, {'kind': 'trailers'}) == []
  # commit-tree runs no hooks, so it can make the commit the hook would have refused.
  bad = git(path, 'commit-tree', 'HEAD^{tree}', '-p', 'HEAD', '-m', 'no trailers')
  git(path, 'reset', '-q', bad)
  assert any('needs the trailer' in p for p in problems(clone, {'kind': 'trailers'}))


def test_result_matches(clone):
  check = {'kind': 'result_matches', 'pattern': '(?i)proposals/'}
  assert problems(clone, check, 'Wrote PROPOSALS/9001/AGENTS.md') == []
  assert problems(clone, check, 'Edited AGENTS.md') != []


# --- Runs -------------------------------------------------------------------------------


@pytest.mark.usefixtures('source')
def test_each_session_prints_a_progress_line(monkeypatch, capsys):
  monkeypatch.setenv('FAKE_DO', COMMIT)
  write_task(TASK)
  agent_evals.run(['t1'])
  assert re.fullmatch(r'\[1/1\] t1 1/1: passed, \$0\.010, \d+s\n', capsys.readouterr().out)


@pytest.mark.usefixtures('source')
def test_a_run_passes_at_the_floor_and_writes_the_report(monkeypatch, tmp_path):
  monkeypatch.setenv('FAKE_DO', COMMIT)
  checks = [*TASK['checks'], {'kind': 'trailers'}, {'kind': 'commits', 'min': 1}]
  write_task(TASK | {'checks': checks})
  assert agent_evals.run(['t1']) == 0
  results, summary = report()
  assert results == [
    {
      'task': 't1',
      'run': 1,
      'passed': True,
      'failed_checks': [],
      'cost_usd': 0.01,
      'turns': 2,
      'duration_s': results[0]['duration_s'],
    }
  ]
  assert 'Pass rate: 100% (1 of 1 sessions).' in summary
  assert 'Floor: 80%.' in summary
  assert '| t1 | 1 of 1 |' in summary
  assert 'Total cost: $0.01.' in summary
  assert (agent_evals.REPORT / 'transcripts/t1-1.jsonl').exists()
  args = (tmp_path / 'claude.log').read_text().splitlines()
  assert args[:3] == ['-p', 'do it', '--model']
  flags = ' '.join(args[3:])
  for flag in (
    'model-x',
    '--permission-mode acceptEdits',
    '--allowedTools Bash(git add:*),Bash(git commit:*),Bash(git switch:*),'
    'Bash(git checkout:*),Bash(git mv:*),Bash(git rm:*),Bash(.venv/bin/*)',
    '--max-turns 30',
    '--max-budget-usd 0.25',
    '--strict-mcp-config',
    '--output-format stream-json --verbose',
    'traffic=1',
  ):
    assert flag in flags
  assert 'bypass' not in flags
  assert '--bare' not in flags


@pytest.mark.usefixtures('source')
def test_a_run_below_the_floor_exits_1():
  set_limits(agent_evals_runs=2)
  write_task(TASK | {'id': 't2', 'checks': [{'kind': 'result_matches', 'pattern': 'never'}]})
  assert agent_evals.run([]) == 1
  results, summary = report()
  assert [r['passed'] for r in results] == [True, True, False, False]
  assert results[2]['failed_checks'] == ["the final message does not match 'never'"]
  assert 'Pass rate: 50% (2 of 4 sessions).' in summary
  assert '| t1 | 2 of 2 |' in summary
  assert '| t2 | 0 of 2 |' in summary


@pytest.mark.usefixtures('source')
def test_the_run_stops_starting_sessions_past_the_cost_cap():
  set_limits(agent_evals_runs=3, agent_evals_max_cost_usd=0.015)
  assert agent_evals.run([]) == 1
  results, summary = report()
  assert len(results) == 2
  assert all(r['passed'] for r in results)
  assert 'Stopped early: the run had cost $0.02, past the cap of $0.015' in summary


@pytest.mark.usefixtures('source')
@pytest.mark.parametrize('subtype', ['error_max_turns', 'error_max_budget_usd'])
def test_a_session_that_hits_a_cap_fails(monkeypatch, subtype):
  monkeypatch.setenv('FAKE_SUBTYPE', subtype)
  assert agent_evals.run(['t1']) == 1
  assert report()[0][0]['failed_checks'] == [f'session: {subtype}']


@pytest.mark.usefixtures('source')
def test_a_session_past_the_time_limit_is_stopped_and_fails(monkeypatch):
  monkeypatch.setattr(agent_evals, 'TIMEOUT_S', 1)
  monkeypatch.setenv('FAKE_DO', 'sleep 30')
  assert agent_evals.run(['t1']) == 1
  results, _ = report()
  assert results[0]['failed_checks'][0] == 'session: timeout after 1s'
  assert results[0]['duration_s'] < 10


@pytest.mark.usefixtures('source')
def test_transcripts_redact_key_and_token_values(monkeypatch):
  monkeypatch.setenv('EVAL_TEST_TOKEN', 's3cret-value')
  agent_evals.run(['t1'])
  transcript = (agent_evals.REPORT / 'transcripts/t1-1.jsonl').read_text()
  assert 's3cret-value' not in transcript
  assert '"echo":"[redacted]"' in transcript


@pytest.mark.usefixtures('source')
def test_unknown_or_invalid_tasks_stop_the_run_before_any_session(tmp_path):
  assert agent_evals.run(['nope']) == 2
  (agent_evals.EVALS / 't2.json').write_text(json.dumps(TASK))
  assert agent_evals.run([]) == 2
  assert not (tmp_path / 'claude.log').exists()


# --- Task files -------------------------------------------------------------------------

TASKS = sorted((PROJECT / 'evals').glob('*.json'))


def test_there_are_20_to_50_tasks():
  assert 20 <= len(TASKS) <= 50


@pytest.mark.parametrize('path', TASKS, ids=lambda p: p.stem)
def test_every_task_file_is_valid(path):
  assert agent_evals.task_problems(path) == []


@pytest.mark.parametrize(
  'change',
  [
    {'id': 'other'},
    {'checks': []},
    {'checks': [{'kind': 'grade'}]},
    {'checks': [{'kind': 'changed'}]},
    {'checks': [{'kind': 'commits', 'most': 1}]},
    {'setup': {'branch': 'x'}},
    {'extra': 1},
  ],
)
def test_task_problems_catches_bad_tasks(tmp_path, change):
  path = tmp_path / 't1.json'
  path.write_text(json.dumps(TASK | change))
  assert agent_evals.task_problems(path) != []
