"""Spec 202612240818TW: archive_build.py commits a build's record to a docs/ branch that passes
the repo's own checks, and commits nothing when the telemetry isn't safe to publish."""

import gzip
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from scripts import archive_build

PROJECT = Path(__file__).parent.parent.parent
RUN = 'run-202612231656'
ARCHIVED = PROJECT / 'docs/records/builds' / RUN / 'telemetry'
BRANCH = f'docs/build-{RUN}'
DOCS = 'docs/execution-plans'


def git(*args):
  result = subprocess.run(['git', *args], capture_output=True, text=True, check=False)  # noqa: S603, S607 - fixed git commands in a temporary repo
  assert result.returncode == 0, result.stderr
  return result.stdout.strip()


def write(name, text='x\n'):
  Path(name).parent.mkdir(parents=True, exist_ok=True)
  Path(name).write_text(text)


@pytest.fixture
def repo(tmp_path, monkeypatch):
  """The first run's telemetry as an export, on an agent's branch, with this repo's git hooks."""
  root = tmp_path / 'repo'
  root.mkdir()
  monkeypatch.chdir(root)
  bin_dir = tmp_path / 'bin'
  bin_dir.mkdir()
  (bin_dir / 'gitleaks').write_text('#!/bin/bash\nexit "${GITLEAKS_EXIT:-0}"\n')
  (bin_dir / 'gitleaks').chmod(0o755)
  monkeypatch.setenv('PATH', f'{bin_dir}:{os.environ["PATH"]}')
  monkeypatch.setenv('GIT_CONFIG_GLOBAL', os.devnull)
  monkeypatch.setenv('GIT_CONFIG_NOSYSTEM', '1')
  git('init', '-q', '-b', 'main')
  git('config', 'user.name', 'Test Owner')
  git('config', 'user.email', 'owner@example.com')
  write('.gitignore', 'output/\n')
  write('governance/rules.yaml', 'rules: []\n')
  git('add', '-A')
  git('commit', '-q', '-m', 'root')
  # Linked, as agent_evals.py links them. The worktree shares .git/hooks.
  for hook in (PROJECT / '.githooks').iterdir():
    (root / '.git/hooks' / hook.name).symlink_to(hook)
  git('switch', '-q', '-c', 'governance/agent-build-csv')
  for folder in ('intent', 'spec', 'plan/completed'):
    write(f'{DOCS}/{folder}/0001-agent-csv.md', f'{folder}\n')
  write(f'{DOCS}/handoffs/0001-build.md', 'lessons\n')
  git('add', '-A')
  git('commit', '-q', '-m', f'm\n\nGovernance: {git("rev-parse", "HEAD:governance")}\nPlan: 0001')
  for path in ARCHIVED.glob('*.json.gz'):
    label = f'{RUN}-post' if '-post' in path.name else RUN
    exported = Path('output/build-telemetry') / label
    write(exported / 'report.md', f'{label}\n')
    shutil.copy(path, exported)
  for records in ('runs', 'phases', 'files'):
    shutil.copy(ARCHIVED / f'{records}.jsonl', f'output/build-telemetry/{RUN}')
  return root


def archive():
  return archive_build.main(RUN, 'discarded', 'It only tested the skill.')


def show(name):
  return git('show', f'{BRANCH}:docs/records/builds/{RUN}/{name}')


@pytest.mark.usefixtures('repo')
def test_the_record_is_committed_from_main_and_the_code_tagged():
  agent = git('rev-parse', 'HEAD')
  assert f'git push origin {BRANCH} build/{RUN}' in archive()
  readme = show('README.md')
  assert '**Outcome: discarded.** It only tested the skill.' in readme
  assert '$26.05 over 312 API requests in the run, $12.71 over 123 API requests' in readme
  assert (show('report.md'), show('report-post.md')) == (RUN, f'{RUN}-post')
  assert (show('design/spec.md'), show('design/handoff-build.md')) == ('spec', 'lessons')
  listed = git('ls-tree', '-r', '--name-only', BRANCH, f'docs/records/builds/{RUN}/telemetry/')
  assert len(listed.splitlines()) == len([p for p in ARCHIVED.iterdir() if p.is_file()])
  assert git('rev-parse', f'build/{RUN}^{{commit}}') == agent
  assert git('merge-base', BRANCH, 'main') == git('rev-parse', 'main')
  assert git('status', '--porcelain') == ''
  assert len(git('worktree', 'list').splitlines()) == 1


@pytest.mark.usefixtures('repo')
def test_the_branch_passes_cis_plan_checks():
  archive()
  git('switch', '-q', BRANCH)
  commands: list[list[str | Path]] = [
    [PROJECT / '.githooks/check_trailers.sh', 'main..HEAD'],
    [PROJECT / '.githooks/check_branch.sh', '--pr', BRANCH, 'main..HEAD'],
    [sys.executable, PROJECT / 'scripts/check_scope.py', 'main..HEAD'],
    [sys.executable, PROJECT / 'scripts/check_chain.py', 'main..HEAD'],
  ]
  for command in commands:
    result = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603 - this repo's own checks
    assert result.returncode == 0, result.stderr


def _events(**fields):
  path = Path(f'output/build-telemetry/{RUN}/loki-{RUN}-extra.json.gz')
  row = {'stream': {'event_name': 'x', **fields}, 'values': [['0', '']]}
  path.write_bytes(gzip.compress(json.dumps({'data': {'result': [row]}}).encode()))


@pytest.mark.usefixtures('repo')
@pytest.mark.parametrize(
  ('spoil', 'message'),
  [
    (lambda _: _events(user_email='x'), 'user_email'),
    (lambda _: _events(prompt='Build me an agent'), 'prompt or reply text'),
    (lambda _: _events(tool_name='test owner'), 'your git name'),
    (lambda _: _events(tool_name=f'{Path.home()}/x'), 'home folder'),
    (lambda m: m.setattr(archive_build, 'MAX_BYTES', 10), 'over the limit'),
    (lambda m: m.setenv('GITLEAKS_EXIT', '1'), 'found a secret'),
    (lambda m: m.setattr(shutil, 'which', lambda _: None), 'not installed'),
  ],
  ids=['new field', 'content', 'name', 'home', 'size', 'secret', 'no gitleaks'],
)
def test_unsafe_telemetry_commits_nothing(monkeypatch, spoil, message):
  spoil(monkeypatch)
  with pytest.raises(SystemExit, match=message):
    archive()
  assert git('for-each-ref', '--format=%(refname:short)', f'refs/heads/{BRANCH}', 'refs/tags') == ''


def test_a_refused_commit_leaves_no_branch_worktree_or_tag(repo):
  hook = repo / '.git/hooks/commit-msg'
  hook.unlink()
  hook.write_text('#!/bin/bash\necho refused >&2\nexit 1\n')
  hook.chmod(0o755)
  with pytest.raises(SystemExit, match='refused'):
    archive()
  assert git('for-each-ref', '--format=%(refname:short)', f'refs/heads/{BRANCH}', 'refs/tags') == ''
  assert len(git('worktree', 'list').splitlines()) == 1


@pytest.mark.usefixtures('repo')
def test_it_refuses_a_second_archive_a_dirty_tree_and_another_branch():
  archive()
  with pytest.raises(SystemExit, match='already archived'):
    archive()
  write('new.txt')
  with pytest.raises(SystemExit, match='Commit or remove'):
    archive()
  Path('new.txt').unlink()
  git('switch', '-q', 'main')
  with pytest.raises(SystemExit, match='governance/agent-build'):
    archive()
