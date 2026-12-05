"""DATA-001 and GOV-005: the release command, with stubbed gh and docker, and a real git."""

import hashlib
import json
import os
import tarfile
from pathlib import Path

import pytest
import yaml
from conftest import GovernedRepo

from app.governance import SEAL, governance_hash
from scripts import release

PROJECT = Path(__file__).parents[2]
SCHEMA = {
  '$schema': 'https://json-schema.org/draft/2020-12/schema',
  'type': 'object',
  'required': ['name', 'image', 'commit', 'governance_sha', 'oidc', 'allow_origins'],
}
DEPLOYMENT = {
  'name': 'dice',
  'client': 'acme',
  'sizing': 'small',
  'data_classification': 'internal',
  'oidc': {'issuer': 'https://cognito-idp.eu-west-2.amazonaws.com/pool', 'audience': 'agents'},
  'session_store': {'host': 'agents.abc.eu-west-2.rds.amazonaws.com', 'database': 'sessions'},
  'allow_origins': ['https://app.example.com'],
}
DEPLOYMENT_SERVICES = ['cognito-idp.*.amazonaws.com', '*.rds.amazonaws.com']
# Each records its arguments; docker keeps the build context it was sent.
FAKE_DOCKER = (
  '#!/bin/sh\nprintf "%s\\n" "$@" > "$RELEASE_LOG/docker.args"\ncat > "$RELEASE_LOG/context.tar"\n'
)
FAKE_GH = '#!/bin/sh\nprintf "%s\\n" "$@" > "$RELEASE_LOG/gh.args"\ncat "$RELEASE_SCHEMA"\n'


class Release:
  """A clean repo to release, with gh serving `schema` and docker recording the build."""

  def __init__(self, tmp_path, monkeypatch):
    self.repo = GovernedRepo(tmp_path / 'repo')
    self.root = self.repo.path
    self.log = tmp_path / 'log'
    self.schema = tmp_path / 'schema.json'
    bin_dir = tmp_path / 'bin'
    for folder in (self.log, bin_dir, self.root / 'app', self.root / 'deploy'):
      folder.mkdir()
    for name, script in {'docker': FAKE_DOCKER, 'gh': FAKE_GH}.items():
      (bin_dir / name).write_text(script)
      (bin_dir / name).chmod(0o755)
    (self.root / 'app/agent.py').write_text('')
    self.repo.edit_yaml('allowlists/services.yaml', deployment_services=DEPLOYMENT_SERVICES)
    self.set_schema(SCHEMA)
    self.set_deployment()
    monkeypatch.setattr(release, 'ROOT', self.root)
    monkeypatch.setenv('PATH', f'{bin_dir}{os.pathsep}{os.environ["PATH"]}')
    monkeypatch.setenv('RELEASE_LOG', str(self.log))
    monkeypatch.setenv('RELEASE_SCHEMA', str(self.schema))

  def set_schema(self, schema, pinned=None):
    """Serves `schema` from gh, pinned by its own hash unless `pinned` says otherwise."""
    self.schema.write_text(json.dumps(schema))
    self.pinned = pinned or hashlib.sha256(self.schema.read_bytes()).hexdigest()

  def set_deployment(self, **changes):
    contract = {'repo': 'example/agentic_infra', 'tag': 'manifest-v1', 'sha256': self.pinned}
    deployment = {**DEPLOYMENT, 'contract': contract, **changes}
    (self.root / 'deploy/deployment.yaml').write_text(yaml.safe_dump(deployment))
    self.repo.commit()

  def lines(self, name):
    return (self.log / name).read_text().splitlines()

  def manifest(self):
    return yaml.safe_load((self.root / 'dist/dice.yaml').read_text())

  def built(self):
    return (self.log / 'docker.args').exists()

  def head(self, ref='HEAD'):
    return release._git('rev-parse', ref)


@pytest.fixture
def rel(tmp_path, monkeypatch):
  return Release(tmp_path, monkeypatch)


def test_release_builds_from_head_and_writes_the_manifest(rel, capsys):
  (rel.root / 'app/untracked.py').write_text('')
  release.main()
  commit, sha = rel.head(), rel.head('HEAD:governance')
  image = f'agents/dice:{commit[:12]}'
  assert rel.lines('docker.args') == [
    'buildx',
    'build',
    '--platform',
    'linux/arm64',
    '--load',
    '--build-arg',
    f'GOVERNANCE_SHA={sha}',
    '--tag',
    image,
    '-',
  ]
  with tarfile.open(rel.log / 'context.tar') as archive:
    names = archive.getnames()
  assert {'app/agent.py', 'governance/rules.yaml', 'deploy/deployment.yaml'} <= set(names)
  assert 'app/untracked.py' not in names
  manifest = rel.manifest()
  assert manifest['image'] == image
  assert manifest['commit'] == commit
  assert manifest['governance_sha'] == sha
  assert manifest['contract'] == 'manifest-v1'
  assert manifest['oidc'] == DEPLOYMENT['oidc']
  assert rel.lines('gh.args')[-1] == (
    'repos/example/agentic_infra/contents/schemas/agent-manifest.schema.json?ref=manifest-v1'
  )
  out = capsys.readouterr().out
  assert f'docker push <shared-services ECR>/{image}' in out
  assert 'dist/dice.yaml' in out


def test_the_archive_with_its_seal_passes_the_image_check(rel, tmp_path):
  release.main()
  image = tmp_path / 'image'
  with tarfile.open(rel.log / 'context.tar') as archive:
    archive.extractall(image, filter='data')
  sealed = rel.lines('docker.args')[6].removeprefix('GOVERNANCE_SHA=')
  (image / SEAL).write_text(sealed + '\n')
  assert governance_hash(image) == rel.head('HEAD:governance')


def _refused(rel, match):
  with pytest.raises(SystemExit, match=match):
    release.main()
  assert not rel.built()
  assert not (rel.root / 'dist').exists()


def test_a_changed_tracked_file_is_refused(rel):
  (rel.root / 'app/agent.py').write_text('changed = True\n')
  _refused(rel, 'commit or stash')


def test_a_placeholder_is_refused(rel):
  rel.set_deployment(client='<client id from agentic_infra>')
  _refused(rel, 'placeholder')


def test_the_shipped_template_is_refused():
  deployment = yaml.safe_load((PROJECT / 'deploy/deployment.yaml').read_text())
  with pytest.raises(SystemExit, match='placeholder'):
    release.check_deployment(deployment, ['*'])


@pytest.mark.parametrize(
  'changes',
  [
    {'oidc': {'issuer': 'https://issuer.evil.example.com', 'audience': 'agents'}},
    {'session_store': {'host': 'db.evil.example.com', 'database': 'sessions'}},
    {'session_store': {'host': 'rds.amazonaws.com.evil.example.com', 'database': 's'}},
  ],
)
def test_an_endpoint_outside_deployment_services_is_refused(rel, changes):
  rel.set_deployment(**changes)
  _refused(rel, 'DATA-001')


def test_every_endpoint_is_refused_without_deployment_services(rel):
  services = rel.root / 'governance/allowlists/services.yaml'
  loaded = yaml.safe_load(services.read_text())
  del loaded['deployment_services']
  services.write_text(yaml.safe_dump(loaded))
  rel.repo.commit()
  _refused(rel, 'DATA-001')


@pytest.mark.parametrize('origin', ['*', 'https://*.example.com', 'regex:.*'])
def test_a_wildcard_origin_is_refused(rel, origin):
  rel.set_deployment(allow_origins=[origin])
  _refused(rel, 'wildcard')


@pytest.mark.parametrize('name', ['../dice', 'Dice', 'dice/x', '-dice'])
def test_an_unsafe_name_is_refused(rel, name):
  rel.set_deployment(name=name)
  _refused(rel, 'name must be')


def test_a_schema_that_does_not_match_its_pin_writes_nothing(rel):
  rel.set_schema({**SCHEMA, 'required': []}, pinned=rel.pinned)
  _refused(rel, 'does not match the pinned sha256')


def test_a_manifest_that_fails_the_schema_writes_nothing(rel):
  rel.set_schema({**SCHEMA, 'required': [*SCHEMA['required'], 'region']})
  rel.set_deployment()
  _refused(rel, "'region' is a required property")


def test_a_failing_tool_stops_the_release(rel, monkeypatch):
  monkeypatch.setenv('RELEASE_SCHEMA', str(rel.root / 'missing.json'))
  _refused(rel, 'gh api failed')
