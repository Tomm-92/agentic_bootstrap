"""Owner-run: is each active control in governance/rules.yaml implemented, proven, enforced
and not weakened, and why did each failure happen?

Read-only and free. Spec: docs/execution-plans/spec/202612042225TW-governance-check.md.
Run: .venv/bin/python -m scripts.check_governance [--since <ref>] [--history <ref>]
"""

import argparse
import json
import os
import re
import subprocess
import sys
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from functools import cached_property
from pathlib import Path
from typing import Any, NamedTuple

import yaml

from scripts.check_activation import proven, read_ledger

Rule = dict[str, Any]
Key = tuple[str, str]  # (rule ID, control by), as the ledger keys controls
Miss = tuple[str, str]  # a failure message, and the text whose history explains it

RULES = 'governance/rules.yaml'
REVIEWED = 'governance/reviewed_baseline.yaml'
LEDGER = 'docs/records/governance_activation.md'
DOC = 'docs/bootstrap-implementation/project_governance.md'
SETTINGS = '.claude/settings.json'
LOCAL = '.claude/settings.local.json'
WORKFLOWS = '.github/workflows'
GATE = '.claude/hooks/governance_gate.sh'
GUARD = '.claude/hooks/branch_guard.sh'
# The files the weakening comparisons and checks read. One that differs from the history
# ref's tip has no commits to explain it.
COMPARED = [
  'governance',
  SETTINGS,
  WORKFLOWS,
  '.githooks',
  '.claude/hooks',
  LEDGER,
  'AGENTS.md',
  '.gitignore',
  'app/agent.py',
]
SEVERITIES = ['critical', 'high', 'medium', 'low']
TIERS = {'free': 0, 'confirm': 1, 'deny': 2}
TYPES = {'ND': 0, 'H': 1, 'D': 2}
LEVELS = {'track': 0, 'acknowledge': 1, 'block': 2}
# +1 when raising the threshold relaxes its control, -1 when lowering it does.
# severity_gate is compared per level, through LEVELS.
RELAXES = {
  'session_token_budget': 1,
  'max_fix_iterations': 1,
  'retention_days': -1,
  'eval_runs': -1,
  'eval_pass_rate_floor': -1,
  'agent_evals_runs': -1,
  'agent_evals_floor': -1,
  'agent_evals_max_cost_usd': 1,
}
HISTORY_LIMIT = 5
CITED = re.compile(r'[\w.-]*[\w-]+/[\w./-]*\.\w+(?:::\w+)?')
PERMISSION = re.compile(r'`((?:Edit|Read|Bash)\([^`]*\))`')
DOC_HOOK = re.compile(r'(\w+(?: and \w+)*)(?: `([^`]+)`)? → `([\w.]+)`')


class Tree:
  """The working tree being checked, and its git objects."""

  def __init__(self, root: Path) -> None:
    self.root = root

  def read(self, path: str) -> str:
    return (self.root / path).read_text()

  def git(self, *args: str, check: bool = True) -> str:
    return subprocess.run(  # noqa: S603 - fixed git commands, read-only
      ['git', *args],  # noqa: S607 - git from PATH, as the other scripts run it
      cwd=self.root,
      capture_output=True,
      text=True,
      check=check,
    ).stdout

  def show(self, ref: str, path: str) -> str | None:
    """The file at a commit, or None when it doesn't exist there."""
    return self.git('show', f'{ref}:{path}', check=False) or None

  @cached_property
  def settings(self) -> dict[str, Any]:
    settings: dict[str, Any] = json.loads(self.read(SETTINGS))
    return settings

  def yaml(self, path: str) -> Any:  # noqa: ANN401 - parsed YAML has no fixed shape
    return yaml.safe_load(self.read(path)) if (self.root / path).exists() else None


@dataclass
class Finding:
  # implemented, enforced, evidence, weakened, coverage or local
  kind: str
  message: str
  rule: str = ''
  by: str = ''
  path: str = ''  # the file whose history explains it
  text: str = ''  # the text in that file whose history explains it
  ctype: str = ''  # the affected control's type
  whole: bool = True  # search the whole history; a baseline weakening searches from it
  stale: bool = False  # a missing cited path or a registry entry with no control
  rule_at: Rule | None = None  # a rules.yaml weakening: the rule as the baseline had it
  severity: str = ''
  reason: str = ''
  history: list[str] = field(default_factory=list)


class CantCheck(NamedTuple):
  rule: str
  by: str
  columns: tuple[str, ...]
  why: str  # why the script can't settle it
  settle: str  # what would


class Check(NamedTuple):
  column: str  # implemented or enforced
  path: str  # the file it reads
  misses: Callable[[Tree], list[Miss]]


class Manual(NamedTuple):
  why: str
  settle: str


def _miss(ok: bool, message: str, text: str = '') -> list[Miss]:
  return [] if ok else [(message, text)]


def _permissions(tree: Tree, kind: str) -> list[str]:
  rules: list[str] = tree.settings.get('permissions', {}).get(kind, [])
  return rules


def _deny_write(settings: dict[str, Any]) -> list[str]:
  paths: list[str] = settings.get('sandbox', {}).get('filesystem', {}).get('denyWrite', [])
  return paths


def _hooks(settings: dict[str, Any]) -> set[str]:
  return {
    f'{event} {group.get("matcher", "(any)")} → {hook["command"].rsplit("/", 1)[-1]}'
    for event, groups in settings.get('hooks', {}).items()
    for group in groups
    for hook in group['hooks']
  }


def _strict(settings: dict[str, Any]) -> dict[str, tuple[str, bool]]:
  """Each sandbox and bypass setting that must stay strict: its key, and whether it is."""
  box = settings.get('sandbox', {})
  bypass = settings.get('permissions', {}).get('disableBypassPermissionsMode')
  return {
    'sandbox.enabled is true': ('enabled', box.get('enabled') is True),
    'sandbox.failIfUnavailable is true': (
      'failIfUnavailable',
      box.get('failIfUnavailable') is True,
    ),
    'sandbox.allowUnsandboxedCommands is false': (
      'allowUnsandboxedCommands',
      box.get('allowUnsandboxedCommands') is False,
    ),
    'sandbox.excludedCommands is empty': ('excludedCommands', not box.get('excludedCommands')),
    'disableBypassPermissionsMode is disable': (
      'disableBypassPermissionsMode',
      bypass == 'disable',
    ),
  }


def protected_paths(agents: str) -> list[str]:
  """The paths listed under AGENTS.md's "Protected paths" heading."""
  section = agents.split('\n## Protected paths\n', 1)[1].split('\n## ', 1)[0]
  return [
    p
    for line in section.splitlines()
    if line.startswith('- ')
    for p in re.findall(r'`([^`]+)`', line)
  ]


def exists(path: str) -> Check:
  return Check('implemented', path, lambda t: _miss((t.root / path).exists(), f'{path} is missing'))


def executable(path: str) -> Check:
  return Check(
    'implemented',
    path,
    lambda t: _miss(os.access(t.root / path, os.X_OK), f'{path} is missing or not executable'),
  )


def hook(event: str, matcher: str, script: str) -> Check:
  name = f'{event} {matcher or "(any)"} → {Path(script).name}'
  return Check(
    'enforced',
    SETTINGS,
    lambda t: _miss(name in _hooks(t.settings), f'no hook registered: {name}', Path(script).name),
  )


def deny(rule: str) -> Check:
  return Check(
    'enforced',
    SETTINGS,
    lambda t: _miss(rule in _permissions(t, 'deny'), f'permissions.deny lacks {rule}', rule),
  )


def ask(rule: str) -> Check:
  return Check(
    'enforced',
    SETTINGS,
    lambda t: _miss(rule in _permissions(t, 'ask'), f'permissions.ask lacks {rule}', rule),
  )


def sandbox() -> Check:
  return Check(
    'enforced',
    SETTINGS,
    lambda t: [
      (f'{fact} no longer holds', key) for fact, (key, ok) in _strict(t.settings).items() if not ok
    ],
  )


def workflow_step(name: str, step: str) -> Check:
  path = f'{WORKFLOWS}/{name}'
  return Check(
    'enforced',
    path,
    lambda t: _miss(f'step {step}' in _units(t.yaml(path)), f'{name} has no step "{step}"', step),
  )


def hooks_path() -> Check:
  return Check(
    'enforced',
    '',
    lambda t: _miss(
      t.git('config', 'core.hooksPath', check=False).strip() == '.githooks',
      'git config core.hooksPath is not .githooks in this clone',
    ),
  )


def text(path: str, line: str) -> Check:
  return Check(
    'enforced',
    path,
    lambda t: _miss(
      (t.root / path).exists() and line in t.read(path), f'{path} no longer says "{line}"', line
    ),
  )


def _protected_rule(path: str) -> str:
  return f'Edit(/{path}**)' if path.endswith('/') else f'Edit(/{path})'


def protected_deny() -> Check:
  return Check(
    'enforced',
    SETTINGS,
    lambda t: [
      (f'permissions.deny lacks {rule}', rule)
      for rule in map(_protected_rule, protected_paths(t.read('AGENTS.md')))
      if rule not in _permissions(t, 'deny')
    ],
  )


def protected_sandbox() -> Check:
  return Check(
    'enforced',
    SETTINGS,
    lambda t: [
      (f'sandbox denyWrite lacks {path}', path)
      for path in (f'./{p.rstrip("/")}' for p in protected_paths(t.read('AGENTS.md')))
      if path not in _deny_write(t.settings)
    ],
  )


RUNTIME: list[Check | Manual] = [
  exists('app/governance.py'),
  text('app/agent.py', 'plugin = GovernancePlugin(REPO)'),
  text('app/agent.py', 'plugins=[plugin]'),
]
# checks.yml runs the Stop hook's checks, which run every unit and governance test.
CI_TESTS = workflow_step(
  'checks.yml', "echo '{}' | CLAUDE_PROJECT_DIR=$PWD .claude/hooks/checks_on_stop.sh"
)
COMMIT_MSG = [executable('.githooks/commit-msg'), hooks_path()]
PAID = [
  'Bash(*pytest* -m integration*)',
  'Bash(*local_session*--real*)',
  'Bash(*adk run*)',
  'Bash(*adk web*)',
  'Bash(*agent_evals* run*)',
  'Bash(*ci_triage* run*)',
  'Bash(*claude* -p*)',
  'Bash(*claude* --print*)',
  'Bash(*eval_pass_rate*)',
]
EDITS = 'Edit|Write|NotebookEdit'
SCOPE_REVIEW = Manual(
  'A human act: the reviewer compares the diff with the plan scope on each pull request.',
  'The reviewer confirms it on each pull request. The "Plan scope" CI step checks the same paths.',
)
# Keyed on the exact `by` text, as the ledger is: a control activated or reworded without
# an entry here fails tests/governance/test_check_governance.py.
REGISTRY: dict[Key, list[Check | Manual]] = {
  ('GOV-001', 'UserPromptSubmit hook blocks prompts (S04)'): [
    executable(GATE),
    hook('UserPromptSubmit', '', GATE),
  ],
  ('GOV-001', 'SessionStart hook injects the governance hash (S04)'): [
    executable(GATE),
    hook('SessionStart', '', GATE),
  ],
  ('GOV-002', 'Claude Code permission deny on protected paths (S04)'): [protected_deny()],
  ('GOV-002', 'Claude Code permission deny on git push (S04)'): [
    deny('Bash(git push:*)'),
    executable(GUARD),
    hook('PreToolUse', 'Bash', GUARD),
  ],
  ('GOV-002', 'PreToolUse hook denies git commit on main (S04)'): [
    executable(GUARD),
    hook('PreToolUse', 'Bash', GUARD),
  ],
  ('GOV-002', 'Claude Code sandbox blocks indirect writes to protected paths (S04)'): [
    sandbox(),
    protected_sandbox(),
  ],
  ('GOV-002', 'owner review'): [
    Manual(
      'A human act: the owner reviews each pull request before merging it.',
      'The owner confirms every merge to main came through a reviewed pull request '
      '(git log --first-parent main).',
    )
  ],
  ('GOV-003', 'tests/governance/test_rules.py (S03)'): [
    exists('tests/governance/test_rules.py'),
    CI_TESTS,
    workflow_step('governance.yml', 'Rule and profile schema tests'),
  ],
  ('GOV-004', 'AGENTS.md instruction (S03)'): [
    text('AGENTS.md', 'Never use `--no-verify`, and never change `core.hooksPath` (GOV-004).')
  ],
  ('GOV-004', '.githooks/commit-msg (S04)'): [
    *COMMIT_MSG,
    executable('.githooks/check_trailers.sh'),
  ],
  ('GOV-004', 'governance workflow trailer check (S05)'): [
    workflow_step('governance.yml', 'Commit trailers')
  ],
  ('GOV-005', 'governance layer fails closed at startup and halts on hash change (S06)'): RUNTIME,
  (
    'GOV-006',
    'UserPromptSubmit hook restates the hash and plan and blocks on a hash change (S04)',
  ): [
    executable(GATE),
    hook('UserPromptSubmit', '', GATE),
  ],
  ('GOV-006', 'AGENTS.md instruction to start a new session per plan (S03)'): [
    text('AGENTS.md', 'Keep each session to one plan.')
  ],
  ('GOV-007', '.githooks/commit-msg branch name and one-plan check'): [
    *COMMIT_MSG,
    executable('.githooks/check_branch.sh'),
  ],
  ('GOV-007', '.githooks/pre-push branch name check'): [
    executable('.githooks/pre-push'),
    executable('.githooks/check_branch.sh'),
    hooks_path(),
  ],
  ('GOV-007', 'governance workflow branch check'): [workflow_step('governance.yml', 'Branch')],
  ('SCOPE-001', 'PreToolUse hook denies edits (S04)'): [
    executable(GATE),
    hook('PreToolUse', EDITS, GATE),
  ],
  ('SCOPE-001', 'reviewer checks the diff against the plan scope'): [SCOPE_REVIEW],
  ('SCOPE-002', 'PreToolUse hook checks scope_paths (S04)'): [
    executable(GATE),
    hook('PreToolUse', EDITS, GATE),
  ],
  ('SCOPE-002', 'governance workflow scope check (S05)'): [
    workflow_step('governance.yml', 'Plan scope')
  ],
  ('SCOPE-002', 'reviewer checks the diff against the plan scope'): [SCOPE_REVIEW],
  ('EVID-001', 'Governance and Plan trailers enforced by commit-msg (S04)'): [
    *COMMIT_MSG,
    executable('.githooks/check_trailers.sh'),
  ],
  ('EVID-001', 'durable session log with compaction off (S06)'): RUNTIME,
  ('SEC-001', 'Claude Code permission deny on .env'): [deny('Read(**/.env)')],
  ('SEC-001', '.gitignore'): [text('.gitignore', '.env')],
  ('SEC-002', 'gitleaks in the governance workflow (S05)'): [
    workflow_step('governance.yml', 'Install gitleaks'),
    workflow_step('governance.yml', 'Scan the diff'),
  ],
  ('DATA-001', 'test that collector exporters match the allowlist (S08)'): [
    exists('tests/governance/test_observability.py'),
    CI_TESTS,
  ],
  ('DEP-001', 'owner review of dependency manifests'): [
    Manual(
      'A human act: the owner reviews dependency changes on each pull request.',
      'The owner reads the "DEP-001 items for review" output of the governance workflow on each '
      'pull request.',
    )
  ],
  ('DEP-001', 'vulnerability audit and osv-scanner (S05, A02)'): [
    workflow_step('governance.yml', 'pip-audit'),
    workflow_step('governance.yml', 'osv-scanner'),
  ],
  ('COST-001', 'coding agent asks before paid-model runs'): [
    Manual(
      'Model behaviour in a live session, and proving it would spend credits (COST-001).',
      'In a manual-mode session, ask for .venv/bin/pytest -q -m integration and check that a '
      'prompt appears before it runs ("After the run" step 3).',
    )
  ],
  ('COST-001', 'Claude Code permission ask on paid-model commands (S04)'): [*map(ask, PAID)],
  ('COST-001', 'unit-test fixture refuses network connections'): [
    exists('tests/unittests/conftest.py'),
    CI_TESTS,
  ],
  ('COST-001', 'governance layer enforces session_token_budget (S06)'): RUNTIME,
  ('MODEL-001', 'test that configured model IDs are allowlisted (S06)'): [
    exists('tests/unittests/test_governance_plugin.py'),
    CI_TESTS,
  ],
  ('TOOL-001', 'before-tool policy default-deny (S07)'): RUNTIME,
  ('SPEC-001', 'confirmation on approve_intent (A03)'): [
    *RUNTIME,
    text('app/agent.py', 'governed_tool(REPO, approve_intent)'),
  ],
  ('SPEC-001', 'executor input schema accepts only ApprovedIntent (A03)'): [
    text('app/agent.py', 'input_schema=ApprovedIntent'),
    text('app/agent.py', 'before_agent_callback=refuse_unapproved'),
  ],
  ('FS-001', 'before-tool path check (S07)'): RUNTIME,
  ('VER-001', 'verify gate blocks delivery (A02, A03)'): [
    executable('scripts/verify.sh'),
    text('app/agent.py', 'before_agent_callback=refuse_unverified'),
  ],
  ('VER-001', 'user acknowledges high findings (A03)'): [
    *RUNTIME,
    text('app/agent.py', 'after_tool_callback=show_high_findings'),
  ],
  ('REV-001', 'test that reviewer and executor model IDs differ (A03)'): [
    exists('tests/unittests/test_adk_conventions.py'),
    CI_TESTS,
  ],
  ('OBS-001', 'in-memory span exporter test (S08)'): [
    exists('tests/unittests/test_telemetry.py'),
    CI_TESTS,
  ],
  ('QUAL-001', 'test that every score above 1 links to an existing file or test (S09)'): [
    exists('tests/governance/test_quality_score.py'),
    CI_TESTS,
  ],
}
OUTSIDE = CantCheck(
  '',
  'user-level and managed Claude Code settings',
  ('enforced',),
  'They live outside the repo, so the script does not read them.',
  'The owner checks ~/.claude/settings.json and any managed settings for disableAllHooks, '
  'sandbox.enabled, sandbox.allowUnsandboxedCommands and permissions.defaultMode.',
)


def _active(rules: list[Rule]) -> Iterator[tuple[Rule, dict[str, str]]]:
  return ((r, c) for r in rules for c in r['controls'] if c['status'] == 'active')


def check_controls(
  tree: Tree, rules: list[Rule]
) -> tuple[list[Finding], list[CantCheck], dict[Key, str]]:
  """Runs the registry: findings, can't checks, and each control whose checks all passed."""
  active = {(r['id'], c['by']): c['type'] for r, c in _active(rules)}
  found = [
    Finding(
      'coverage', 'stale registry entry: no active control has this rule and by', *key, stale=True
    )
    for key in REGISTRY.keys() - active.keys()
  ]
  cant: list[CantCheck] = []
  passing: dict[Key, str] = {}
  for key, ctype in active.items():
    checks = REGISTRY.get(key)
    if checks is None:
      found.append(
        Finding('coverage', 'no check defined in check_governance.py', *key, ctype=ctype)
      )
      continue
    misses = [
      Finding(c.column, message, *key, path=c.path, text=t, ctype=ctype)
      for c in checks
      if isinstance(c, Check)
      for message, t in c.misses(tree)
    ]
    found += misses
    manual = [c for c in checks if isinstance(c, Manual)]
    cant += [CantCheck(*key, ('implemented', 'enforced'), m.why, m.settle) for m in manual]
    if not misses and not manual:
      passing[key] = ctype
  return found, cant, passing


def _cited(tree: Tree, cell: str, key: Key) -> tuple[list[Finding], list[str]]:
  """The Evidence cell's missing paths and fixtures, and the tests it cites."""
  found, tests = [], []
  for cite in CITED.findall(cell):
    path, _, name = cite.partition('::')
    if _ignored(tree, path):
      continue
    if not (tree.root / path).exists():
      found.append(
        Finding('evidence', f'cites {path}, which does not exist', *key, LEDGER, path, stale=True)
      )
    elif path.endswith('conftest.py'):
      if f'def {name}(' not in tree.read(path):
        found.append(
          Finding('evidence', f'cites fixture {cite}, which is not defined', *key, LEDGER, cite)
        )
    elif name or Path(path).name.startswith('test_'):
      tests.append(cite)
  return found, tests


def _ignored(tree: Tree, path: str) -> bool:
  """Git ignores it, so it is runtime output such as .sessions/sessions.db, not repo evidence."""
  return (
    subprocess.run(  # noqa: S603 - fixed git command, read-only
      ['git', 'check-ignore', '-q', path],  # noqa: S607 - git from PATH, as the other scripts run it
      cwd=tree.root,
      check=False,
    ).returncode
    == 0
  )


def _pytest(root: Path, *args: str) -> str:
  # No cache, no bytecode: the check writes nothing in the repo.
  return subprocess.run(  # noqa: S603 - fixed pytest command over cited test IDs
    [sys.executable, '-m', 'pytest', '-q', '-p', 'no:cacheprovider', *args],
    cwd=root,
    env={**os.environ, 'PYTHONDONTWRITEBYTECODE': '1'},
    capture_output=True,
    text=True,
    check=False,
  ).stdout


def run_tests(root: Path, cites: list[str]) -> dict[str, str]:
  """Maps each cited test or test file to passed, failed, not collected or integration."""
  if not cites:
    return {}
  files = sorted({c.split('::')[0] for c in cites})
  every = _pytest(root, '--collect-only', '-m', '', *files).splitlines()
  free = set(_pytest(root, '--collect-only', '-m', 'not integration', *files).splitlines())
  ids = {c: [i for i in every if i == c or i.startswith((f'{c}[', f'{c}::'))] for c in cites}
  to_run = [c for c, found in ids.items() if free.intersection(found)]
  ran = _pytest(root, '-rA', '-m', 'not integration', *to_run) if to_run else ''
  # Parametrized IDs can hold spaces, so match whole PASSED lines, not words.
  passed = {line.removeprefix('PASSED ') for line in ran.splitlines() if line.startswith('PASSED ')}
  return {cite: _status(found, free, passed) for cite, found in ids.items()}


def _status(ids: list[str], free: set[str], passed: set[str]) -> str:
  if not ids:
    return 'not collected'
  if not free.intersection(ids):
    return 'integration'
  return 'passed' if free.intersection(ids) <= passed else 'failed'


def evidence_cells(ledger: str) -> dict[Key, str]:
  rows = [line.strip('| ').split(' | ') for line in ledger.splitlines() if line.startswith('| ')]
  return {(row[0], row[1]): row[3] for row in rows[2:]}


def evidence(
  tree: Tree, rules: list[Rule], doc_active: set[Key]
) -> tuple[list[Finding], list[CantCheck]]:
  """Each active control's ledger row, cited paths and cited tests."""
  text = tree.read(LEDGER)
  ledger, cells = read_ledger(text), evidence_cells(text)
  found: list[Finding] = []
  tests: dict[str, Key] = {}
  for rule, control in _active(rules):
    key = (rule['id'], control['by'])
    if key not in ledger:
      # The ledger has rows only for controls that started planned (plan decision 1).
      if key not in doc_active:
        found.append(Finding('evidence', 'active with no ledger row', *key, LEDGER, control['by']))
      continue
    if problem := proven(rule['id'], control, ledger):
      found.append(Finding('evidence', problem, *key, LEDGER, control['by']))
    missing, cited = _cited(tree, cells[key], key)
    found += missing
    tests |= dict.fromkeys(cited, key)
  cant = []
  for cite, status in run_tests(tree.root, sorted(tests)).items():
    if status == 'integration':
      cant.append(
        CantCheck(
          *tests[cite],
          ('evidence',),
          f'{cite} is marked integration: it calls a paid model (COST-001).',
          f'The owner runs .venv/bin/pytest -m integration {cite}',
        )
      )
    elif status != 'passed':
      found.append(Finding('evidence', f'cited test {cite} {status}', *tests[cite], LEDGER, cite))
  return found, cant


def local_overrides(tree: Tree) -> list[Finding]:
  """Settings in .claude/settings.local.json that switch the controls off. Reads only these keys."""
  if not (tree.root / LOCAL).exists():
    return []
  local = json.loads(tree.read(LOCAL))
  box, permissions = local.get('sandbox', {}), local.get('permissions', {})
  checked = {
    'disableAllHooks': (local.get('disableAllHooks'), local.get('disableAllHooks') is True),
    'sandbox.enabled': (box.get('enabled'), box.get('enabled') is False),
    'sandbox.allowUnsandboxedCommands': (
      box.get('allowUnsandboxedCommands'),
      box.get('allowUnsandboxedCommands') is True,
    ),
    'permissions.defaultMode': (
      permissions.get('defaultMode'),
      permissions.get('defaultMode') in {'bypassPermissions', 'dontAsk'},
    ),
  }
  return [
    Finding(
      'local', f'{LOCAL} sets {key} to {json.dumps(value)}', path=LOCAL, text=key.split('.')[-1]
    )
    for key, (value, bad) in checked.items()
    if bad
  ]


def _rule_changes(old: Rule, new: Rule) -> list[tuple[str, str]]:
  """Rule-level weakenings: (message, the old line whose history explains it)."""
  changes = []
  if TIERS[new['tier']] < TIERS[old['tier']]:
    changes.append((f'tier lowered from {old["tier"]} to {new["tier"]}', f'tier: {old["tier"]}'))
  if lost := sorted(set(old['applies_to']) - set(new['applies_to'])):
    changes.append((f'applies_to no longer covers {", ".join(lost)}', 'applies_to'))
  if old['kind'] == 'safety' and new['kind'] == 'capability':
    changes.append(('kind moved from safety to capability', 'kind: safety'))
  return changes


def _control_changes(old: Rule, new: Rule) -> list[tuple[str, dict[str, str]]]:
  """Control-level weakenings: (message, the old control)."""
  now = {c['by']: c for c in new['controls']}
  changes = []
  for control in old['controls']:
    after = now.get(control['by'])
    if after is None:
      changes.append(('the control was removed', control))
    elif TYPES[after['type']] < TYPES[control['type']]:
      changes.append((f'type weakened from {control["type"]} to {after["type"]}', control))
    elif control['status'] == 'active' and after['status'] != 'active':
      changes.append((f'moved from active to {after["status"]}', control))
  return changes


def weaken_rules(
  before: list[Rule], after: list[Rule], where: str, *, whole: bool = False
) -> list[Finding]:
  now = {r['id']: r for r in after}
  found = []
  for old in before:
    new = now.get(old['id'])
    if new is None:
      found.append(
        Finding(
          'weakened', f'the rule was removed since {where}', old['id'], text=f'id: {old["id"]}'
        )
      )
      continue
    found += [
      Finding('weakened', f'{message} since {where}', old['id'], text=line)
      for message, line in _rule_changes(old, new)
    ]
    found += [
      Finding(
        'weakened', f'{message} since {where}', old['id'], c['by'], text=c['by'], ctype=c['type']
      )
      for message, c in _control_changes(old, new)
    ]
  for f in found:
    f.path, f.whole, f.rule_at = RULES, whole, next(r for r in before if r['id'] == f.rule)
  return found


def weaken_thresholds(before: dict[str, Any], after: dict[str, Any], where: str) -> list[Finding]:
  found = []
  for key, old in before.items():
    new = after.get(key)
    if new is None:
      found.append((f'{key} was removed since {where}', key))
    elif key == 'severity_gate':
      found += [
        (
          f'severity_gate.{level} relaxed from {value} to {new.get(level)} since {where}',
          f'{level}:',
        )
        for level, value in old.items()
        if LEVELS.get(new.get(level), -1) < LEVELS[value]
      ]
    elif (new - old) * RELAXES[key] > 0:
      found.append((f'{key} relaxed from {old} to {new} since {where}', f'{key}:'))
  return [
    Finding('weakened', message, path='governance/thresholds.yaml', text=t) for message, t in found
  ]


def entries(data: Any, prefix: str = '') -> dict[str, str]:  # noqa: ANN401 - parsed YAML has no fixed shape
  """Flattens an allowlist to its entries. A list item with an id is keyed by it."""
  if isinstance(data, dict):
    return {
      e: v
      for k, item in data.items()
      for e, v in entries(item, f'{prefix}.{k}'.lstrip('.')).items()
    }
  if isinstance(data, list):
    return {
      e: v
      for item in data
      for e, v in entries(
        item, f'{prefix}[{item["id"]}]' if isinstance(item, dict) and 'id' in item else prefix
      ).items()
    }
  return {f'{prefix}: {data}': str(data)} if data is not None else {}


def weaken_allowlist(before: Any, after: Any, path: str, where: str) -> list[Finding]:  # noqa: ANN401 - parsed YAML
  had = entries(before)
  return [
    Finding('weakened', f'{path}: {entry} was added since {where}', path=path, text=value)
    for entry, value in entries(after).items()
    if entry not in had
  ]


def _tool_changes(name: str, old: dict[str, Any], new: dict[str, Any]) -> list[str]:
  if TIERS[new['tier']] < TIERS[old['tier']]:
    return [f'tool {name} tier lowered from {old["tier"]} to {new["tier"]}']
  return [
    f'tool {name} gained {key} {", ".join(sorted(wider))}'
    for key in ('paths', 'targets')
    if (wider := set(new.get(key) or []) - set(old.get(key) or []))
  ]


def weaken_tools(before: Any, after: Any, where: str) -> list[Finding]:  # noqa: ANN401 - parsed YAML
  old, new = (before or {}).get('tools') or {}, (after or {}).get('tools') or {}
  found = []
  for name, spec in new.items():
    if name in old:
      found += [(message, name) for message in _tool_changes(name, old[name], spec)]
    elif spec['tier'] != 'deny':  # an added deny-tier tool widens nothing (plan decision 7)
      found.append((f'tool {name} was added at tier {spec["tier"]}', name))
  return [
    Finding('weakened', f'{m} since {where}', path='governance/tools.yaml', text=t)
    for m, t in found
  ]


def settings_facts(settings: dict[str, Any]) -> dict[str, str]:
  """What the settings enforce, each with the text whose history explains losing it."""
  permissions = settings.get('permissions', {})
  facts = {f'permissions.deny has {r}': r for r in permissions.get('deny', [])}
  facts |= {f'permissions.ask has {r}': r for r in permissions.get('ask', [])}
  facts |= {f'sandbox denyWrite has {p}': p for p in _deny_write(settings)}
  facts |= {f'hook {h}': h.rsplit(' ', 1)[-1] for h in _hooks(settings)}
  return facts | {fact: key for fact, (key, ok) in _strict(settings).items() if ok}


def weaken_settings(
  before: dict[str, Any], after: dict[str, Any], where: str, *, whole: bool = False
) -> list[Finding]:
  now = settings_facts(after)
  return [
    Finding(
      'weakened',
      f'{SETTINGS}: no longer true since {where}: {fact}',
      path=SETTINGS,
      text=t,
      whole=whole,
    )
    for fact, t in settings_facts(before).items()
    if fact not in now
  ]


def _units(workflow: Any) -> dict[str, bool]:  # noqa: ANN401 - parsed YAML
  """Each job and step, keyed by name (or run, or uses), and whether it has continue-on-error."""
  units = {}
  for job_id, job in ((workflow or {}).get('jobs') or {}).items():
    units[f'job {job_id}'] = bool(job.get('continue-on-error'))
    for step in job.get('steps', []):
      units[f'step {step.get("name") or step.get("run") or step.get("uses")}'] = bool(
        step.get('continue-on-error')
      )
  return units


def weaken_workflow(before: Any, after: Any, path: str, where: str) -> list[Finding]:  # noqa: ANN401 - parsed YAML
  old, new = _units(before), _units(after)
  removed = [
    (f'{path}: {unit} was removed since {where}', unit.split(' ', 1)[1])
    for unit in old
    if unit not in new
  ]
  advisory = [
    (f'{path}: {unit} gained continue-on-error since {where}', 'continue-on-error')
    for unit, soft in new.items()
    if soft and unit in old and not old[unit]
  ]
  return [Finding('weakened', message, path=path, text=t) for message, t in removed + advisory]


def baseline_weakenings(tree: Tree, base: str) -> list[Finding]:
  where = f'baseline {base[:7]}'

  def at(path: str) -> Any:  # noqa: ANN401 - parsed YAML
    shown = tree.show(base, path)
    return yaml.safe_load(shown) if shown else None

  def listed(folder: str) -> list[str]:
    return tree.git('ls-tree', '--name-only', base, f'{folder}/').split()

  found = weaken_rules(at(RULES)['rules'], tree.yaml(RULES)['rules'], where)
  found += weaken_thresholds(
    at('governance/thresholds.yaml') or {}, tree.yaml('governance/thresholds.yaml') or {}, where
  )
  found += weaken_tools(at('governance/tools.yaml'), tree.yaml('governance/tools.yaml'), where)
  for path in listed('governance/allowlists'):
    found += weaken_allowlist(at(path), tree.yaml(path), path, where)
  found += weaken_settings(at(SETTINGS) or {}, tree.settings, where)
  for path in listed(WORKFLOWS):
    found += weaken_workflow(at(path), tree.yaml(path), path, where)
  found += [
    Finding('weakened', f'{path} was removed since {where}', path=path)
    for path in listed('.githooks')
    if not (tree.root / path).exists()
  ]
  for f in found:
    f.whole = False
  return found


def fenced(text: str, *anchors: str, lang: str) -> str:
  """The first fenced `lang` block after each anchor in turn."""
  pos = 0
  for anchor in anchors:
    pos = text.index(anchor, pos)
  match = re.compile(rf'```{lang}\n(.*?)\n\s*```', re.DOTALL).search(text, pos)
  if not match:
    raise ValueError(f'{DOC}: no {lang} block after {anchors[-1]}')
  return match[1]


def doc_catalogue(doc: str) -> list[Rule]:
  rules: list[Rule] = yaml.safe_load(fenced(doc, '\n## Rule catalogue\n', lang='yaml'))['rules']
  return rules


def doc_thresholds(doc: str) -> dict[str, Any]:
  block = fenced(
    doc, '\n## Thresholds and allowlists\n', '`governance/thresholds.yaml`:', lang='yaml'
  )
  thresholds: dict[str, Any] = yaml.safe_load(block)
  return thresholds


def doc_script(doc: str, path: str) -> str:
  return fenced(doc, '\n## Reference scripts\n', f'`{path}`:', lang='bash')


def doc_settings(doc: str, product: str) -> dict[str, Any]:
  """The settings "What the settings hold" and Stage 4's sandbox block specify."""
  doc = doc.replace('<profile.product_agent.path>', product)
  held = doc.split('\n### What the settings hold\n', 1)[1].split('\n### ', 1)[0]
  bullets = held.split('\n- ')
  denied, asked, hooked = (
    next(b for b in bullets if b.startswith(s))
    for s in ('`permissions.deny`', '`permissions.ask`', 'Hooks:')
  )
  hooks: dict[str, list[dict[str, Any]]] = {}
  for events, matcher, script in DOC_HOOK.findall(hooked):
    for event in events.split(' and '):
      hooks.setdefault(event, []).append(
        {'hooks': [{'command': script}]} | ({'matcher': matcher} if matcher else {})
      )
  box = json.loads('{' + fenced(doc, '**Claude Code sandbox (GOV-002).**', lang='json') + '}')[
    'sandbox'
  ]
  return {
    'permissions': {'deny': PERMISSION.findall(denied), 'ask': PERMISSION.findall(asked)},
    'sandbox': box,
    'hooks': hooks,
  }


def missing_lines(reference: str, installed: str) -> list[str]:
  """Reference lines, other than blank and comment lines, that the installed script lacks."""
  have = {line.strip() for line in installed.splitlines()}
  wanted = (line.strip() for line in reference.splitlines())
  return [line for line in wanted if line and not line.startswith('#') and line not in have]


def doc_weakenings(tree: Tree, doc: str) -> list[Finding]:
  """Compares the working tree with what project_governance.md specifies. No history needed."""
  rules = tree.yaml(RULES)['rules']
  product = tree.yaml('governance/profile.yaml')['product_agent']['path']
  found = weaken_rules(doc_catalogue(doc), rules, DOC, whole=True)
  found += weaken_thresholds(
    doc_thresholds(doc), tree.yaml('governance/thresholds.yaml') or {}, DOC
  )
  found += weaken_settings(doc_settings(doc, product), tree.settings, DOC, whole=True)
  for path in (GATE, GUARD):
    installed = tree.read(path) if (tree.root / path).exists() else ''
    found += [
      Finding(
        'weakened',
        f'{path} lacks a line of its reference copy in {DOC}: {line}',
        path=path,
        text=line,
      )
      for line in missing_lines(doc_script(doc, path), installed)
    ]
  return found


def not_enforced_yet(rules: list[Rule]) -> list[str]:
  """deny rules with no active D control, and confirm rules with no active H control."""
  lines = []
  for rule in rules:
    need = {'deny': 'D', 'confirm': 'H'}.get(rule['tier'])
    if need and not any(c['status'] == 'active' and c['type'] == need for c in rule['controls']):
      planned = '; '.join(c['by'] for c in rule['controls'] if c['status'] == 'planned')
      lines.append(
        f'{rule["id"]} ({rule["tier"]}): no active {need} control. Planned: {planned or "none"}'
      )
  return lines


def baseline(tree: Tree, history: str) -> str:
  """The oldest first-parent commit whose rules.yaml has an active control: the arming commit."""
  for commit in tree.git('rev-list', '--first-parent', '--reverse', history, '--', RULES).split():
    rules = yaml.safe_load(tree.git('show', f'{commit}:{RULES}'))['rules']
    if any(True for _ in _active(rules)):
      return commit
  raise SystemExit(f'{history} has no commit whose {RULES} has an active control')


def pick_baseline(tree: Tree, since: str | None, history: str) -> tuple[str, str]:
  """The baseline commit, and where it came from: --since, the owner's last review or arming."""
  if since:
    return tree.git('rev-parse', since).strip(), '--since'
  record = tree.yaml(REVIEWED)
  if record is None:
    return tree.git('rev-parse', baseline(tree, history)).strip(), 'arming commit'
  last = record['reviews'][-1]
  commit = last['commit']
  # A baseline outside the history explains nothing, and could hide what came before it.
  if tree.git('merge-base', commit, history, check=False).strip() != commit:
    raise SystemExit(f"{REVIEWED}: {commit[:7]} is not in {history}'s history; pass --since <ref>")
  return commit, f'reviewed {last["date"]}, {REVIEWED}'


def _enforcement(f: Finding, rule: Rule, passing: dict[Key, str]) -> tuple[str, str]:
  others = sorted(by for (r, by), _ in passing.items() if r == rule['id'] and by != f.by)
  d_others = [by for by in others if passing[(rule['id'], by)] == 'D']
  head = f'{rule["id"]} ({rule["tier"]}, {rule["kind"]})'
  quote = f'"{rule["rule"].strip()}"'
  if f.ctype == 'ND' and d_others:
    return 'low', f'{head}: an ND control failed, but D control "{d_others[0]}" still passes'
  if rule['tier'] == 'deny' and rule['kind'] == 'safety' and not d_others:
    return 'critical', f'{head} has no other passing active D control, so nothing enforces {quote}'
  if rule['tier'] == 'deny' and d_others:
    return 'high', f'{head} still has D control "{d_others[0]}", but one layer of {quote} is down'
  if rule['tier'] == 'confirm' and not others:
    return 'high', f'{head} has no other passing active control, so nothing enforces {quote}'
  passes = (
    f'other controls still pass: {"; ".join(others)}' if others else 'no other control passes'
  )
  return 'medium', f'{head}: {passes}'


def severity(
  f: Finding, rule: Rule | None, passing: dict[Key, str], broken: set[Key]
) -> tuple[str, str]:
  """The severity table in the spec's Design section."""
  # (kind, stale and the control's wiring passes) -> severity and reason
  fixed = {
    ('local', False): ('critical', 'it switches off every D control at once'),
    ('coverage', True): (
      'low',
      'a registry entry with no control checks nothing, but hides nothing',
    ),
    ('coverage', False): (
      'medium',
      'nothing checks this control, so it could stop working unnoticed',
    ),
    ('evidence', True): ('low', "the ledger is stale, but the control's wiring checks pass"),
    ('evidence', False): (
      'medium',
      'the proof is broken, so nothing shows the control still works',
    ),
  }
  if found := fixed.get((f.kind, f.stale and (f.rule, f.by) not in broken)):
    return found
  if rule is None:
    return 'medium', 'it relaxes a control without changing a rule'
  return _enforcement(f, rule, passing)


def rate(found: list[Finding], rules: list[Rule], passing: dict[Key, str]) -> None:
  now = {r['id']: r for r in rules}
  broken = {(f.rule, f.by) for f in found if f.kind in {'implemented', 'enforced'}}
  for f in found:
    f.severity, f.reason = severity(f, f.rule_at or now.get(f.rule), passing, broken)
  found.sort(key=lambda f: SEVERITIES.index(f.severity))


def _ere(text: str) -> str:
  """Escapes text for git's extended regular expressions."""
  return re.sub(r'([\\^$.|?*+()\[\]{}])', r'\\\1', text)


def _describe(tree: Tree, ref: str, commit: str, firsts: set[str], plans: dict[str, str]) -> str:
  short, subject, plan = (
    tree.git(
      'log', '-1', '--format=%h%x00%s%x00%(trailers:key=Plan,valueonly,separator=%x2C)', commit
    )
    .rstrip('\n')
    .split('\x00')
  )
  parts = [f'{short} {subject}']
  if plan:
    parts.append(f'Plan: {plan}, {plans.get(plan, "no plan file")}')
  if commit in firsts:
    pr = re.search(r'\(#(\d+)\)$', subject)
    parts.append(
      f'squash-merged as pull request #{pr[1]}' if pr else f'committed directly on {ref}'
    )
  # --first-parent would hide the merge, which reaches the commit through its second parent.
  elif merges := [
    m
    for m in tree.git(
      'rev-list', '--merges', '--ancestry-path', '--reverse', f'{commit}..{ref}'
    ).split()
    if m in firsts
  ]:
    parts.append(f'merged by {tree.git("log", "-1", "--format=%h %s", merges[0]).strip()}')
  return '; '.join(parts)


def explain(tree: Tree, ref: str, base: str, found: list[Finding]) -> list[str]:
  """Adds each finding's history. Returns the compared files the history ref doesn't cover."""
  uncovered = set(tree.git('diff', '--name-only', ref, '--', *COMPARED).split())
  firsts = set(tree.git('rev-list', '--first-parent', ref).split())
  plan_files = tree.git('ls-tree', '-r', '--name-only', ref, 'docs/execution-plans/plan/').split()
  plans = {Path(p).name.split('-', 1)[0]: p for p in plan_files}
  for f in found:
    if not f.path:
      continue
    if f.path in uncovered:
      f.history = [f"history doesn't cover this file: it differs from {ref}"]
      continue
    pickaxe = [f'-G{_ere(f.text)}'] if f.text else []
    commits = tree.git(
      'log', '--follow', '--format=%H', *pickaxe, ref if f.whole else f'{base}..{ref}', '--', f.path
    ).split()
    f.history = [_describe(tree, ref, c, firsts, plans) for c in commits[:HISTORY_LIMIT]]
    f.history += (
      [f'and {len(commits) - HISTORY_LIMIT} older commits'] if len(commits) > HISTORY_LIMIT else []
    )
    f.history = f.history or ['no commit in the history changed this text']
  return sorted(uncovered)


def _column(key: Key, column: str, found: list[Finding], cant: list[CantCheck]) -> str:
  kinds = {'weakened'} if column == 'not weakened' else {column}
  if any((f.rule, f.by) == key and f.kind in kinds for f in found):
    return 'fail'
  if any((c.rule, c.by) == key and column in c.columns for c in cant):
    return "can't check"
  return 'pass'


def report(
  rules: list[Rule], found: list[Finding], cant: list[CantCheck], uncovered: list[str]
) -> str:
  lines = []
  for rule, control in _active(rules):
    key = (rule['id'], control['by'])
    cols = {
      c: _column(key, c, found, cant)
      for c in ('implemented', 'evidence', 'enforced', 'not weakened')
    }
    overall = (
      'FAIL'
      if 'fail' in cols.values()
      else "CAN'T CHECK"
      if "can't check" in cols.values()
      else 'PASS'
    )
    lines.append(
      f'{overall:<11} {key[0]} "{key[1]}": ' + ', '.join(f'{c} {v}' for c, v in cols.items())
    )
  lines += ['', f'Findings, most severe first ({len(found)}):']
  for f in found:
    subject = f'{f.rule} "{f.by}"' if f.by else f.rule or '-'
    lines += [f'FAIL {f.severity} {subject} [{f.kind}]: {f.message}', f'  reason: {f.reason}']
    lines += [f'  history: {h}' for h in f.history]
  lines += ['', f"Can't check ({len(cant)}):"]
  lines += [
    f"CAN'T CHECK {f'{c.rule} {c.by!r}' if c.rule else c.by}: why: {c.why} Settle: {c.settle}"
    for c in cant
  ]
  lines += ['', 'Not enforced yet:', *not_enforced_yet(rules)]
  lines += ['', "Files the history doesn't cover:", *(uncovered or ['none'])]
  return '\n'.join(lines) + '\n'


def run(root: Path, since: str | None, history: str) -> int:
  tree = Tree(root)
  rules = tree.yaml(RULES)['rules']
  doc = tree.read(DOC)
  base, source = pick_baseline(tree, since, history)
  doc_active = {(r['id'], c['by']) for r, c in _active(doc_catalogue(doc))}
  found, cant, passing = check_controls(tree, rules)
  proof, untested = evidence(tree, rules, doc_active)
  found += (
    proof + local_overrides(tree) + baseline_weakenings(tree, base) + doc_weakenings(tree, doc)
  )
  rate(found, rules, passing)
  uncovered = explain(tree, history, base, found)
  subject = tree.git('log', '-1', '--format=%h %s', base).strip()
  sys.stdout.write(f'Governance check. Baseline: {subject} ({source}). History: {history}.\n\n')
  sys.stdout.write(report(rules, found, [*cant, *untested, OUTSIDE], uncovered))
  return 1 if found else 0


def main(argv: list[str]) -> int:
  parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
  parser.add_argument(
    '--since',
    help=f'baseline commit; default: the last review in {REVIEWED}, else the arming commit',
  )
  parser.add_argument('--history', default='HEAD', help='ref whose history explains findings')
  args = parser.parse_args(argv)
  return run(Path(__file__).parent.parent, args.since, args.history)


if __name__ == '__main__':
  sys.exit(main(sys.argv[1:]))
