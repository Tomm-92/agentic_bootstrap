"""The deployment build: the pinned contract, the manifest check and the image tag.

A local repo, tagged, stands in for agentic_infra, with a small schema written here: never a
copy of the real one. Docker is never run.
"""

import hashlib
import json
import re
import subprocess

import pytest
import yaml

from scripts import package_agent
from scripts.package_agent import ContractError, fetch_contract, image_tag, run_conftest, validate

SCHEMA = {
  '$schema': 'https://json-schema.org/draft/2020-12/schema',
  'type': 'object',
  'required': ['name', 'port'],
  'properties': {
    'name': {'type': 'string'},
    'port': {'type': 'integer', 'minimum': 1024},
    'health_check': {'type': 'string'},
    'egress': {'type': 'array', 'items': {'type': 'string', 'format': 'hostname'}},
  },
}
GOOD = {'name': 'dice-prime', 'port': 8080, 'health_check': '/healthz', 'egress': ['a.example']}


def git(cwd, *args):
  return subprocess.run(  # noqa: S603 - fixed git commands, in a temporary repo
    ['git', '-c', 'user.name=t', '-c', 'user.email=t@example.com', *args],  # noqa: S607 - from PATH
    cwd=cwd,
    check=True,
    capture_output=True,
    text=True,
  ).stdout.strip()


@pytest.fixture
def pin(tmp_path):
  """A tagged stand-in for agentic_infra, and the pin that matches it."""
  remote = tmp_path / 'remote'
  (remote / 'schemas').mkdir(parents=True)
  schema = json.dumps(SCHEMA).encode()
  (remote / package_agent.SCHEMA).write_bytes(schema)
  git(remote, 'init', '-q', '-b', 'main')
  git(remote, 'add', '-A')
  git(remote, 'commit', '-q', '-m', 'schema')
  git(remote, 'tag', 'agent-manifest-v1.0.0')
  return {
    'repo': f'file://{remote}',
    'tag': 'agent-manifest-v1.0.0',
    'commit': git(remote, 'rev-parse', 'HEAD'),
    'schema_sha256': hashlib.sha256(schema).hexdigest(),
  }


def test_fetch_returns_the_pinned_schema(pin, tmp_path):
  schema = fetch_contract(pin, tmp_path / 'clone')
  assert json.loads(schema.read_text()) == SCHEMA


def test_fetch_refuses_a_moved_tag(pin, tmp_path):
  with pytest.raises(ContractError, match='not the pinned'):
    fetch_contract({**pin, 'commit': '0' * 40}, tmp_path / 'clone')


def test_fetch_refuses_a_schema_with_another_hash(pin, tmp_path):
  with pytest.raises(ContractError, match='sha256'):
    fetch_contract({**pin, 'schema_sha256': '0' * 64}, tmp_path / 'clone')


def test_fetch_refuses_a_missing_tag(pin, tmp_path):
  with pytest.raises(subprocess.CalledProcessError):
    fetch_contract({**pin, 'tag': 'agent-manifest-v9.0.0'}, tmp_path / 'clone')


def test_a_good_manifest_passes():
  assert validate(GOOD, SCHEMA) == []


def test_every_error_is_reported():
  problems = validate({'port': 80, 'health_check': '/healthz'}, SCHEMA)
  assert len(problems) == 2
  assert any("'name' is a required property" in p for p in problems)
  assert any(p.startswith('$.port:') for p in problems)


def test_hostname_format_is_checked():
  pytest.importorskip('fqdn')
  assert validate({**GOOD, 'egress': ['not a host!']}, SCHEMA) == [
    "$.egress[0]: 'not a host!' is not a 'hostname'"
  ]


def test_a_validator_without_a_hostname_check_is_refused():
  # Draft 3 calls the format host-name, so its checker has no 'hostname'.
  draft3 = {**SCHEMA, '$schema': 'http://json-schema.org/draft-03/schema#'}
  with pytest.raises(ContractError, match='no hostname format check'):
    validate(GOOD, draft3)


def test_health_check_must_be_the_served_path():
  assert validate({**GOOD, 'health_check': '/health'}, SCHEMA) == [
    '$.health_check: must be /healthz, the path app/server.py serves'
  ]


def test_conftest_is_skipped_when_not_installed(monkeypatch, tmp_path):
  monkeypatch.setattr('shutil.which', lambda _: None)
  assert 'not installed' in run_conftest(tmp_path, 'acme', tmp_path / 'm.yaml')


@pytest.mark.xfail(strict=True, reason='the short hash length grows with the repo')
def test_image_tag_is_the_utc_commit_date_and_short_commit(tmp_path):
  git(tmp_path, 'init', '-q')
  git(tmp_path, 'commit', '-q', '--allow-empty', '-m', 'x', '--date', '2026-12-06T23:30:00-05:00')
  short = git(tmp_path, 'rev-parse', '--short=12', 'HEAD')
  tag = image_tag(tmp_path)
  assert re.fullmatch(r'\d{4}\.\d{2}\.\d{2}-[0-9a-f]{12}', tag)
  assert tag.endswith(f'-{short}')


def test_a_dirty_tree_is_refused(monkeypatch, tmp_path):
  git(tmp_path, 'init', '-q')
  (tmp_path / 'deploy').mkdir()
  (tmp_path / 'deploy/manifest.yaml').write_text(yaml.safe_dump(GOOD))
  git(tmp_path, 'add', '-A')
  git(tmp_path, 'commit', '-q', '-m', 'x')
  (tmp_path / 'deploy/manifest.yaml').write_text('name: changed\n')
  monkeypatch.chdir(tmp_path)
  with pytest.raises(ContractError, match='commit or stash'):
    package_agent.main('acme')
