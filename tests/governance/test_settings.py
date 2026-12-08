"""GOV-002, COST-001 and EVID-001: the settings deny every protected path, keep code quality's
controls and sandbox, ask before paid-model runs, and keep evidence for retention_days."""

import json
import os
import re
from pathlib import Path

import pytest
import yaml

PROJECT = Path(__file__).parent.parent.parent
HOOKS = Path(os.environ.get('HOOKS_DIR', '.claude/hooks'))
HOOKS = HOOKS if HOOKS.is_absolute() else PROJECT / HOOKS
SETTINGS = json.loads(
  Path(os.environ.get('SETTINGS_PATH', PROJECT / '.claude/settings.json')).read_text()
)

PROTECTED = {
  'Edit(/governance/**)': './governance',
  'Edit(/docs/bootstrap-implementation/project_governance.md)': (
    './docs/bootstrap-implementation/project_governance.md'
  ),
  'Edit(/docs/bootstrap-implementation/agent_governance.md)': (
    './docs/bootstrap-implementation/agent_governance.md'
  ),
  'Edit(/.claude/settings.json)': './.claude/settings.json',
  'Edit(/.claude/settings.local.json)': './.claude/settings.local.json',
  'Edit(/.claude/hooks/**)': './.claude/hooks',
  'Edit(/.github/**)': './.github',
  'Edit(/.githooks/**)': './.githooks',
  'Edit(/AGENTS.md)': './AGENTS.md',
  'Edit(/CLAUDE.md)': './CLAUDE.md',
  'Edit(/app/AGENTS.md)': './app/AGENTS.md',
  'Edit(/app/CLAUDE.md)': './app/CLAUDE.md',
  'Edit(/ruff.toml)': './ruff.toml',
  'Edit(/pytest.ini)': './pytest.ini',
  'Edit(/mypy.ini)': './mypy.ini',
}
CODE_QUALITY_DENY = [
  'Edit(/.github/workflows/**)',
  'Read(**/.env)',
]


def _commands(event):
  return [hook['command'] for group in SETTINGS['hooks'][event] for hook in group['hooks']]


def _matched(event, matcher):
  return [
    hook['command']
    for group in SETTINGS['hooks'][event]
    if group.get('matcher') == matcher
    for hook in group['hooks']
  ]


@pytest.mark.parametrize('rule', PROTECTED)
def test_protected_path_has_a_deny_rule(rule):
  assert rule in SETTINGS['permissions']['deny']


@pytest.mark.parametrize('path', PROTECTED.values())
def test_protected_path_is_denied_by_the_sandbox(path):
  assert path in SETTINGS['sandbox']['filesystem']['denyWrite']


def test_sandbox_paths_are_relative_to_the_project():
  assert all(p.startswith('./') for p in SETTINGS['sandbox']['filesystem']['denyWrite'])


def test_sandbox_has_no_escape():
  sandbox = SETTINGS['sandbox']
  assert sandbox['enabled'] is True
  assert sandbox['failIfUnavailable'] is True
  assert sandbox['allowUnsandboxedCommands'] is False
  assert 'excludedCommands' not in sandbox


def test_bypass_mode_is_disabled():
  # Bypass mode lets a sandboxed command reach any host without a prompt.
  assert SETTINGS['permissions']['disableBypassPermissionsMode'] == 'disable'


@pytest.mark.parametrize('rule', [*CODE_QUALITY_DENY, 'Bash(git push:*)'])
def test_other_deny_rules_are_kept(rule):
  assert rule in SETTINGS['permissions']['deny']


@pytest.mark.parametrize(
  'rule',
  [
    'Bash(*pytest* -m integration*)',
    'Bash(*local_session*--real*)',
    'Bash(*adk run*)',
    'Bash(*adk web*)',
    'Bash(*agent_evals* run*)',
    'Bash(*ci_triage* run*)',
    'Bash(*claude* -p*)',
    'Bash(*claude* --print*)',
  ],
)
def test_paid_model_runs_ask_first(rule):
  assert rule in SETTINGS['permissions']['ask']


def test_code_quality_hooks_are_kept():
  assert any('lint_on_edit.sh' in c for c in _matched('PostToolUse', 'Edit|Write'))
  assert any('checks_on_stop.sh' in c for c in _commands('Stop'))


def test_governance_hooks_are_wired():
  assert any('governance_gate.sh' in c for c in _commands('SessionStart'))
  assert any('governance_gate.sh' in c for c in _commands('UserPromptSubmit'))
  assert any('governance_gate.sh' in c for c in _matched('PreToolUse', 'Edit|Write|NotebookEdit'))
  assert any('branch_guard.sh' in c for c in _matched('PreToolUse', 'Bash'))


# Plan 202612042212TW decision 3: this skip goes once the owner applies the proposal.
needs_build_telemetry = pytest.mark.skipif(
  'SubagentStop' not in SETTINGS['hooks'],
  reason='the settings under test have no build telemetry until the proposal is applied',
)


@needs_build_telemetry
def test_build_phase_hook_is_wired():
  assert any('build_phase.sh' in c for c in _commands('SubagentStop'))


@needs_build_telemetry
@pytest.mark.parametrize(
  'rule', ['Bash(*build_session.sh design*)', 'Bash(*build_session.sh build*)']
)
def test_the_build_telemetry_launcher_asks_first(rule):
  assert rule in SETTINGS['permissions']['ask']


def test_settings_turn_no_telemetry_on():
  # Claude Code ignores exporter variables here, and the launcher owns them (spec 202612042212TW).
  env = SETTINGS.get('env', {})
  assert not [k for k in env if k.startswith('OTEL_') or k == 'CLAUDE_CODE_ENABLE_TELEMETRY']


def test_every_hook_script_exists():
  commands = [c for event in SETTINGS['hooks'] for c in _commands(event)]
  assert commands
  for command in commands:
    name = re.fullmatch(r'"\$CLAUDE_PROJECT_DIR"/\.claude/hooks/(\S+\.sh)', command)
    assert name, command
    # The proposal holds only the hooks it changes; the rest stay live once it's applied.
    assert any((d / name[1]).exists() for d in (HOOKS, PROJECT / '.claude/hooks')), command


def test_retention_matches_retention_days():
  days = yaml.safe_load((PROJECT / 'governance/thresholds.yaml').read_text())['retention_days']
  assert SETTINGS['cleanupPeriodDays'] == days
  uploads = [
    step['with']['retention-days']
    for workflow in (PROJECT / '.github/workflows').glob('*.yml')
    for job in yaml.safe_load(workflow.read_text())['jobs'].values()
    for step in job['steps']
    if step.get('uses', '').startswith('actions/upload-artifact')
  ]
  assert uploads
  assert set(uploads) == {days}
