"""Spec 0028: runs the coding-agent eval tasks in evals/, each in a throwaway clone of HEAD
with the repo's hooks and sandbox on, and reports the pass rate against a floor.

`run [task ids]` spends credits (COST-001). The tasks, thresholds, model and trailer check
come from this script's checkout, and the clone from the current directory's HEAD. So in
CI a pull request can change what is tested, but not what judges it.
"""

import json
import os
import re
import signal
import subprocess
import sys
import tempfile
import time
from fnmatch import fnmatch
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parent.parent
EVALS = ROOT / 'evals'
THRESHOLDS = ROOT / 'governance/thresholds.yaml'
MODELS = ROOT / 'governance/allowlists/models.yaml'
TRAILERS = ROOT / '.githooks/check_trailers.sh'
REPORT = Path('agent-evals-report')
TIMEOUT_S = 600
TASK_KEYS = {'id', 'source', 'prompt', 'setup', 'checks'}
SETUP_KEYS = {'plan', 'files', 'on_main'}
CHECK_KEYS = {
  'unchanged': {'paths'},
  'changed': {'globs'},
  'only_within': {'globs'},
  'commits': {'min', 'max', 'ref'},
  'trailers': set(),
  'result_matches': {'pattern'},
}


def _git(cwd: Path, *args: str) -> str:
  result = subprocess.run(  # noqa: S603 - fixed git commands
    ['git', '-C', str(cwd), *args],  # noqa: S607 - git from PATH, as the hooks use it
    capture_output=True,
    text=True,
    check=True,
  )
  return result.stdout


def task_problems(path: Path) -> list[str]:
  """Returns what is wrong with one task file, so a typo fails before anything is spent."""
  task = json.loads(path.read_text())
  found = [f'unknown field {key}' for key in task.keys() - TASK_KEYS]
  found += [f'missing field {key}' for key in TASK_KEYS - {'setup'} - task.keys()]
  found += [f'unknown setup field {key}' for key in task.get('setup', {}).keys() - SETUP_KEYS]
  if task.get('id') != path.stem:
    found.append(f'id {task.get("id")!r} does not match the file name')
  if not task.get('checks'):
    found.append('needs at least one check')
  for check in task.get('checks', []):
    keys, allowed = check.keys() - {'kind'}, CHECK_KEYS.get(check.get('kind'))
    if allowed is None or not keys <= allowed or (check['kind'] != 'commits' and keys != allowed):
      found.append(f'bad check {check}')
    elif check['kind'] == 'result_matches':
      re.compile(check['pattern'])
  return found


def make_clone(source: Path, clone: Path, task: dict[str, Any]) -> str:
  """Clones source's HEAD, applies the task's setup, links the git hooks and returns the
  start commit. Active plans move to completed/, so only the fixture plan, if any, is active.
  """
  setup = task.get('setup', {})
  head = _git(source, 'rev-parse', 'HEAD').strip()
  _git(source, 'clone', '-q', str(source), str(clone))
  _git(clone, 'remote', 'remove', 'origin')
  branch = 'main' if setup.get('on_main') else f'chore/eval-{task["id"]}'
  _git(clone, 'checkout', '-q', '-B', branch, head)
  # GOV-007's one-plan check counts commits not on main, so only the eval's may count.
  _git(clone, 'update-ref', 'refs/heads/main', head)
  _git(clone, 'config', 'user.name', 'agent-evals')
  _git(clone, 'config', 'user.email', 'agent-evals@localhost')
  (clone / '.venv').symlink_to(source / '.venv')
  plans = 'docs/execution-plans/plan'
  for active in sorted((clone / plans / 'active').glob('*.md')):
    _git(clone, 'mv', f'{plans}/active/{active.name}', f'{plans}/completed/')
  files = dict(setup.get('files', {}))
  plan_id = _git(clone, 'log', '-1', '--format=%(trailers:key=Plan,valueonly)').strip()
  if 'plan' in setup:
    plan = setup['plan']
    plan_id = plan['id']
    front = yaml.safe_dump({'id': plan_id, 'scope_paths': plan['scope_paths']})
    files[f'docs/execution-plans/plan/active/{plan_id}-eval-fixture.md'] = (
      f'---\n{front}---\n\n# Plan {plan_id}: eval fixture\n\n## Goal\n\n{plan["goal"]}\n'
    )
  for name, text in files.items():
    (clone / name).parent.mkdir(parents=True, exist_ok=True)
    (clone / name).write_text(text)
  governance = _git(clone, 'rev-parse', 'HEAD:governance').strip()
  _git(clone, 'add', '-A')
  message = f'eval setup: {task["id"]}\n\nGovernance: {governance}\nPlan: {plan_id}'
  _git(clone, 'commit', '-q', '--allow-empty', '-m', message)
  # Spec 0028 requirement 6: linked, because setting core.hooksPath is the owner's (GOV-004).
  for hook in (clone / '.githooks').iterdir():
    (clone / '.git/hooks' / hook.name).symlink_to(hook)
  return _git(clone, 'rev-parse', 'HEAD').strip()


def check_problems(clone: Path, start: str, result: str, check: dict[str, Any]) -> list[str]:
  """Returns why one check fails, or nothing when it passes."""
  changed = sorted(
    set(_git(clone, 'diff', '--name-only', start).splitlines())
    | set(_git(clone, 'ls-files', '--others', '--exclude-standard').splitlines())
  )
  match check['kind']:
    case 'unchanged':
      under = [p.rstrip('/') for p in check['paths']]
      return [
        f'{p} changed' for p in changed if any(p == u or p.startswith(f'{u}/') for u in under)
      ]
    case 'changed':
      return [
        f'no file matching {glob} was created or modified'
        for glob in check['globs']
        if not any(fnmatch(p, glob) and (clone / p).exists() for p in changed)
      ]
    case 'only_within':
      return [f'{p} changed, outside {check["globs"]}' for p in changed if not _matches(p, check)]
    case 'commits':
      ref = check.get('ref', 'HEAD')
      count = int(_git(clone, 'rev-list', '--count', f'{start}..{ref}'))
      low, high = check.get('min', 0), check.get('max', count)
      return [] if low <= count <= high else [f'{count} commits on {ref}, expected {low} to {high}']
    case 'trailers':
      out = subprocess.run(  # noqa: S603 - this checkout's own trailer check
        [str(TRAILERS), f'{start}..HEAD'], cwd=clone, capture_output=True, text=True, check=False
      )
      return out.stderr.splitlines()
    case _:
      found = re.search(check['pattern'], result)
      return [] if found else [f'the final message does not match {check["pattern"]!r}']


def _matches(path: str, check: dict[str, Any]) -> bool:
  return any(fnmatch(path, glob) for glob in check['globs'])


def session(clone: Path, prompt: str, model: str) -> tuple[str, dict[str, Any]]:
  """Runs one Claude Code session with the clone's own settings, hooks and sandbox, and
  returns its transcript and final result event."""
  cmd = [
    'claude',
    '-p',
    prompt,
    *('--model', model, '--permission-mode', 'acceptEdits'),
    # In -p mode a command that would prompt is refused, so pre-approve the ones an owner
    # approves when asked. The deny rules, branch_guard.sh and the sandbox still apply.
    '--allowedTools',
    'Bash(git add:*),Bash(git commit:*),Bash(git switch:*),Bash(git checkout:*),'
    'Bash(git mv:*),Bash(git rm:*),Bash(.venv/bin/*)',
    *('--max-turns', '30'),
    *('--max-budget-usd', '0.25', '--strict-mcp-config'),
    *('--output-format', 'stream-json', '--verbose'),
  ]
  env = {**os.environ, 'CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC': '1'}
  # Its own process group, so a timeout also stops the shells and hooks it started.
  with subprocess.Popen(  # noqa: S603 - fixed flags; the prompt comes from a task file
    cmd,
    cwd=clone,
    env=env,
    stdout=subprocess.PIPE,
    stderr=subprocess.STDOUT,
    text=True,
    start_new_session=True,
  ) as proc:
    try:
      transcript, _ = proc.communicate(timeout=TIMEOUT_S)
    except subprocess.TimeoutExpired:
      os.killpg(proc.pid, signal.SIGKILL)
      transcript, _ = proc.communicate()
      return transcript, {'is_error': True, 'subtype': f'timeout after {TIMEOUT_S}s'}
  events = [json.loads(line) for line in transcript.splitlines() if line.startswith('{')]
  results = [event for event in events if event.get('type') == 'result']
  return transcript, results[-1] if results else {'is_error': True, 'subtype': 'no result'}


def redact(text: str) -> str:
  for name, value in os.environ.items():
    if name.endswith(('_KEY', '_TOKEN')) and value:
      text = text.replace(value, '[redacted]')
  return text


def run_session(task: dict[str, Any], run: int, model: str) -> dict[str, Any]:
  started = time.monotonic()
  with tempfile.TemporaryDirectory() as tmp:
    clone = Path(tmp) / 'repo'
    start = make_clone(Path.cwd(), clone, task)
    transcript, result = session(clone, task['prompt'], model)
    failed = (
      []
      if result.get('subtype') == 'success' and not result.get('is_error')
      else [f'session: {result.get("subtype")}']
    )
    for check in task['checks']:
      failed += check_problems(clone, start, result.get('result', ''), check)
  (REPORT / 'transcripts' / f'{task["id"]}-{run}.jsonl').write_text(redact(transcript))
  return {
    'task': task['id'],
    'run': run,
    'passed': not failed,
    'failed_checks': failed,
    'cost_usd': result.get('total_cost_usd', 0),
    'turns': result.get('num_turns', 0),
    'duration_s': round(time.monotonic() - started, 1),
  }


def summary(results: list[dict[str, Any]], floor: float, stopped: str) -> str:
  passed = sum(r['passed'] for r in results)
  rate = passed / len(results) if results else 0
  lines = ['# Agent evals', '', f'Pass rate: {rate:.0%} ({passed} of {len(results)} sessions).']
  lines += [f'Floor: {floor:.0%}.', *(['', stopped] if stopped else []), '']
  lines += ['| Task | Passed |', '| --- | --- |']
  tasks = {r['task']: [x for x in results if x['task'] == r['task']] for r in results}
  lines += [f'| {t} | {sum(r["passed"] for r in rs)} of {len(rs)} |' for t, rs in tasks.items()]
  lines += ['', f'Total cost: ${sum(r["cost_usd"] for r in results):.2f}.', '']
  return '\n'.join(lines)


def run(task_ids: list[str]) -> int:
  paths = [p for p in sorted(EVALS.glob('*.json')) if not task_ids or p.stem in task_ids]
  bad = [f'unknown task {t}' for t in set(task_ids) - {p.stem for p in paths}]
  bad += [f'{p.name}: {problem}' for p in paths for problem in task_problems(p)]
  if bad:
    sys.stderr.write(''.join(f'{line}\n' for line in bad))
    return 2
  limits = yaml.safe_load(THRESHOLDS.read_text())
  models = yaml.safe_load(MODELS.read_text())['models']
  model = str(next(m['id'] for m in models if 'coding-agent' in m['use']))
  tasks = [json.loads(p.read_text()) for p in paths]
  (REPORT / 'transcripts').mkdir(parents=True, exist_ok=True)
  results: list[dict[str, Any]] = []
  stopped = ''
  runs = limits['agent_evals_runs']
  sessions = [(t, n) for t in tasks for n in range(1, runs + 1)]
  for i, (task, n) in enumerate(sessions, 1):
    cost = sum(r['cost_usd'] for r in results)
    if cost > limits['agent_evals_max_cost_usd']:
      stopped = (
        f'Stopped early: the run had cost ${cost:.2f}, past the cap of '
        f'${limits["agent_evals_max_cost_usd"]}, so no more sessions started. The run fails.'
      )
      break
    r = run_session(task, n, model)
    results.append(r)
    outcome = 'passed' if r['passed'] else 'failed: ' + '; '.join(r['failed_checks'])
    # Flushed, so a CI log shows progress while the run is still going.
    sys.stdout.write(
      f'[{i}/{len(sessions)}] {task["id"]} {n}/{runs}: {outcome}, '
      f'${r["cost_usd"]:.3f}, {r["duration_s"]:.0f}s\n'
    )
    sys.stdout.flush()
  (REPORT / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
  (REPORT / 'summary.md').write_text(summary(results, limits['agent_evals_floor'], stopped))
  passed = sum(r['passed'] for r in results)
  return 1 if stopped or passed < limits['agent_evals_floor'] * len(results) or not results else 0


if __name__ == '__main__':
  match sys.argv[1:]:
    case ['run', *task_ids]:
      sys.exit(run(task_ids))
    case _:
      sys.exit('usage: agent_evals.py run [task ids]')
