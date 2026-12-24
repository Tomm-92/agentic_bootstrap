"""Spec 202612240818TW: commits one agent build's record to a new docs/ branch from main, and
tags its code, so that the record reaches main whether or not the agent's branch merges.

For the owner's terminal, on the agent's branch, because a session's sandbox can't add a
worktree. It never pushes. Usage:
.venv/bin/python -m scripts.archive_build <run> <kept|discarded> "<reason>"
"""

import argparse
import gzip
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from scripts import build_report

MAIN = 'refs/heads/main'
PLANS = Path('docs/execution-plans')
# DATA-001: every field an export may hold. A new one is reviewed before it is added.
FIELDS = Path(__file__).parent / 'telemetry_fields.txt'
CONTENT = ('prompt', 'prompt_text', 'response')
MAX_BYTES = 2_000_000

README = """# Build record: run `{run}`, the `{name}` agent

**Outcome: {outcome}.** {reason}

| | |
| --- | --- |
| Plan | `{plan_id}` (its documents are in `design/`) |
| Code | Tag `{tag}`, at `{commit}` |
| Governance | `{governance}` |
| Cost | {cost} |

**These documents are evidence, not live intents, specs or plans.** Links inside them point
to paths on the tagged commit.

- `report.md`: cost, phases, files, waits and failures, from `scripts/build_report.py`.
- `design/`: the agent's intent, spec, plan and handoffs. The build handoff has the lessons.
- `telemetry/`: Loki's events by UTC hour, Prometheus's samples and the run's local records.
"""
PLAN = """---
id: '{plan_id}'
rules: [SCOPE-001, EVID-001, DATA-001]
scope_paths:
  - docs/records/builds/**
---

# Plan {plan_id}: archive-{slug}

## Goal

Intent: none (records of a finished build; no behaviour changes).

Keep the record of build `{run}` on `main`, whatever happens to its agent's branch.

## Files that change

- `docs/records/builds/{run}/`: the build's record. Start with its `README.md`.

## Proof

`scripts/archive_build.py` found only known telemetry fields, no prompt or reply text, no
personal details and no secrets.

## Owner actions

- Push this branch and the tag `{tag}`, and merge the pull request.
"""


def _git(*args: str, cwd: Path | None = None) -> str:
  result = subprocess.run(['git', *args], cwd=cwd, capture_output=True, text=True, check=False)  # noqa: S603, S607 - fixed git commands
  if result.returncode:
    raise SystemExit(f'git {args[0]} failed: {result.stderr.strip()}')
  return result.stdout.strip()


def _exists(ref: str) -> bool:
  return not subprocess.run(  # noqa: S603 - fixed git command
    ['git', 'rev-parse', '-q', '--verify', ref],  # noqa: S607 - git from PATH
    capture_output=True,
    check=False,
  ).returncode


def _rows(path: Path, text: str) -> list[dict[str, str]]:
  if path.suffix == '.gz':
    return [r.get('stream') or r['metric'] for r in json.loads(text)['data']['result']]
  return [json.loads(line) for line in text.splitlines()]


def telemetry_problems(folder: Path, personal: list[str]) -> list[str]:
  """Why the telemetry can't be committed: its size, its fields or what they hold."""
  known = set(FIELDS.read_text().split())
  paths = sorted(folder.iterdir())
  found = []
  if (size := sum(p.stat().st_size for p in paths)) > MAX_BYTES:
    found.append(f'the telemetry is {size:,} bytes, over the limit of {MAX_BYTES:,}')
  for path in paths:
    raw = path.read_bytes()
    text = (gzip.decompress(raw) if path.suffix == '.gz' else raw).decode()
    if any(json.dumps(value)[1:-1].lower() in text.lower() for value in personal):
      found.append(f'{path.name} holds your git name, email address or home folder')
    rows = _rows(path, text)
    if new := sorted({key for row in rows for key in row} - known):
      found.append(f'{path.name} has fields that are not in {FIELDS.name}: {", ".join(new)}')
    if any(row.get(key, '<REDACTED>') != '<REDACTED>' for row in rows for key in CONTENT):
      found.append(f'{path.name} holds prompt or reply text')
  return found


def _secrets(folder: Path) -> list[str]:
  if not shutil.which('gitleaks'):
    return ['gitleaks is not installed: brew install gitleaks']
  command = ['gitleaks', 'dir', '--no-banner', '--redact', '--max-archive-depth', '1', str(folder)]
  result = subprocess.run(command, capture_output=True, text=True, check=False)  # noqa: S603 - fixed command
  return [f'gitleaks failed or found a secret:\n{result.stderr}'] if result.returncode else []


def collect(run: str, name: str, plan_id: str, record: Path) -> None:
  """Copies the run's exports, its later sessions' and the agent's documents to one folder."""
  telemetry, design = record / 'telemetry', record / 'design'
  telemetry.mkdir(parents=True)
  design.mkdir()
  for label, report in ((run, 'report.md'), (f'{run}-post', 'report-post.md')):
    source = build_report.TELEMETRY / label
    if not source.exists():
      continue
    shutil.copy(source / 'report.md', record / report)
    for path in source.glob('*.json.gz'):
      shutil.copy(path, telemetry)
    for path in source.glob('*.jsonl'):
      with (telemetry / path.name).open('a') as rows:
        rows.write(path.read_text())
  documents = {
    'intent.md': f'intent/{plan_id}-agent-{name}.md',
    'spec.md': f'spec/{plan_id}-agent-{name}.md',
    'plan.md': f'plan/*/{plan_id}-agent-{name}.md',
    'handoff-design.md': f'handoffs/{plan_id}-design.md',
    'handoff-build.md': f'handoffs/{plan_id}-build.md',
  }
  for target, pattern in documents.items():
    for path in PLANS.glob(pattern):
      shutil.copy(path, design / target)


def _cost(run: str) -> str:
  costs = []
  for label, when in ((run, 'in the run'), (f'{run}-post', 'afterwards')):
    events = build_report.load_events(build_report.TELEMETRY / label, label)
    if requests := [e for e in events if e['event_name'] == 'api_request']:
      costs.append(f'{build_report.cost(requests)} over {len(requests)} API requests {when}')
  return ', '.join(costs) or 'no API requests recorded'


def _commit(tree: Path, record: Path, fields: dict[str, str]) -> None:
  """Commits the record and its own completed plan in a worktree, with the git hooks on."""
  shutil.copytree(record, tree / 'docs/records/builds' / fields['run'])
  now = f'{datetime.now(UTC):%Y%m%d%H%M}'
  initials = ''.join(word[0].upper() for word in _git('config', 'user.name').split())
  fields = {**fields, 'plan_id': f'{now}{initials}'}
  plan = PLANS / 'plan/completed' / f'{fields["plan_id"]}-archive-{fields["slug"]}.md'
  (tree / plan).parent.mkdir(parents=True, exist_ok=True)
  (tree / plan).write_text(PLAN.format(**fields))
  _git('add', '-A', cwd=tree)
  trailers = f'Governance: {_git("rev-parse", f"{MAIN}:governance")}\nPlan: {fields["plan_id"]}'
  _git(
    'commit', '-q', '-m', f'Archive the build record of {fields["run"]}', '-m', trailers, cwd=tree
  )


def _agent_documents() -> tuple[str, str]:
  """The agent's name and plan ID, from the branch the owner is on."""
  agent = re.fullmatch(r'governance/agent-build-(.+)', _git('branch', '--show-current'))
  if not agent:
    raise SystemExit("Switch to the agent's governance/agent-build-<name> branch first.")
  if _git('status', '--porcelain'):
    raise SystemExit('Commit or remove your changes first. The tag holds only what is committed.')
  intents = list(PLANS.glob(f'intent/*-agent-{agent[1]}.md'))
  if len(intents) != 1:
    raise SystemExit(f'Expected one intent for {agent[1]}, and found {len(intents)}.')
  return agent[1], intents[0].name.split('-')[0]


def main(run: str, outcome: str, reason: str) -> str:
  name, plan_id = _agent_documents()
  if not (build_report.TELEMETRY / run / 'report.md').exists():
    raise SystemExit(f'No export of {run}. Run: .venv/bin/python scripts/build_report.py {run}')
  slug = re.sub(r'[^a-z0-9]+', '-', run.lower()).strip('-')
  branch, tag = f'docs/build-{slug}', f'build/{run}'
  taken = [f'refs/heads/{branch}', f'refs/tags/{tag}', f'{MAIN}:docs/records/builds/{run}']
  if found := [ref for ref in taken if _exists(ref)]:
    raise SystemExit(f'{run} is already archived, at least in part: {", ".join(found)}')
  fields = {
    'run': run,
    'slug': slug,
    'name': name,
    'outcome': outcome,
    'reason': reason,
    'plan_id': plan_id,
    'tag': tag,
    'commit': _git('rev-parse', '--short', 'HEAD'),
    'governance': _git('rev-parse', 'HEAD:governance'),
    'cost': _cost(run),
  }
  with tempfile.TemporaryDirectory() as tmp:
    record, tree = Path(tmp) / 'record', Path(tmp) / 'tree'
    collect(run, name, plan_id, record)
    (record / 'README.md').write_text(README.format(**fields))
    personal = [_git('config', 'user.name'), _git('config', 'user.email'), str(Path.home())]
    if problems := telemetry_problems(record / 'telemetry', personal) + _secrets(record):
      raise SystemExit('Nothing was committed:\n' + '\n'.join(problems))
    _git('worktree', 'add', '-q', '-b', branch, str(tree), MAIN)
    try:
      _commit(tree, record, fields)
    finally:
      _git('worktree', 'remove', '--force', str(tree))
      if _git('rev-parse', branch) == _git('rev-parse', MAIN):  # The commit failed.
        _git('branch', '-q', '-D', branch)
  _git('tag', '-a', tag, '-m', f'The {name} agent from {run}, {outcome}: {reason}')
  return (
    f'Committed the record to {branch}, and tagged the code {tag}. Push both:\n'
    f'  git push origin {branch} {tag}\n'
  )


if __name__ == '__main__':
  parser = argparse.ArgumentParser(description="Archives one agent build's record.")
  parser.add_argument('run')
  parser.add_argument('outcome', choices=['kept', 'discarded'])
  parser.add_argument('reason')
  sys.stdout.write(main(**vars(parser.parse_args())))
