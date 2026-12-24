"""Spec 202612240818TW: check_proposal.sh runs the checks with a proposal applied, in a clone,
and leaves this repo as it was."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest

SCRIPT = Path(__file__).parent.parent.parent / 'scripts/check_proposal.sh'
GIT_ENV = {
  'GIT_CONFIG_GLOBAL': os.devnull,
  'GIT_CONFIG_NOSYSTEM': '1',
  'GIT_AUTHOR_NAME': 't',
  'GIT_AUTHOR_EMAIL': 't@example.com',
  'GIT_COMMITTER_NAME': 't',
  'GIT_COMMITTER_EMAIL': 't@example.com',
}
HEAD = 'Governance check. Baseline: x\n'
HOOKS_PATH = 'git config core.hooksPath is not .githooks in this clone'
WEAKENED = 'FAIL medium - [weakened]: tool x was added at tier free since main'
# The checks are stubs that read their results from committed files.
FILES = {
  '.gitignore': '.venv\n',
  'governance/rules.yaml': 'rules: []\n',
  'findings': f'{HEAD}FAIL high GOV-004 "x" [enforced]: {HOOKS_PATH}\n',
  '.claude/hooks/checks_on_stop.sh': '#!/bin/bash\n'
  '[[ ! -e broken ]] || { echo bad test; exit 2; }\n',
  '.venv/bin/python': '#!/bin/bash\n[[ $1 == -m ]] && { cat findings; exit 1; }\n'
  '[[ ! -e unproven ]] || { echo unproven control; exit 1; }\n',
  'proposals/0001/new.txt': 'x\n',
}


def run(root, *command):
  return subprocess.run(  # noqa: S603 - fixed commands in a temporary repo
    command, cwd=root, env={**os.environ, **GIT_ENV}, capture_output=True, text=True, check=False
  )


def git(root, *args):
  result = run(root, 'git', *args)
  assert result.returncode == 0, result.stderr
  return result.stdout


def commit(root):
  git(root, 'add', '-A')
  git(root, 'commit', '-q', '-m', 'm')


@pytest.fixture
def repo(tmp_path):
  root = tmp_path / 'repo'
  for name, text in FILES.items():
    (root / name).parent.mkdir(parents=True, exist_ok=True)
    (root / name).write_text(text)
    (root / name).chmod(0o755)
  (root / 'scripts').mkdir()
  shutil.copy(SCRIPT, root / 'scripts')
  git(root, 'init', '-q', '-b', 'main')
  commit(root)
  return root


def propose(root, name, text='x\n'):
  (root / 'proposals/0001' / name).write_text(text)
  commit(root)


def check(root):
  return run(root, 'scripts/check_proposal.sh', '0001')


def test_a_good_proposal_passes_and_changes_nothing_here(repo):
  before = git(repo, 'rev-parse', 'HEAD')
  result = check(repo)
  assert result.returncode == 0, result.stderr
  assert result.stdout.endswith('accept:\nnone\n')
  assert not (repo / 'new.txt').exists()
  assert (git(repo, 'rev-parse', 'HEAD'), git(repo, 'status', '--porcelain')) == (before, '')


@pytest.mark.parametrize(
  ('name', 'message'), [('broken', 'bad test'), ('unproven', 'unproven control')]
)
def test_a_proposal_that_fails_a_check_once_applied_fails(repo, name, message):
  propose(repo, name)
  result = check(repo)
  assert result.returncode == 1
  assert message in result.stderr


def test_weakenings_are_listed_and_pass(repo):
  propose(repo, 'findings', f'{HEAD}{WEAKENED}\n')
  result = check(repo)
  assert result.returncode == 0, result.stderr
  assert WEAKENED in result.stdout


@pytest.mark.parametrize(
  'findings',
  [
    f'{HEAD}FAIL medium GOV-003 "y" [coverage]: no check defined\n',
    'Traceback (most recent call last):\n',
  ],
)
def test_any_other_finding_or_a_crash_fails(repo, findings):
  propose(repo, 'findings', findings)
  result = check(repo)
  assert result.returncode == 1
  assert findings.splitlines()[-1] in result.stderr


def test_it_needs_a_proposal_and_a_clean_tree(repo):
  assert run(repo, 'scripts/check_proposal.sh').returncode == 2
  assert run(repo, 'scripts/check_proposal.sh', '0002').returncode == 2
  (repo / 'new.txt').write_text('x\n')
  assert 'commit your changes first' in check(repo).stderr
