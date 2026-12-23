"""GOV-001, GOV-002, GOV-004, GOV-006, GOV-007, SCOPE-001, SCOPE-002: the hooks, against
temporary repos."""

import json
import os
import re
import subprocess
from pathlib import Path

import pytest

PROJECT = Path(__file__).parent.parent.parent
HOOKS = Path(os.environ.get('HOOKS_DIR', '.claude/hooks'))
HOOKS = HOOKS if HOOKS.is_absolute() else PROJECT / HOOKS
GITHOOKS = Path(os.environ.get('GITHOOKS_DIR', '.githooks'))
GITHOOKS = GITHOOKS if GITHOOKS.is_absolute() else PROJECT / GITHOOKS
PLAN = (
  "---\nid: '0001'\nrules: [SCOPE-002]\nscope_paths:\n  - app/**\n  - scripts/**\n---\n\n# Plan\n"
)
ZERO = '0' * 40
GIT_ENV = {
  'GIT_CONFIG_GLOBAL': os.devnull,
  'GIT_CONFIG_NOSYSTEM': '1',
  'GIT_AUTHOR_NAME': 't',
  'GIT_AUTHOR_EMAIL': 't@example.com',
  'GIT_COMMITTER_NAME': 't',
  'GIT_COMMITTER_EMAIL': 't@example.com',
}


class Repo:
  def __init__(self, path):
    self.path = path

  def run(self, *cmd, stdin=None, env=None):
    # A session started by the build-telemetry launcher must not leak its marker in.
    inherited = {k: v for k, v in os.environ.items() if k != 'BUILD_TELEMETRY_RUN'}
    env = {**inherited, **GIT_ENV, 'CLAUDE_PROJECT_DIR': str(self.path), **(env or {})}
    return subprocess.run(  # noqa: S603 - fixed test commands, run inside a temporary repo
      [str(c) for c in cmd],
      cwd=self.path,
      input=stdin,
      text=True,
      capture_output=True,
      check=False,
      env=env,
    )

  def git(self, *args):
    result = self.run('git', *args)
    assert result.returncode == 0, result.stderr
    return result.stdout.strip()

  def write(self, relative, text='x\n'):
    path = self.path / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)

  def commit(self, message='m'):
    self.git('add', '-A')
    self.git('commit', '-q', '--allow-empty', '-m', message)

  def sha(self):
    return self.git('rev-parse', 'HEAD:governance')

  def gate(self, event, session='s', env=None, **fields):
    payload = {'hook_event_name': event, 'session_id': session, **fields}
    return self.run(HOOKS / 'governance_gate.sh', stdin=json.dumps(payload), env=env)

  def edit(self, path, **tool_input):
    return self.gate('PreToolUse', tool_input={'file_path': str(path), **tool_input})

  def guard(self, command, mode=None):
    payload = {'tool_input': {'command': command}} | ({'permission_mode': mode} if mode else {})
    return self.run(HOOKS / 'branch_guard.sh', stdin=json.dumps(payload))

  def commit_msg(self, message):
    file = self.path.parent / 'COMMIT_EDITMSG'
    file.write_text(message)
    return self.run(GITHOOKS / 'commit-msg', file)


def denied(result):
  if not result.stdout:
    return False
  return json.loads(result.stdout)['hookSpecificOutput']['permissionDecision'] == 'deny'


def blocked(result):
  return result.stdout.startswith('{') and json.loads(result.stdout)['decision'] == 'block'


@pytest.fixture
def repo(tmp_path):
  repo = Repo(tmp_path / 'repo')
  repo.path.mkdir()
  repo.git('init', '-q', '-b', 'main')
  repo.write('.gitignore', '.venv\n.claude/.session_governance/\n')
  repo.write('governance/rules.yaml', 'rules: []\n')
  (repo.path / '.venv').symlink_to(PROJECT / '.venv')
  repo.commit()
  return repo


def add_plan(repo, name='0001-a.md', text=PLAN):
  repo.write(f'docs/execution-plans/plan/active/{name}', text)


# --- SessionStart and UserPromptSubmit -------------------------------------------------


def test_session_start_reports_hash_session_and_plan(repo):
  add_plan(repo)
  result = repo.gate('SessionStart', session='abc', source='startup')
  assert result.returncode == 0
  assert repo.sha() in result.stdout
  assert '0001-a.md' in result.stdout
  assert 'abc' in result.stdout


DESIGN = 'Run the design session in docs/bootstrap-implementation/agent_governance.md.'
MARKER = {'BUILD_TELEMETRY_RUN': 'run-1'}
# Plan 202612230851TW, decision 1: the old cases test the live gate and the new ones the
# proposal, until the apply commit. The commit after it deletes the old cases.
NEW_GATE = 'agent-builder' in (HOOKS / 'governance_gate.sh').read_text()
old_gate = pytest.mark.skipif(NEW_GATE, reason='the gate under test is the new one')
new_gate = pytest.mark.skipif(not NEW_GATE, reason='the gate under test has no agent-builder')
BUILD_BRANCH = 'governance/agent-build-csv-report' if NEW_GATE else 'governance/agent-purpose'


def _build_branch(repo):
  repo.git('switch', '-q', '-c', BUILD_BRANCH)


def _a00_plan(repo):
  add_plan(repo, 'A00-agent-purpose.md')


def _main(repo):
  pass


def _branch(name):
  return lambda repo: repo.git('switch', '-q', '-c', name)


def _deployment_plan(repo):
  add_plan(repo, '202612061123TM-agent-deployment.md')


@new_gate
@pytest.mark.parametrize(
  ('setup', 'prompt', 'kind'),
  [
    (_main, '/agent-builder design', 'design'),
    (_main, '/AGENT-BUILDER DESIGN', 'design'),
    (_main, '@docs/notes.md /agent-builder design', 'design'),
    (_main, '/agent-builder design docs/purpose-inputs.md', 'design'),
    (_build_branch, 'Carry on.', 'build'),
  ],
  ids=['design command', 'in capitals', 'after a file prefix', 'with inputs', 'build branch'],
)
def test_agent_builder_sessions_need_the_launcher(repo, setup, prompt, kind):
  setup(repo)
  result = repo.gate('UserPromptSubmit', prompt=prompt)
  assert blocked(result)
  assert f'scripts/build_session.sh {kind}' in json.loads(result.stdout)['reason']
  assert not blocked(repo.gate('UserPromptSubmit', prompt=prompt, env=MARKER))


@new_gate
@pytest.mark.parametrize(
  'setup',
  [
    _main,
    _branch('governance/agent-purpose'),
    _branch('governance/agent-deployment'),
    _branch('governance/agent-builder-skill'),
    _deployment_plan,
  ],
  ids=['main', 'agent-purpose', 'agent-deployment', 'agent-builder-skill', 'deployment plan'],
)
@pytest.mark.parametrize('prompt', ['Build plan 0001.', 'Summarise agent_governance.md.', DESIGN])
def test_other_sessions_need_no_launcher_now(repo, setup, prompt):
  setup(repo)
  assert not blocked(repo.gate('UserPromptSubmit', prompt=prompt))


@old_gate
@pytest.mark.parametrize(
  ('setup', 'prompt', 'kind'),
  [
    (_build_branch, 'Build plan A00.', 'build'),
    (_a00_plan, 'Build plan A00.', 'build'),
    (_main, DESIGN, 'design'),
    (_main, f'{DESIGN.upper()} The purpose inputs are in notes.md.', 'design'),
    (_build_branch, DESIGN, 'design'),
  ],
  ids=['build branch', 'A00 plan', 'design phrase', 'design phrase in capitals', 'resumed design'],
)
def test_design_and_build_sessions_need_the_launcher(repo, setup, prompt, kind):
  setup(repo)
  result = repo.gate('UserPromptSubmit', prompt=prompt)
  assert blocked(result)
  assert f'scripts/build_session.sh {kind}' in json.loads(result.stdout)['reason']
  assert not blocked(repo.gate('UserPromptSubmit', prompt=prompt, env=MARKER))


@old_gate
@pytest.mark.parametrize('branch', ['main', 'governance/build-telemetry'])
@pytest.mark.parametrize('prompt', ['Build plan 0001.', 'Summarise agent_governance.md.'])
def test_other_sessions_need_no_launcher(repo, branch, prompt):
  if branch != 'main':
    repo.git('switch', '-q', '-c', branch)
  add_plan(repo)
  assert not blocked(repo.gate('UserPromptSubmit', prompt=prompt))


def test_session_start_reports_the_build_run(repo):
  assert 'Build telemetry' not in repo.gate('SessionStart', source='startup').stdout
  _build_branch(repo)
  assert 'Build telemetry is off' in repo.gate('SessionStart', source='startup').stdout
  started = repo.gate('SessionStart', source='startup', env=MARKER)
  assert 'Build telemetry run: run-1.' in started.stdout


def test_session_start_warns_when_git_hooks_are_off(repo):
  assert 'git hooks are off' in repo.gate('SessionStart', source='startup').stdout


def test_prompt_allowed_when_clean_and_restates_hash_and_plan(repo):
  add_plan(repo)
  result = repo.gate('UserPromptSubmit')
  assert not blocked(result)
  assert repo.sha() in result.stdout
  assert '0001-a.md' in result.stdout


def _change_governance(repo):
  repo.write('governance/rules.yaml', 'rules: [changed]\n')
  repo.commit()


def test_prompt_blocked_after_hash_change_until_clear(repo):
  repo.gate('SessionStart', source='startup')
  _change_governance(repo)
  result = repo.gate('UserPromptSubmit')
  assert blocked(result)
  assert 'GOV-006' in result.stdout
  repo.gate('SessionStart', source='clear')
  assert not blocked(repo.gate('UserPromptSubmit'))


def test_new_session_gets_the_new_hash(repo):
  repo.gate('SessionStart', source='startup')
  _change_governance(repo)
  assert blocked(repo.gate('UserPromptSubmit'))
  assert not blocked(repo.gate('UserPromptSubmit', session='other'))


@pytest.mark.parametrize('source', ['resume', 'compact'])
def test_resumed_session_keeps_the_old_pin(repo, source):
  repo.gate('SessionStart', source='startup')
  _change_governance(repo)
  assert 'GOV-006' in repo.gate('SessionStart', source=source).stdout
  assert blocked(repo.gate('UserPromptSubmit'))


def _dirty(repo):
  repo.write('governance/rules.yaml', 'rules: [dirty]\n')


def _untracked(repo):
  repo.write('governance/new.yaml', 'a: 1\n')


def _missing(repo):
  (repo.path / 'governance/rules.yaml').unlink()


@pytest.mark.parametrize('spoil', [_dirty, _untracked, _missing])
def test_prompt_blocked_and_session_start_fails_when_spoiled(repo, spoil):
  spoil(repo)
  assert blocked(repo.gate('UserPromptSubmit'))
  assert repo.gate('SessionStart', source='startup').returncode == 2


def test_prompt_blocked_when_governance_never_committed(tmp_path):
  repo = Repo(tmp_path / 'fresh')
  repo.path.mkdir()
  repo.git('init', '-q', '-b', 'main')
  repo.write('governance/rules.yaml', 'rules: []\n')
  (repo.path / '.venv').symlink_to(PROJECT / '.venv')
  result = repo.gate('UserPromptSubmit')
  assert blocked(result)
  assert 'not committed' in result.stdout


# --- PreToolUse: plans and scope -------------------------------------------------------


@pytest.mark.parametrize(('plans', 'is_denied'), [(0, True), (1, False), (2, True)])
def test_edit_needs_exactly_one_plan(repo, plans, is_denied):
  for number in range(plans):
    add_plan(repo, f'000{number}-a.md')
  assert denied(repo.edit(repo.path / 'app/x.py')) is is_denied


def test_plan_files_are_editable_with_no_plan(repo):
  assert not denied(repo.edit(repo.path / 'docs/execution-plans/plan/active/0002-new.md'))


@pytest.mark.parametrize('path', ['app/deep/x.py', 'scripts/x.sh'])
def test_scope_inside_allowed(repo, path):
  add_plan(repo)
  assert not denied(repo.edit(repo.path / path))


def test_scope_outside_denied(repo):
  add_plan(repo)
  result = repo.edit(repo.path / 'README.md')
  assert denied(result)
  assert 'SCOPE-002' in result.stdout


def test_scope_outside_the_repo_denied(repo):
  add_plan(repo)
  assert denied(repo.edit('/etc/app/x.py'))


def test_scope_missing_front_matter_denied(repo):
  add_plan(repo, text='# No front matter\n')
  result = repo.edit(repo.path / 'app/x.py')
  assert denied(result)
  assert 'no YAML front matter' in result.stdout


def test_scope_path_cannot_borrow_the_plan_exemption(repo):
  assert denied(repo.edit(f'{repo.path}/docs/execution-plans/../../x'))
  add_plan(repo)
  assert denied(repo.edit(f'{repo.path}/docs/execution-plans/../../x'))


# --- PreToolUse: only the owner accepts an intent or spec ------------------------------

INTENT = 'docs/execution-plans/intent/0002-x.md'
DRAFT = '# Intent\n\nStatus: draft\nAccepted by: <owner>, <YYYY-MM-DD>\n\n## Problem\n\nx\n'
ACCEPTED = '# Intent\n\nStatus: accepted\nAccepted by: Owner, 2026-11-25\n\n## Problem\n\nx\n'
ACCEPTANCE_LINES = ['Status: accepted', 'Accepted by: Owner, 2026-11-25']


@pytest.mark.parametrize('line', ACCEPTANCE_LINES)
def test_an_edit_adding_an_acceptance_line_is_denied(repo, line):
  repo.write(INTENT, DRAFT)
  result = repo.edit(repo.path / INTENT, old_string='Status: draft', new_string=line)
  assert denied(result)
  assert 'only the owner' in result.stdout


@pytest.mark.parametrize('line', ACCEPTANCE_LINES)
def test_a_write_adding_an_acceptance_line_is_denied(repo, line):
  repo.write(INTENT, DRAFT)
  assert denied(repo.edit(repo.path / INTENT, content=f'{DRAFT}{line}\n'))


@pytest.mark.parametrize('folder', ['intent', 'spec'])
def test_a_new_accepted_intent_or_spec_is_denied(repo, folder):
  assert denied(repo.edit(repo.path / f'docs/execution-plans/{folder}/0002-x.md', content=ACCEPTED))


def test_an_edit_elsewhere_in_an_accepted_file_is_allowed(repo):
  repo.write(INTENT, ACCEPTED)
  assert not denied(repo.edit(repo.path / INTENT, old_string='x', new_string='y'))


def test_a_write_keeping_an_accepted_header_is_allowed(repo):
  repo.write(INTENT, ACCEPTED)
  assert not denied(repo.edit(repo.path / INTENT, content=f'{ACCEPTED}more\n'))


def test_setting_draft_is_allowed(repo):
  repo.write(INTENT, ACCEPTED)
  edit = {'old_string': 'Status: accepted', 'new_string': 'Status: draft'}
  assert not denied(repo.edit(repo.path / INTENT, **edit))


def test_plans_are_not_checked_for_acceptance_lines(repo):
  plan = repo.path / 'docs/execution-plans/plan/active/0002-x.md'
  assert not denied(repo.edit(plan, content='Status: accepted\n'))


# --- Branch guard ----------------------------------------------------------------------


@pytest.mark.parametrize(
  'command',
  [
    'git commit -m x',
    'git -C . commit -m x',
    'git -c user.name=x commit -m x',
    'git status && git commit -m x',
    'git commit --amend',
  ],
)
def test_guard_denies_commit_on_main(repo, command):
  assert denied(repo.guard(command))


@pytest.mark.parametrize('command', ['git status', 'git stash push'])
def test_guard_allows_other_commands_on_main(repo, command):
  assert not denied(repo.guard(command))


@pytest.mark.parametrize(
  'command',
  ['git commit -m x', 'git commit --amend', 'git commit -m "explain -n"', "git commit -m '-n'"],
)
def test_guard_allows_commits_on_another_branch(repo, command):
  repo.git('switch', '-q', '-c', 'work')
  assert not denied(repo.guard(command))


@pytest.mark.parametrize(
  'command',
  [
    'git push',
    'git push origin main',
    'git -C . push',
    'git -c push.default=current push',
    'git status; git push',
    'git commit --no-verify -m x',
    'git commit -n -m x',
    'git commit -nm x',
    'git -C . commit -n -m x',
    'git config core.hooksPath /dev/null',
    'git config --local core.hooksPath x',
    'git config --unset core.hooksPath',
    'git -C . config core.hooksPath x',
    'git -c core.hooksPath=/dev/null commit -m x',
    'git -c CORE.HOOKSPATH=x status',
  ],
)
def test_guard_denies_on_any_branch(repo, command):
  repo.git('switch', '-q', '-c', 'work')
  assert denied(repo.guard(command))


@pytest.mark.parametrize(
  'command',
  [
    'git config core.hooksPath',
    'git config --get core.hooksPath',
    'git log --grep "git push"',
    'echo "git push"',
  ],
)
def test_guard_allows_lookalikes(repo, command):
  repo.git('switch', '-q', '-c', 'work')
  assert not denied(repo.guard(command))


PAID = [
  '.venv/bin/pytest -q -m integration tests/integration/test_end_to_end.py',
  '.venv/bin/python -m scripts.local_session --real --help',
  'cd app && adk run .',
  'adk web',
  '.venv/bin/python -m scripts.eval_pass_rate',
  '.venv/bin/python scripts/agent_evals.py run no-push',
  'python scripts/agent_evals.py run',
  '.venv/bin/python scripts/ci_triage.py run 12345',
  'claude -p "say hi"',
  'claude --model claude-haiku-5-5 --print --max-turns 3 hi',
  'cd evals && claude -p',
  'scripts/build_session.sh build',
  './scripts/build_session.sh design run-1 --model x',
]


@pytest.mark.parametrize('mode', ['auto', 'bypassPermissions', 'dontAsk', 'acceptEdits', None])
@pytest.mark.parametrize('command', PAID)
def test_guard_denies_paid_commands_outside_manual_mode(repo, command, mode):
  assert denied(repo.guard(command, mode))


@pytest.mark.parametrize('command', PAID)
def test_guard_leaves_paid_commands_to_the_ask_rules_in_manual_mode(repo, command):
  assert not denied(repo.guard(command, 'default'))


@pytest.mark.parametrize(
  'command',
  [
    '.venv/bin/pytest -q',
    "git commit -m 'run eval_pass_rate later'",
    'ls adk',
    'grep agent_evals_floor governance/thresholds.yaml',
    '.venv/bin/pytest -q tests/governance/test_agent_evals.py',
    '.venv/bin/python scripts/ci_triage.py check 12345',
    'git add scripts/agent_evals.py scripts/ci_triage.py',
    'ls -p .claude',
    'claude --help',
    'git add scripts/build_session.sh',
    '.venv/bin/pytest -q tests/governance/test_build_session.py',
  ],
)
def test_guard_allows_unpaid_commands_in_auto_mode(repo, command):
  repo.git('switch', '-q', '-c', 'work')
  assert not denied(repo.guard(command, 'auto'))


# --- commit-msg, check_trailers and pre-push -------------------------------------------


def trailers(repo, plan='0001'):
  return f'm\n\nGovernance: {repo.sha()}\nPlan: {plan}\n'


def test_commit_msg_accepts_valid_trailers(repo):
  add_plan(repo)
  result = repo.commit_msg(trailers(repo))
  assert result.returncode == 0, result.stderr


def test_commit_msg_accepts_a_phase_trailer(repo):
  add_plan(repo)
  result = repo.commit_msg(f'{trailers(repo)}Phase: slice-csv_reader\n')
  assert result.returncode == 0, result.stderr


def test_commit_msg_accepts_a_plan_in_completed(repo):
  repo.write('docs/execution-plans/plan/completed/0001-a.md', PLAN)
  assert repo.commit_msg(trailers(repo)).returncode == 0


@pytest.mark.parametrize(
  ('make_message', 'expected'),
  [
    (lambda _: 'm\n', 'Governance'),
    (lambda _: f'm\n\nPlan: 0001\nGovernance: {ZERO}\n', 'Governance'),
    (lambda r: f'm\n\nGovernance: {r.sha()}\n', 'Plan'),
    (lambda r: trailers(r, '9999'), 'Plan'),
    (lambda r: trailers(r, '../0001'), 'Plan'),
    (lambda r: f'm\n\nPlan: 0001\nGovernance: {ZERO}\nGovernance: {r.sha()}\n', 'Governance'),
  ],
)
def test_commit_msg_rejects_bad_trailers(repo, make_message, expected):
  add_plan(repo)
  result = repo.commit_msg(make_message(repo))
  assert result.returncode != 0
  assert expected in result.stderr


def test_commit_msg_ignores_a_plan_outside_active_and_completed(repo):
  repo.write('docs/execution-plans/plan/abandoned/0001-a.md', PLAN)
  assert repo.commit_msg(trailers(repo)).returncode != 0


@pytest.mark.parametrize('folder', ['intent', 'spec'])
def test_commit_msg_accepts_an_intent_or_spec_before_its_plan(repo, folder):
  repo.write(f'docs/execution-plans/{folder}/0002-x.md', DRAFT)
  result = repo.commit_msg(trailers(repo, '0002'))
  assert result.returncode == 0, result.stderr


def test_commit_msg_ignores_an_id_found_only_in_other_folders(repo):
  repo.write('docs/execution-plans/templates/0002-x.md', DRAFT)
  result = repo.commit_msg(trailers(repo, '0002'))
  assert result.returncode != 0
  assert 'intent/ or spec/' in result.stderr


def test_commit_msg_allows_the_root_commit(tmp_path):
  repo = Repo(tmp_path / 'fresh')
  repo.path.mkdir()
  repo.git('init', '-q', '-b', 'main')
  assert repo.commit_msg('first\n').returncode == 0


def test_commit_msg_on_the_commit_that_first_adds_governance(tmp_path):
  repo = Repo(tmp_path / 'fresh')
  repo.path.mkdir()
  repo.git('init', '-q', '-b', 'main')
  repo.write('docs/execution-plans/plan/active/0001-a.md', PLAN)
  repo.commit()
  repo.write('governance/rules.yaml', 'rules: []\n')
  assert repo.commit_msg('m\n\nPlan: 0001\n').returncode == 0
  assert repo.commit_msg('m\n').returncode != 0


def test_commit_changing_governance_records_its_parents_hash(repo):
  add_plan(repo)
  old = repo.sha()
  repo.write('governance/rules.yaml', 'rules: [next]\n')
  repo.git('add', '-A')
  assert repo.commit_msg(f'm\n\nGovernance: {old}\nPlan: 0001\n').returncode == 0


def test_check_trailers_compares_each_commit_with_its_parent(repo):
  add_plan(repo)
  repo.commit(trailers(repo))
  start = repo.git('rev-parse', 'HEAD')
  old = repo.sha()
  repo.write('governance/rules.yaml', 'rules: [next]\n')
  repo.commit(f'changes governance\n\nGovernance: {old}\nPlan: 0001\n')
  repo.commit(trailers(repo))
  result = repo.run(GITHOOKS / 'check_trailers.sh', f'{start}..HEAD')
  assert result.returncode == 0, result.stderr
  repo.commit('no trailers')
  assert repo.run(GITHOOKS / 'check_trailers.sh', f'{start}..HEAD').returncode != 0


def _push(repo, local, remote, remote_ref='refs/b'):
  stdin = f'refs/a {local} {remote_ref} {remote}\n'
  return repo.run(GITHOOKS / 'pre-push', 'origin', 'url', stdin=stdin)


def test_pre_push_checks_an_existing_remote_branch(repo):
  add_plan(repo)
  repo.commit(trailers(repo))
  remote = repo.git('rev-parse', 'HEAD')
  repo.commit(trailers(repo))
  assert _push(repo, repo.git('rev-parse', 'HEAD'), remote).returncode == 0
  repo.commit('no trailers')
  assert _push(repo, repo.git('rev-parse', 'HEAD'), remote).returncode != 0


def test_pre_push_checks_a_new_remote_branch(repo):
  add_plan(repo)
  repo.commit('no trailers')
  result = _push(repo, repo.git('rev-parse', 'HEAD'), ZERO)
  assert result.returncode != 0
  assert 'Governance' in result.stderr


def test_pre_push_skips_a_branch_deletion(repo):
  assert _push(repo, ZERO, repo.git('rev-parse', 'HEAD')).returncode == 0


# --- GOV-007: check_branch, through commit-msg, pre-push and its CI mode ---------------

# Every path AGENTS.md lists as protected, which check_branch.sh's list must cover.
_section = (PROJECT / 'AGENTS.md').read_text().split('## Protected paths')[1].split('\n## ')[0]
PROTECTED = [
  path
  for line in _section.splitlines()
  if line.startswith('- ')
  for path in re.findall(r'`([^`]+)`', line)
]


def on_branch(repo, name, plan='0001'):
  """A branch `name` off main holding one commit for `plan`."""
  add_plan(repo, f'{plan}-a.md')
  repo.git('switch', '-q', '-c', name)
  repo.commit(trailers(repo, plan))


@pytest.mark.parametrize(
  ('name', 'ok'),
  [
    ('feature/x', True),
    ('governance/branch-names', True),
    ('chore/bump-2', True),
    ('docs/a1', True),
    ('fix/x', True),
    ('feature/X', False),
    ('feat/x', False),
    ('feature/a--b', False),
    ('feature/a-', False),
    ('feature/a/b', False),
    ('thomasmarkwilkinson/tmw-17', False),
    ('bad_name', False),
  ],
)
def test_commit_msg_checks_the_branch_name(repo, name, ok):
  on_branch(repo, name)
  result = repo.commit_msg(trailers(repo))
  assert (result.returncode == 0) == ok, result.stderr
  if not ok:
    assert 'GOV-007' in result.stderr and name in result.stderr


def test_commit_msg_skips_a_detached_head(repo):
  add_plan(repo)
  repo.git('switch', '-q', '--detach')
  assert repo.commit_msg(trailers(repo)).returncode == 0


def test_commit_msg_reports_trailers_and_branch_together(repo):
  repo.git('switch', '-q', '-c', 'bad_name')
  repo.commit()
  result = repo.commit_msg('m\n')
  assert result.returncode != 0
  assert 'Plan' in result.stderr and 'GOV-007' in result.stderr


def test_commit_msg_allows_any_plan_on_a_new_branch(repo):
  add_plan(repo, '0002-b.md')
  repo.git('switch', '-q', '-c', 'feature/x')
  assert repo.commit_msg(trailers(repo, '0002')).returncode == 0


def test_commit_msg_refuses_a_second_plan_on_a_branch(repo):
  on_branch(repo, 'feature/x')
  assert repo.commit_msg(trailers(repo)).returncode == 0
  add_plan(repo, '0002-b.md')
  result = repo.commit_msg(trailers(repo, '0002'))
  assert result.returncode != 0
  assert "'0001'" in result.stderr and 'git fetch' in result.stderr


def test_commit_msg_ignores_plans_merged_from_main(repo):
  on_branch(repo, 'feature/x')
  repo.git('switch', '-q', 'main')
  add_plan(repo, '0002-b.md')
  repo.commit(trailers(repo, '0002'))
  repo.git('switch', '-q', 'feature/x')
  repo.git('merge', '-q', '--no-ff', 'main', '-m', trailers(repo))
  result = repo.commit_msg(trailers(repo))
  assert result.returncode == 0, result.stderr


@pytest.mark.parametrize(
  ('remote_ref', 'ok'),
  [
    ('refs/heads/feature/x', True),
    ('refs/heads/main', True),
    ('refs/tags/v1', True),
    ('refs/heads/bad_name', False),
  ],
)
def test_pre_push_checks_the_remote_branch_name(repo, remote_ref, ok):
  add_plan(repo)
  repo.commit(trailers(repo))
  result = _push(repo, repo.git('rev-parse', 'HEAD'), ZERO, remote_ref)
  assert (result.returncode == 0) == ok, result.stderr


def test_pre_push_skips_a_badly_named_branch_deletion(repo):
  assert _push(repo, ZERO, repo.git('rev-parse', 'HEAD'), 'refs/heads/bad_name').returncode == 0


def _pr(repo, name, base):
  return repo.run(GITHOOKS / 'check_branch.sh', '--pr', name, f'{base}..HEAD')


def test_pr_accepts_one_plan_on_a_well_named_branch(repo):
  base = repo.git('rev-parse', 'HEAD')
  on_branch(repo, 'feature/x')
  repo.write('app/x.py')
  repo.commit(trailers(repo))
  result = _pr(repo, 'feature/x', base)
  assert result.returncode == 0, result.stderr


def test_pr_refuses_a_bad_name(repo):
  base = repo.git('rev-parse', 'HEAD')
  on_branch(repo, 'bad_name')
  assert 'bad_name' in _pr(repo, 'bad_name', base).stderr


def test_pr_refuses_two_plans(repo):
  base = repo.git('rev-parse', 'HEAD')
  on_branch(repo, 'feature/x')
  add_plan(repo, '0002-b.md')
  repo.commit(trailers(repo, '0002'))
  result = _pr(repo, 'feature/x', base)
  assert result.returncode != 0
  assert 'more than one plan' in result.stderr


def test_pr_refuses_a_governance_branch_with_no_protected_change(repo):
  base = repo.git('rev-parse', 'HEAD')
  on_branch(repo, 'governance/x')
  result = _pr(repo, 'governance/x', base)
  assert result.returncode != 0
  assert 'changes none' in result.stderr


@pytest.mark.parametrize('path', PROTECTED)
def test_pr_needs_a_governance_branch_for_each_protected_path(repo, path):
  base = repo.git('rev-parse', 'HEAD')
  on_branch(repo, 'feature/x')
  repo.write(f'{path}x' if path.endswith('/') else path)
  # -f: a user's global git ignore may list .claude/settings.local.json.
  repo.git('add', '-f', '-A')
  repo.commit(trailers(repo))
  assert _pr(repo, 'feature/x', base).returncode != 0
  repo.git('branch', '-q', '-m', 'governance/x')
  result = _pr(repo, 'governance/x', base)
  assert result.returncode == 0, result.stderr
