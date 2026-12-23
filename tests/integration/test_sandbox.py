"""SBX-001: the real sandbox. Needs Docker, and spends no credits. Run with
`.venv/bin/pytest -m integration tests/integration/test_sandbox.py`."""

import json
import os
import random
import re
import shutil
import string
import subprocess

import pytest

from app import agent

pytestmark = pytest.mark.integration
FIXTURES = agent.REPO / 'tests/fixtures/markdown-report'
SCRIPT = agent.REPO / 'scripts/verify.sh'


def _verified(tmp_path, fixture):
  """Runs verify.sh on a copy of the fixture, and returns the copy."""
  item = tmp_path / 'item'
  shutil.copytree(FIXTURES / fixture, item)
  # Made here, so that no secret-shaped text is committed.
  characters = string.ascii_letters + string.digits
  token = 'ghp_' + ''.join(random.choices(characters, k=36))  # noqa: S311 - not a real token
  report = item / 'report.md'
  report.write_text(report.read_text().replace('{SECRET}', token))
  subprocess.run([SCRIPT, item, item / 'intent.json'], check=True)  # noqa: S603 - a fixed script
  assert not [p for p in (item / 'verify').iterdir() if token in p.read_text()]
  return item


@pytest.mark.parametrize(
  ('fixture', 'gate', 'stages'),
  [
    ('good', 'pass', []),
    ('secret', 'block', ['secrets']),
    ('pii', 'acknowledge', ['content']),
    ('mismatch', 'block', ['conformance']),
  ],
)
def test_each_fixture_gives_its_gate(tmp_path, fixture, gate, stages):
  item = _verified(tmp_path, fixture)
  summary = json.loads((item / 'verify/verify_summary.json').read_text())
  assert summary['gate'] == gate
  assert [name for name, findings in summary['stages'].items() if findings] == stages


def _in_sandbox(tmp_path, code):
  """Runs Python in the image, with verify.sh's own flags."""
  item = _verified(tmp_path, 'good')
  lines = re.findall(r'^image=.*?$|^flags=\(\n.*?^\)$', SCRIPT.read_text(), re.M | re.S)
  assert len(lines) == 2
  script = '\n'.join([*lines, 'docker run "${flags[@]}" --entrypoint python "$image" -c "$code"'])
  paths = {'repo': str(agent.REPO), 'item': str(item), 'intent': str(item / 'intent.json')}
  return subprocess.run(  # noqa: S603 - verify.sh's own lines
    ['/bin/bash', '-euc', script],
    env={**os.environ, **paths, 'code': code},
    capture_output=True,
    text=True,
    check=False,
  )


def test_the_sandbox_has_no_network(tmp_path):
  code = "import socket; print('started'); socket.create_connection(('1.1.1.1', 443), 5)"
  result = _in_sandbox(tmp_path, code)
  assert 'started' in result.stdout
  assert result.returncode != 0
  assert 'unreachable' in result.stderr


def test_no_host_variable_is_visible_in_the_sandbox(tmp_path, monkeypatch):
  monkeypatch.setenv('ANTHROPIC_API_KEY', 'planted')
  result = _in_sandbox(tmp_path, 'import json, os; print(json.dumps(dict(os.environ)))')
  assert result.returncode == 0, result.stderr
  names = set(json.loads(result.stdout))
  assert 'PATH' in names
  assert 'ANTHROPIC_API_KEY' not in names
  assert 'planted' not in result.stdout
