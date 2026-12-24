"""The governance check: its comparisons, check kinds, severity table, evidence and history,
against in-memory data, temporary files and temporary git repos. No network."""

import copy
import json
import os
import subprocess
from pathlib import Path
from typing import Any

import pytest
import yaml

from scripts import check_governance as cg

PROJECT = Path(__file__).parent.parent.parent
DOC = (PROJECT / cg.DOC).read_text()
GIT_ENV = {
  'GIT_CONFIG_GLOBAL': os.devnull,
  'GIT_CONFIG_NOSYSTEM': '1',
  'GIT_AUTHOR_NAME': 't',
  'GIT_AUTHOR_EMAIL': 't@example.com',
  'GIT_COMMITTER_NAME': 't',
  'GIT_COMMITTER_EMAIL': 't@example.com',
}
RULE: dict[str, Any] = {
  'id': 'R-1',
  'applies_to': ['build', 'runtime'],
  'rule': 'Do the thing',
  'because': 'b',
  'tier': 'deny',
  'kind': 'safety',
  'controls': [
    {'type': 'D', 'at': 'session', 'by': 'hook', 'status': 'active'},
    {'type': 'ND', 'at': 'session', 'by': 'instruction', 'status': 'active'},
    {'type': 'D', 'at': 'ci', 'by': 'later', 'status': 'planned'},
  ],
}
SETTINGS: dict[str, Any] = {
  'permissions': {
    'deny': ['Edit(/governance/**)', 'Edit(/AGENTS.md)', 'Bash(git push:*)'],
    'ask': ['Bash(*adk run*)'],
    'disableBypassPermissionsMode': 'disable',
  },
  'sandbox': {
    'enabled': True,
    'failIfUnavailable': True,
    'allowUnsandboxedCommands': False,
    'filesystem': {'denyWrite': ['./governance', './AGENTS.md']},
  },
  'hooks': {
    'SessionStart': [{'hooks': [{'command': '"$CLAUDE_PROJECT_DIR"/.claude/hooks/gate.sh'}]}],
    'PreToolUse': [
      {'matcher': 'Bash', 'hooks': [{'command': '"$CLAUDE_PROJECT_DIR"/.claude/hooks/guard.sh'}]}
    ],
  },
  'env': {'SECRET': 'never quoted'},
}
AGENTS = (
  '# A\n\n## Protected paths\n\nIntro `not/a/path`.\n\n'
  '- `governance/`, all of it\n- `AGENTS.md`\n\n## Git\n'
)
WORKFLOW: dict[str, Any] = {
  'jobs': {
    'checks': {
      'continue-on-error': True,
      'steps': [{'uses': 'actions/checkout@v7'}, {'name': 'Lint', 'run': 'ruff'}],
    },
    'scan': {'steps': [{'name': 'Scan', 'run': 'gitleaks'}]},
  }
}


class Repo:
  def __init__(self, path):
    self.path = path
    path.mkdir(parents=True, exist_ok=True)
    self.git('init', '-q', '-b', 'main')

  def git(self, *args):
    return subprocess.run(  # noqa: S603 - fixed test commands, run inside a temporary repo
      ['git', *args],  # noqa: S607 - git from PATH
      cwd=self.path,
      env={**os.environ, **GIT_ENV},
      capture_output=True,
      text=True,
      check=True,
    ).stdout.strip()

  def write(self, path, content):
    (self.path / path).parent.mkdir(parents=True, exist_ok=True)
    (self.path / path).write_text(content)

  def commit(self, message, **files):
    for path, content in files.items():
      self.write(path.replace('__', '/'), content)
    self.git('add', '-A')
    self.git('commit', '-q', '--allow-empty', '-m', message)
    return self.git('rev-parse', 'HEAD')


def _tree(tmp_path, settings=SETTINGS, **files):
  (tmp_path / '.claude').mkdir(exist_ok=True)
  (tmp_path / cg.SETTINGS).write_text(json.dumps(settings))
  for path, content in files.items():
    (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
    (tmp_path / path).write_text(content)
  return cg.Tree(tmp_path)


def _messages(findings):
  return [f.message for f in findings]


# Weakening against the baseline (requirement 8), each one way round.


def _changed(**changes):
  rule = copy.deepcopy(RULE)
  for key, value in changes.items():
    rule[key] = value
  return rule


@pytest.mark.parametrize(
  ('after', 'expected'),
  [
    ([], 'the rule was removed since b'),
    ([_changed(tier='confirm')], 'tier lowered from deny to confirm since b'),
    ([_changed(applies_to=['build'])], 'applies_to no longer covers runtime since b'),
    ([_changed(kind='capability')], 'kind moved from safety to capability since b'),
    ([_changed(controls=RULE['controls'][1:])], 'the control was removed since b'),
    (
      [_changed(controls=[{**RULE['controls'][0], 'type': 'H'}, *RULE['controls'][1:]])],
      'type weakened from D to H since b',
    ),
    (
      [_changed(controls=[{**RULE['controls'][0], 'status': 'planned'}, *RULE['controls'][1:]])],
      'moved from active to planned since b',
    ),
  ],
)
def test_rule_weakenings_are_found(after, expected):
  found = cg.weaken_rules([RULE], after, 'b')
  assert _messages(found) == [expected]
  assert found[0].rule_at == RULE
  assert found[0].path == cg.RULES


def test_rule_tightenings_are_not_weakenings():
  stronger = _changed(
    applies_to=['build', 'runtime', 'ci'],
    controls=[*RULE['controls'][:2], {**RULE['controls'][2], 'status': 'active'}],
  )
  assert cg.weaken_rules([_changed(tier='confirm')], [stronger], 'b') == []
  assert cg.weaken_rules([RULE], [RULE, {**RULE, 'id': 'R-2'}], 'b') == []


def test_threshold_relaxations_are_found_in_both_directions():
  before = {
    'session_token_budget': 100,
    'retention_days': 90,
    'eval_runs': 5,
    'severity_gate': {'critical': 'block', 'high': 'acknowledge'},
  }
  after = {
    'session_token_budget': 200,
    'retention_days': 30,
    'severity_gate': {'critical': 'acknowledge', 'high': 'acknowledge'},
  }
  assert _messages(cg.weaken_thresholds(before, after, 'b')) == [
    'session_token_budget relaxed from 100 to 200 since b',
    'retention_days relaxed from 90 to 30 since b',
    'eval_runs was removed since b',
    'severity_gate.critical relaxed from block to acknowledge since b',
  ]
  assert cg.weaken_thresholds(after, {**before, 'eval_runs': 5}, 'b') == []


def test_every_real_threshold_has_a_direction():
  thresholds = yaml.safe_load((PROJECT / 'governance/thresholds.yaml').read_text())
  assert set(thresholds) - {'severity_gate'} <= set(cg.RELAXES)
  assert set(thresholds['severity_gate'].values()) <= set(cg.LEVELS)


def test_an_added_allowlist_entry_is_a_weakening_and_a_removed_one_is_not():
  before = {'models': [{'id': 'a', 'use': ['planner']}], 'hosts': ['x']}
  after = {'models': [{'id': 'a', 'use': ['planner', 'coding']}, {'id': 'b'}], 'hosts': []}
  assert _messages(cg.weaken_allowlist(before, after, 'm.yaml', 'b')) == [
    'm.yaml: models[a].use: coding was added since b',
    'm.yaml: models[b].id: b was added since b',
  ]
  assert cg.weaken_allowlist(after, before, 'm.yaml', 'b') == [
    *cg.weaken_allowlist({}, {'hosts': ['x']}, 'm.yaml', 'b')
  ]


def test_tool_weakenings():
  before = {'tools': {'t': {'tier': 'confirm', 'paths': ['a']}, 'u': {'tier': 'free'}}}
  after = {
    'tools': {
      't': {'tier': 'confirm', 'paths': ['a', 'b']},
      'u': {'tier': 'free', 'targets': ['x']},
      'v': {'tier': 'free'},
      'w': {'tier': 'deny'},
    }
  }
  assert _messages(cg.weaken_tools(before, after, 'b')) == [
    'tool t gained paths b since b',
    'tool u gained targets x since b',
    'tool v was added at tier free since b',
  ]
  lowered = {'tools': {'t': {'tier': 'free', 'paths': ['a']}}}
  assert _messages(cg.weaken_tools(before, lowered, 'b')) == [
    'tool t tier lowered from confirm to free since b'
  ]


def _without(path, item=None):
  settings = copy.deepcopy(SETTINGS)
  *parents, last = path
  node = settings
  for key in parents:
    node = node[key]
  if item is None:
    node[last] = not node[last] if isinstance(node[last], bool) else 'off'
  else:
    node[last].remove(item)
  return settings


@pytest.mark.parametrize(
  ('after', 'fact'),
  [
    (
      _without(['permissions', 'deny'], 'Bash(git push:*)'),
      'permissions.deny has Bash(git push:*)',
    ),
    (_without(['permissions', 'ask'], 'Bash(*adk run*)'), 'permissions.ask has Bash(*adk run*)'),
    (
      _without(['sandbox', 'filesystem', 'denyWrite'], './AGENTS.md'),
      'sandbox denyWrite has ./AGENTS.md',
    ),
    (
      _without(['hooks', 'PreToolUse'], SETTINGS['hooks']['PreToolUse'][0]),
      'hook PreToolUse Bash → guard.sh',
    ),
    (_without(['sandbox', 'enabled']), 'sandbox.enabled is true'),
    (
      _without(['sandbox', 'allowUnsandboxedCommands']),
      'sandbox.allowUnsandboxedCommands is false',
    ),
    (
      _without(['permissions', 'disableBypassPermissionsMode']),
      'disableBypassPermissionsMode is disable',
    ),
  ],
)
def test_settings_weakenings_are_found(after, fact):
  assert _messages(cg.weaken_settings(SETTINGS, after, 'b')) == [
    f'.claude/settings.json: no longer true since b: {fact}'
  ]


def test_settings_additions_are_not_weakenings():
  stronger = copy.deepcopy(SETTINGS)
  stronger['permissions']['deny'].append('Edit(/x)')
  assert cg.weaken_settings(SETTINGS, stronger, 'b') == []
  assert cg.weaken_settings(_without(['sandbox', 'enabled']), SETTINGS, 'b') == []


def test_workflow_weakenings():
  after = copy.deepcopy(WORKFLOW)
  after['jobs']['checks']['steps'].pop()
  after['jobs']['scan']['continue-on-error'] = True
  after['jobs']['scan']['steps'][0]['continue-on-error'] = True
  assert _messages(cg.weaken_workflow(WORKFLOW, after, 'w.yml', 'b')) == [
    'w.yml: step Lint was removed since b',
    'w.yml: job scan gained continue-on-error since b',
    'w.yml: step Scan gained continue-on-error since b',
  ]
  # checks.yml names no steps: an unnamed step is matched by its uses or run text.
  assert 'step actions/checkout@v7' in cg._units(WORKFLOW)
  assert cg.weaken_workflow(after, WORKFLOW, 'w.yml', 'b') == []


# Comparison with project_governance.md (requirement 8).


def test_each_doc_block_is_found_in_the_real_doc():
  assert len(cg.doc_catalogue(DOC)) >= 20
  assert 'session_token_budget' in cg.doc_thresholds(DOC)
  settings = cg.doc_settings(DOC, 'app')
  assert 'Edit(/app/AGENTS.md)' in settings['permissions']['deny']
  assert 'Bash(*adk run*)' in settings['permissions']['ask']
  assert 'SessionStart (any) → governance_gate.sh' in cg._hooks(settings)
  assert 'PreToolUse Edit|Write|NotebookEdit → governance_gate.sh' in cg._hooks(settings)
  assert 'PreToolUse Bash → branch_guard.sh' in cg._hooks(settings)
  assert './app/CLAUDE.md' in cg._deny_write(settings)
  for path in (cg.GATE, cg.GUARD):
    assert cg.doc_script(DOC, path).startswith('#!/bin/bash')
  assert 'governance/' in cg.protected_paths((PROJECT / 'AGENTS.md').read_text())


def test_a_settings_entry_the_doc_lists_is_missing():
  doc = cg.doc_settings(DOC, 'app')
  installed = copy.deepcopy(doc)
  installed['permissions']['deny'].remove('Read(**/.env)')
  installed['permissions']['deny'].append('Edit(/extra)')
  assert _messages(cg.weaken_settings(doc, installed, cg.DOC, whole=True)) == [
    f'.claude/settings.json: no longer true since {cg.DOC}: permissions.deny has Read(**/.env)'
  ]


def test_reference_script_lines_skip_comments_and_ignore_additions():
  reference = '#!/bin/bash\n# why\nset -e\n\n  run_it "$x"\n'
  installed = '#!/bin/bash\n# reworded why\nset -e\nrun_it "$x"\nextra\n'
  assert cg.missing_lines(reference, installed) == []
  assert cg.missing_lines(reference, '# set -e\n') == ['set -e', 'run_it "$x"']


def test_a_threshold_relaxed_from_the_doc_is_found():
  relaxed = {**cg.doc_thresholds(DOC), 'session_token_budget': 10**9}
  assert len(cg.weaken_thresholds(cg.doc_thresholds(DOC), relaxed, cg.DOC)) == 1


# Check kinds (requirement 6), against temporary files.


def _misses(check, tree):
  return [message for message, _ in check.misses(tree)]


def test_exists_and_executable(tmp_path):
  tree = _tree(tmp_path, **{'hook.sh': 'x'})
  assert _misses(cg.exists('hook.sh'), tree) == []
  assert _misses(cg.exists('gone.sh'), tree) == ['gone.sh is missing']
  assert _misses(cg.executable('hook.sh'), tree) == ['hook.sh is missing or not executable']
  (tmp_path / 'hook.sh').chmod(0o755)
  assert _misses(cg.executable('hook.sh'), tree) == []


def test_hook_deny_ask_and_sandbox(tmp_path):
  tree = _tree(tmp_path)
  assert _misses(cg.hook('SessionStart', '', '.claude/hooks/gate.sh'), tree) == []
  assert _misses(cg.hook('PreToolUse', 'Bash', '.claude/hooks/guard.sh'), tree) == []
  assert _misses(cg.hook('PreToolUse', 'Edit', '.claude/hooks/guard.sh'), tree) == [
    'no hook registered: PreToolUse Edit → guard.sh'
  ]
  assert _misses(cg.deny('Bash(git push:*)'), tree) == []
  assert _misses(cg.deny('Read(**/.env)'), tree) == ['permissions.deny lacks Read(**/.env)']
  assert _misses(cg.ask('Bash(*adk run*)'), tree) == []
  assert _misses(cg.ask('Bash(*adk web*)'), tree) == ['permissions.ask lacks Bash(*adk web*)']
  assert _misses(cg.sandbox(), tree) == []


def test_sandbox_with_an_escape_fails(tmp_path):
  settings = copy.deepcopy(SETTINGS)
  settings['sandbox']['excludedCommands'] = ['docker']
  del settings['sandbox']['failIfUnavailable']
  assert _misses(cg.sandbox(), _tree(tmp_path, settings)) == [
    'sandbox.failIfUnavailable is true no longer holds',
    'sandbox.excludedCommands is empty no longer holds',
  ]


def test_workflow_step_and_text(tmp_path):
  tree = _tree(
    tmp_path, **{'.github/workflows/w.yml': yaml.safe_dump(WORKFLOW), 'AGENTS.md': AGENTS}
  )
  assert _misses(cg.workflow_step('w.yml', 'Scan'), tree) == []
  assert _misses(cg.workflow_step('w.yml', 'Audit'), tree) == ['w.yml has no step "Audit"']
  assert _misses(cg.workflow_step('gone.yml', 'Scan'), tree) == ['gone.yml has no step "Scan"']
  assert _misses(cg.text('AGENTS.md', '## Git'), tree) == []
  assert _misses(cg.text('AGENTS.md', 'Never push'), tree) == [
    'AGENTS.md no longer says "Never push"'
  ]


def test_protected_paths_need_a_deny_rule_and_a_sandbox_entry(tmp_path):
  tree = _tree(tmp_path, **{'AGENTS.md': AGENTS})
  assert cg.protected_paths(AGENTS) == ['governance/', 'AGENTS.md']
  assert _misses(cg.protected_deny(), tree) == []
  assert _misses(cg.protected_sandbox(), tree) == []
  settings = _without(['permissions', 'deny'], 'Edit(/governance/**)')
  settings['sandbox']['filesystem']['denyWrite'].remove('./AGENTS.md')
  tree = _tree(tmp_path, settings)
  assert _misses(cg.protected_deny(), tree) == ['permissions.deny lacks Edit(/governance/**)']
  assert _misses(cg.protected_sandbox(), tree) == ['sandbox denyWrite lacks ./AGENTS.md']


def test_hooks_path(tmp_path):
  repo = Repo(tmp_path / 'repo')
  tree = cg.Tree(repo.path)
  assert _misses(cg.hooks_path(), tree) == [
    'git config core.hooksPath is not .githooks in this clone'
  ]
  repo.git('config', 'core.hooksPath', '.githooks')
  assert _misses(cg.hooks_path(), tree) == []


def test_local_settings_quote_only_the_checked_keys(tmp_path):
  tree = _tree(tmp_path)
  assert cg.local_overrides(tree) == []
  (tmp_path / cg.LOCAL).write_text(
    json.dumps(
      {
        'disableAllHooks': True,
        'sandbox': {'enabled': False, 'allowUnsandboxedCommands': True},
        'permissions': {'defaultMode': 'bypassPermissions'},
        'env': {'TOKEN': 'secret-value'},
      }
    )
  )
  found = cg.local_overrides(tree)
  assert _messages(found) == [
    '.claude/settings.local.json sets disableAllHooks to true',
    '.claude/settings.local.json sets sandbox.enabled to false',
    '.claude/settings.local.json sets sandbox.allowUnsandboxedCommands to true',
    '.claude/settings.local.json sets permissions.defaultMode to "bypassPermissions"',
  ]
  assert not any('secret' in f.message for f in found)


# Severity (requirement 2 and the Design section's table).

RULES = [
  RULE,
  {**RULE, 'id': 'R-2', 'tier': 'confirm'},
  {**RULE, 'id': 'R-3', 'kind': 'capability'},
]


@pytest.mark.parametrize(
  ('finding', 'passing', 'severity'),
  [
    (cg.Finding('local', 'm'), {}, 'critical'),
    (cg.Finding('coverage', 'm', 'R-1', 'x', stale=True), {}, 'low'),
    (cg.Finding('coverage', 'm', 'R-1', 'hook'), {}, 'medium'),
    (cg.Finding('evidence', 'm', 'R-1', 'hook', stale=True), {}, 'low'),
    (cg.Finding('evidence', 'm', 'R-1', 'hook'), {}, 'medium'),
    (cg.Finding('enforced', 'm', 'R-1', 'instruction', ctype='ND'), {('R-1', 'hook'): 'D'}, 'low'),
    (cg.Finding('enforced', 'm', 'R-1', 'hook', ctype='D'), {}, 'critical'),
    (cg.Finding('enforced', 'm', 'R-1', 'hook', ctype='D'), {('R-1', 'other'): 'D'}, 'high'),
    (
      cg.Finding('enforced', 'm', 'R-1', 'hook', ctype='D'),
      {('R-1', 'instruction'): 'ND'},
      'critical',
    ),
    (cg.Finding('enforced', 'm', 'R-2', 'hook', ctype='D'), {}, 'high'),
    (
      cg.Finding('enforced', 'm', 'R-2', 'hook', ctype='D'),
      {('R-2', 'instruction'): 'ND'},
      'medium',
    ),
    (cg.Finding('enforced', 'm', 'R-3', 'hook', ctype='D'), {}, 'medium'),
    (cg.Finding('weakened', 'm'), {}, 'medium'),
  ],
)
def test_severity_table(finding, passing, severity):
  found = [finding]
  cg.rate(found, RULES, passing)
  assert found[0].severity == severity
  if finding.kind == 'enforced':
    assert finding.reason.startswith(finding.rule)


def test_a_stale_citation_is_medium_when_the_wiring_is_broken_too():
  found = [
    cg.Finding('evidence', 'm', 'R-1', 'hook', stale=True),
    cg.Finding('enforced', 'm', 'R-1', 'hook'),
  ]
  cg.rate(found, RULES, {})
  assert [f.severity for f in found] == ['critical', 'medium']


def test_a_rule_weakening_is_rated_by_the_rule_as_it_was():
  found = cg.weaken_rules([RULE], [_changed(tier='free', controls=[])], 'b')
  cg.rate(found, [], {})
  assert {f.severity for f in found} == {'critical'}
  assert all('"Do the thing"' in f.reason for f in found if f.by == 'hook')


# Evidence (requirement 5).


def test_evidence_cells_and_citations():
  ledger = (
    '| Rule | Control | Stage | Evidence | Result | Owner check |\n'
    '| --- | --- | --- | --- | --- | --- |\n'
    '| R-1 | hook | S04 | tests/t/test_a.py::test_x, scripts.x --fake wrote .sessions/s.db; '
    'a/b.yml, actionlint | pass | none |\n'
  )
  cell = cg.evidence_cells(ledger)[('R-1', 'hook')]
  assert cg.CITED.findall(cell) == ['tests/t/test_a.py::test_x', '.sessions/s.db', 'a/b.yml']
  assert cg.CITED.findall('AGENTS.md, Git section') == []


def test_cited_paths_fixtures_and_tests(tmp_path):
  repo = Repo(tmp_path / 'repo')
  repo.write('.gitignore', '.sessions/\n')
  repo.write('tests/conftest.py', 'def no_network():\n  pass\n')
  repo.write('tests/test_a.py', 'def test_x():\n  pass\n')
  cell = (
    'tests/test_a.py::test_x, tests/conftest.py::no_network, tests/conftest.py::gone, '
    '.sessions/s.db, proposals/0001/w.yml, tests/test_a.py'
  )
  found, tests = cg._cited(cg.Tree(repo.path), cell, ('R-1', 'hook'))
  assert [(f.message, f.stale) for f in found] == [
    ('cites fixture tests/conftest.py::gone, which is not defined', False),
    ('cites proposals/0001/w.yml, which does not exist', True),
  ]
  assert tests == ['tests/test_a.py::test_x', 'tests/test_a.py']


def test_cited_tests_run_without_writing_to_the_repo(tmp_path):
  repo = Repo(tmp_path / 'repo')
  repo.write('pytest.ini', '[pytest]\nmarkers =\n    integration: paid\n')
  repo.write(
    'tests/test_a.py',
    'import pytest\n\n'
    'def test_ok():\n  pass\n\n'
    'def test_bad():\n  assert False\n\n'
    "@pytest.mark.parametrize('x', ['a b', 'c d'])\n"
    'def test_spaces(x):\n  pass\n\n'
    '@pytest.mark.integration\n'
    'def test_paid():\n  pass\n',
  )
  repo.commit('tests')
  results = cg.run_tests(
    repo.path,
    [
      'tests/test_a.py::test_ok',
      'tests/test_a.py::test_bad',
      'tests/test_a.py::test_spaces',
      'tests/test_a.py::test_paid',
      'tests/test_a.py::test_gone',
    ],
  )
  assert results == {
    'tests/test_a.py::test_ok': 'passed',
    'tests/test_a.py::test_bad': 'failed',
    'tests/test_a.py::test_spaces': 'passed',
    'tests/test_a.py::test_paid': 'integration',
    'tests/test_a.py::test_gone': 'not collected',
  }
  assert repo.git('status', '--porcelain', '--ignored') == ''


def test_an_integration_test_is_cant_check_with_a_reason(tmp_path, monkeypatch):
  tree = _tree(
    tmp_path,
    **{
      cg.LEDGER: '| a |\n| - |\n| R-1 | hook | S04 | tests/test_a.py::test_paid | pass | none |\n',
      'tests/test_a.py': '',
    },
  )
  Repo(tmp_path)
  monkeypatch.setattr(cg, 'run_tests', lambda _, cites: dict.fromkeys(cites, 'integration'))
  found, cant = cg.evidence(tree, [RULE], {('R-1', 'instruction')})
  assert found == []
  assert [(c.rule, c.by, c.columns) for c in cant] == [('R-1', 'hook', ('evidence',))]
  assert 'COST-001' in cant[0].why
  assert '-m integration tests/test_a.py::test_paid' in cant[0].settle


def test_an_open_bug_fails_the_evidence_of_an_active_control(tmp_path):
  tree = _tree(
    tmp_path,
    **{
      cg.LEDGER: '| a |\n| - |\n| R-1 | hook | S04 | checked by hand | pass | none |\n',
      'tests/test_a.py': "pytest.mark.xfail(strict=True, reason='R-1: a bug')\n",
    },
  )
  Repo(tmp_path)
  found, _ = cg.evidence(tree, [RULE], {('R-1', 'instruction')})
  assert ['test_a.py reproduces an open bug' in f.message for f in found] == [True]


def test_a_control_with_no_ledger_row_fails_unless_the_doc_made_it_active(tmp_path):
  tree = _tree(tmp_path, **{cg.LEDGER: '| a |\n| - |\n'})
  found, _ = cg.evidence(tree, [RULE], {('R-1', 'instruction')})
  assert [(f.by, f.message) for f in found] == [('hook', 'active with no ledger row')]


# The registry (requirements 3 and 6).


def test_registry_covers_exactly_the_active_controls():
  rules = yaml.safe_load((PROJECT / cg.RULES).read_text())['rules']
  active = {(r['id'], c['by']) for r, c in cg._active(rules)}
  missing = active - cg.REGISTRY.keys()
  stale = cg.REGISTRY.keys() - active
  assert not missing, f'Add a check_governance.py REGISTRY entry for each: {sorted(missing)}'
  assert not stale, f'Remove or rekey these check_governance.py REGISTRY entries: {sorted(stale)}'


def test_every_cant_check_says_why_and_how_to_settle_it():
  manual = [c for checks in cg.REGISTRY.values() for c in checks if isinstance(c, cg.Manual)]
  assert manual
  assert all(m.why.strip() and m.settle.strip() for m in manual)
  assert cg.OUTSIDE.why and cg.OUTSIDE.settle


def test_check_controls_reports_coverage_and_passing(tmp_path, monkeypatch):
  monkeypatch.setattr(
    cg,
    'REGISTRY',
    {
      ('R-1', 'hook'): [cg.exists('there')],
      ('R-1', 'gone'): [],
      ('R-1', 'instruction'): [cg.exists('no')],
    },
  )
  tree = _tree(tmp_path, there='')
  found, cant, passing = cg.check_controls(tree, [RULE])
  assert sorted((f.kind, f.by, f.message) for f in found) == [
    ('coverage', 'gone', 'stale registry entry: no active control has this rule and by'),
    ('implemented', 'instruction', 'no is missing'),
  ]
  assert cant == []
  assert passing == {('R-1', 'hook'): 'D'}


def test_not_enforced_yet_names_the_planned_controls():
  planned = _changed(controls=[{**c, 'status': 'planned'} for c in RULE['controls']])
  assert cg.not_enforced_yet([RULE, planned]) == [
    'R-1 (deny): no active D control. Planned: hook; instruction; later'
  ]


# Baseline and history (requirement 9), against temporary git repos.


def _rules(status):
  return yaml.safe_dump(
    {'rules': [{**RULE, 'controls': [{**RULE['controls'][0], 'status': status}]}]}
  )


def test_baseline_is_the_first_commit_with_an_active_control(tmp_path):
  repo = Repo(tmp_path / 'repo')
  repo.commit('root')
  repo.write(cg.RULES, _rules('planned'))
  repo.commit('planned')
  repo.write(cg.RULES, _rules('active'))
  armed = repo.commit('armed')
  repo.commit('later', x='y')
  assert cg.baseline(cg.Tree(repo.path), 'HEAD') == armed


def test_baseline_from_a_branch_that_shares_no_commit(tmp_path):
  repo = Repo(tmp_path / 'repo')
  repo.write(cg.RULES, _rules('active'))
  repo.commit('main armed')
  repo.git('checkout', '-q', '--orphan', 'backup')
  repo.write(cg.RULES, _rules('planned'))
  repo.commit('backup planned')
  repo.write(cg.RULES, _rules('active'))
  armed = repo.commit('backup armed')
  repo.git('checkout', '-q', 'main')
  assert cg.baseline(cg.Tree(repo.path), 'backup') == armed


def _reviews(*commits):
  return yaml.safe_dump(
    {
      'reviews': [
        {'commit': c, 'date': f'2026-12-1{i}', 'accepted': ['x']} for i, c in enumerate(commits)
      ]
    }
  )


def test_baseline_is_the_last_review(tmp_path):
  repo = Repo(tmp_path / 'repo')
  repo.write(cg.RULES, _rules('active'))
  first = repo.commit('armed')
  second = repo.commit('reviewed', x='y')
  repo.write(cg.REVIEWED, _reviews(first, second))
  assert cg.pick_baseline(cg.Tree(repo.path), None, 'HEAD') == (
    second,
    'reviewed 2026-12-11, governance/reviewed_baseline.yaml',
  )


def test_baseline_without_a_review_file_is_the_arming_commit(tmp_path):
  repo = Repo(tmp_path / 'repo')
  repo.write(cg.RULES, _rules('active'))
  armed = repo.commit('armed')
  repo.commit('later', x='y')
  assert cg.pick_baseline(cg.Tree(repo.path), None, 'HEAD') == (armed, 'arming commit')


def test_since_overrides_a_stored_review(tmp_path):
  repo = Repo(tmp_path / 'repo')
  root = repo.commit('root')
  reviewed = repo.commit('reviewed', x='y')
  repo.write(cg.REVIEWED, _reviews(reviewed))
  assert cg.pick_baseline(cg.Tree(repo.path), root, 'HEAD') == (root, '--since')


def test_a_review_outside_the_history_is_refused(tmp_path):
  repo = Repo(tmp_path / 'repo')
  repo.commit('main')
  repo.git('checkout', '-q', '--orphan', 'other')
  elsewhere = repo.commit('elsewhere', x='y')
  repo.git('checkout', '-q', 'main')
  repo.write(cg.REVIEWED, _reviews(elsewhere))
  with pytest.raises(SystemExit, match='not in HEAD.s history; pass --since'):
    cg.pick_baseline(cg.Tree(repo.path), None, 'HEAD')


def test_history_names_the_commit_plan_and_merge_behind_a_finding(tmp_path):
  repo = Repo(tmp_path / 'repo')
  repo.write('docs/execution-plans/plan/completed/0007-trim.md', 'plan')
  repo.write(cg.SETTINGS, '"Edit(/a)"\n"Edit(/b)"\n')
  base = repo.commit('base')
  repo.git('checkout', '-q', '-b', 'feature/trim')
  removal = repo.commit('Drop a\n\nPlan: 0007', **{'.claude__settings.json': '"Edit(/b)"\n'})
  repo.commit('Unrelated\n\nPlan: 0007', **{'.claude__settings.json': '"Edit(/b)"\n"Edit(/c)"\n'})
  repo.git('checkout', '-q', 'main')
  repo.git('merge', '-q', '--no-ff', '-m', 'Merge pull request #3', 'feature/trim')
  merge = repo.git('rev-parse', '--short', 'HEAD')
  found = [
    cg.Finding('weakened', 'm', path=cg.SETTINGS, text='Edit(/a)', whole=False),
    cg.Finding('weakened', 'm', path=cg.SETTINGS, text='Edit(/z)'),
    cg.Finding('local', 'm'),
  ]
  assert cg.explain(cg.Tree(repo.path), 'HEAD', base, found) == []
  assert found[0].history == [
    f'{removal[:7]} Drop a; Plan: 0007, docs/execution-plans/plan/completed/0007-trim.md; '
    f'merged by {merge} Merge pull request #3'
  ]
  assert found[1].history == ['no commit in the history changed this text']
  assert found[2].history == []


def test_a_squash_merge_is_named_as_its_pull_request(tmp_path):
  repo = Repo(tmp_path / 'repo')
  base = repo.commit('base', **{'.claude__settings.json': '"Edit(/a)"\n"Edit(/b)"\n'})
  squash = repo.commit('Drop a (#20)', **{'.claude__settings.json': '"Edit(/b)"\n'})
  direct = repo.commit('Drop b', **{'.claude__settings.json': '\n'})
  found = [
    cg.Finding('weakened', 'm', path=cg.SETTINGS, text='Edit(/a)', whole=False),
    cg.Finding('weakened', 'm', path=cg.SETTINGS, text='Edit(/b)', whole=False),
  ]
  cg.explain(cg.Tree(repo.path), 'HEAD', base, found)
  assert found[0].history == [f'{squash[:7]} Drop a (#20); squash-merged as pull request #20']
  assert found[1].history == [f'{direct[:7]} Drop b; committed directly on HEAD']


def test_a_file_that_differs_from_the_history_ref_gets_no_commits(tmp_path):
  repo = Repo(tmp_path / 'repo')
  base = repo.commit('base', **{'.claude__settings.json': '"Edit(/a)"\n'})
  repo.write(cg.SETTINGS, '\n')
  found = [cg.Finding('weakened', 'm', path=cg.SETTINGS, text='Edit(/a)')]
  assert cg.explain(cg.Tree(repo.path), 'HEAD', base, found) == [cg.SETTINGS]
  assert found[0].history == ["history doesn't cover this file: it differs from HEAD"]


def test_a_removed_githook_is_a_weakening(tmp_path):
  repo = Repo(tmp_path / 'repo')
  repo.write(cg.RULES, _rules('active'))
  repo.write(cg.SETTINGS, json.dumps(SETTINGS))
  repo.write('.githooks/pre-push', 'x')
  base = repo.commit('armed')
  (repo.path / '.githooks/pre-push').unlink()
  assert _messages(cg.baseline_weakenings(cg.Tree(repo.path), base)) == [
    f'.githooks/pre-push was removed since baseline {base[:7]}'
  ]
