"""Spec 0028 play 12: the CI failure triage, against a fake gh, a fake claude and a
throwaway repo. Nothing here calls a model or GitHub."""

import json
import os
import subprocess

import pytest

from scripts import ci_triage

GIT_ENV = {
  'GIT_CONFIG_GLOBAL': os.devnull,
  'GIT_CONFIG_NOSYSTEM': '1',
  'GIT_AUTHOR_NAME': 't',
  'GIT_AUTHOR_EMAIL': 't@example.com',
  'GIT_COMMITTER_NAME': 't',
  'GIT_COMMITTER_EMAIL': 't@example.com',
}
FAKE_GH = r"""#!/bin/bash
case "$1 $2" in
  'run view') if [[ " $* " == *' --log-failed '* ]]; then seq 1 500; else cat "$FAKE_RUN"; fi ;;
  'api '*) cat "$FAKE_API" ;;
esac
"""
# Records its arguments and what it was given to read, then prints a json result.
FAKE_CLAUDE = r"""#!/bin/bash
printf '%s\n' "$@" >"$FAKE_LOG"
{
  echo "log=$(wc -l <failed.log | tr -d ' ') first=$(head -1 failed.log)"
  echo "diff=$(wc -l <diff.patch | tr -d ' ')"
  echo "head=$(cat head/app.py)"
} >>"$FAKE_LOG"
if [[ -n $FAKE_OUT ]]; then
  echo "$FAKE_OUT"
else
  echo '{"type":"result","subtype":"success","is_error":false,"result":"## Likely cause\n\nx\n"}'
fi
"""
FAILED_STEP = [
  {'conclusion': 'success', 'steps': [{'conclusion': 'success'}, {'conclusion': 'failure'}]}
]


def git(cwd, *args):
  result = subprocess.run(['git', *args], cwd=cwd, check=True, capture_output=True, text=True)  # noqa: S603, S607 - fixed git commands in a temporary repo
  return result.stdout.strip()


@pytest.fixture
def repo(tmp_path, monkeypatch):
  for key, value in GIT_ENV.items():
    monkeypatch.setenv(key, value)
  path = tmp_path / 'repo'
  path.mkdir()
  git(path, 'init', '-q', '-b', 'main')
  (path / 'app.py').write_text('base\n')
  git(path, 'add', '-A')
  git(path, 'commit', '-q', '-m', 'base')
  bin_dir = tmp_path / 'bin'
  bin_dir.mkdir()
  for name, text in {'gh': FAKE_GH, 'claude': FAKE_CLAUDE}.items():
    (bin_dir / name).write_text(text)
    (bin_dir / name).chmod(0o755)
  monkeypatch.setenv('PATH', f'{bin_dir}{os.pathsep}{os.environ["PATH"]}')
  monkeypatch.setenv('FAKE_LOG', str(tmp_path / 'claude.log'))
  monkeypatch.setenv('FAKE_RUN', str(tmp_path / 'run.json'))
  monkeypatch.setenv('FAKE_API', str(tmp_path / 'api.json'))
  (tmp_path / 'models.yaml').write_text(
    json.dumps({'models': [{'id': 'm', 'use': ['coding-agent']}]})
  )
  monkeypatch.setattr(ci_triage, 'MODELS', tmp_path / 'models.yaml')
  monkeypatch.chdir(path)
  return path


def head_commit(repo, message='head'):
  (repo / 'app.py').write_text('head\n')
  (repo / 'big.txt').write_text(''.join(f'{n}\n' for n in range(2500)))
  git(repo, 'add', '-A')
  git(repo, 'commit', '-q', '-m', message)
  return git(repo, 'rev-parse', 'HEAD')


@pytest.mark.parametrize(
  ('jobs', 'expected'),
  [
    ([{'conclusion': 'failure', 'steps': []}], True),
    (FAILED_STEP, True),
    ([{'conclusion': 'success', 'steps': [{'conclusion': 'skipped'}]}], False),
    ([], False),
  ],
)
def test_failed_counts_failed_jobs_and_steps(jobs, expected):
  assert ci_triage.failed(jobs) is expected


@pytest.mark.parametrize(
  ('message', 'jobs', 'reason'),
  [
    ('head', FAILED_STEP, ''),
    ('head\n\nci-triage: no', FAILED_STEP, 'Skipped: the head commit has the trailer'),
    ('head\n\nci-triage: yes', FAILED_STEP, ''),
    ('head', [{'conclusion': 'success', 'steps': []}], 'No job or step failed'),
  ],
)
def test_skip_reason(repo, tmp_path, message, jobs, reason):
  sha = head_commit(repo, message)
  (tmp_path / 'run.json').write_text(json.dumps({'jobs': jobs, 'headSha': sha}))
  found = ci_triage.skip_reason('7')
  assert found.startswith(reason) if reason else found == ''


@pytest.mark.parametrize('from_pr', [True, False])
def test_triage_gives_capped_data_read_only_with_no_project_settings(repo, tmp_path, from_pr):
  base = git(repo, 'rev-parse', 'HEAD')
  head = head_commit(repo)
  prs = [{'base': {'sha': base}}] if from_pr else []
  (tmp_path / 'api.json').write_text(json.dumps({'head_sha': head, 'pull_requests': prs}))
  git(repo, 'checkout', '-q', base)
  assert ci_triage.triage('7') == '## Likely cause\n\nx\n'
  args, given = (tmp_path / 'claude.log').read_text().split('--output-format\njson\n')
  # Read from the session's cwd, so it is the temporary directory that holds head/.
  assert given.splitlines() == ['log=400 first=101', 'diff=2000', 'head=head']
  assert args.startswith(f'-p\n{ci_triage.PROMPT}\n--model\nm\n')
  flags = ' '.join(args.splitlines())
  assert '/head --permission-mode' in flags
  for flag in (
    '--setting-sources user --add-dir',
    '--permission-mode dontAsk --allowedTools Read,Grep,Glob',
    '--max-turns 15',
    '--max-budget-usd 0.10',
    '--strict-mcp-config',
  ):
    assert flag in flags


def test_a_failed_session_says_the_triage_is_unavailable(repo, tmp_path, monkeypatch):
  head = head_commit(repo)
  (tmp_path / 'api.json').write_text(json.dumps({'head_sha': head, 'pull_requests': []}))
  monkeypatch.setenv('FAKE_OUT', '{"type":"result","subtype":"error_max_turns","is_error":true}')
  assert ci_triage.triage('7').startswith('Triage unavailable: the session ended with error_max')
