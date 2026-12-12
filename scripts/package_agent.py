"""Packages the product agent for agentic_infra (docs/bootstrap-implementation/agent_deployment.md).

Fetches the contract pinned in deploy/infra-contract.yaml, checks deploy/manifest.yaml against
it, writes build/<name>.yaml and builds the linux/arm64 image from HEAD. It never pushes.
The owner runs it outside the session sandbox, which blocks SSH and Docker.

Usage: .venv/bin/python scripts/package_agent.py <client>
"""

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

import yaml
from jsonschema.validators import validator_for

PIN = Path('deploy/infra-contract.yaml')
MANIFEST = Path('deploy/manifest.yaml')
SCHEMA = 'schemas/agent-manifest.schema.json'
HEALTH_CHECK = '/healthz'  # The one unauthenticated path app/server.py serves.


class ContractError(Exception):
  """The pinned contract can't be trusted, or the manifest breaks it."""


def _run(*args: str, cwd: Path | None = None, env: dict[str, str] | None = None) -> str:
  result = subprocess.run(args, cwd=cwd, env=env, capture_output=True, text=True, check=True)  # noqa: S603 - fixed commands
  return result.stdout.strip()


def fetch_contract(pin: dict[str, str], dest: Path) -> Path:
  """Clones the pinned tag into `dest`, and returns its schema once commit and sha256 match."""
  _run('git', 'clone', '-q', '--depth', '1', '--branch', pin['tag'], pin['repo'], str(dest))
  commit = _run('git', 'rev-parse', 'HEAD', cwd=dest)
  if commit != pin['commit']:
    raise ContractError(f'{pin["tag"]} is at {commit}, not the pinned {pin["commit"]}')
  schema = dest / SCHEMA
  digest = hashlib.sha256(schema.read_bytes()).hexdigest()
  if digest != pin['schema_sha256']:
    raise ContractError(f'{SCHEMA} has sha256 {digest}, not the pinned {pin["schema_sha256"]}')
  return schema


def validate(manifest: dict[str, Any], schema: dict[str, Any]) -> list[str]:
  """Returns every way the manifest breaks the schema, format checks included."""
  cls = validator_for(schema)
  # Without fqdn, jsonschema skips the hostname check on egress silently.
  if 'hostname' not in cls.FORMAT_CHECKER.checkers:
    raise ContractError(f'{cls.__name__} has no hostname format check: install fqdn')
  validator = cls(schema, format_checker=cls.FORMAT_CHECKER)
  problems = [f'{error.json_path}: {error.message}' for error in validator.iter_errors(manifest)]
  if manifest.get('health_check') != HEALTH_CHECK:
    problems.append(f'$.health_check: must be {HEALTH_CHECK}, the path app/server.py serves')
  return problems


def run_conftest(contract: Path, client: str, manifest: Path) -> str:
  """Runs the tag's policy/agent.rego on the manifest, and returns what it skipped."""
  if shutil.which('conftest') is None:
    return 'conftest is not installed: policy/agent.rego was not checked'
  client_yaml = contract / 'clients' / client / 'client.yaml'
  data = ['--data', str(client_yaml)] if client_yaml.is_file() else []
  result = subprocess.run(  # noqa: S603 - fixed command
    ['conftest', 'test', '--policy', str(contract / 'policy'), *data, str(manifest)],  # noqa: S607 - from PATH
    capture_output=True,
    text=True,
    check=False,
  )
  if result.returncode:
    raise ContractError(f'conftest refused {manifest}:\n{result.stdout}{result.stderr}')
  return '' if data else f'clients/{client}/client.yaml is not at the tag: client checks skipped'


def image_tag(repo: Path) -> str:
  """<YYYY.MM.DD>-<12-char commit> from HEAD's UTC commit date: one commit, one tag."""
  log = ('git', 'log', '-1', '--abbrev=12', '--date=format-local:%Y.%m.%d', '--format=%cd-%h')
  return _run(*log, cwd=repo, env={**os.environ, 'TZ': 'UTC0'})


def main(client: str) -> str:
  # ECR tags are immutable, so a tag must always name exactly what HEAD holds.
  if _run('git', 'status', '--porcelain', '--untracked-files=no'):
    raise ContractError('commit or stash your changes first: the image is built from HEAD')
  tag = image_tag(Path())
  manifest = {**yaml.safe_load(MANIFEST.read_text()), 'image_tag': tag}
  out = Path('build') / f'{manifest["name"]}.yaml'
  out.parent.mkdir(exist_ok=True)
  out.write_text(yaml.safe_dump(manifest, sort_keys=False))
  pin = yaml.safe_load(PIN.read_text())
  with tempfile.TemporaryDirectory() as temp:
    contract = Path(temp) / 'agentic_infra'
    problems = validate(manifest, json.loads(fetch_contract(pin, contract).read_text()))
    if problems:
      raise ContractError(f'{out} breaks {pin["tag"]}:\n' + '\n'.join(problems))
    skipped = run_conftest(contract, client, out)
  image = f'agents/{manifest["image"]}:{tag}'
  # git archive holds only committed files, so .env, untracked files and .git stay out.
  # Closes the pipe and waits for git even when the docker build fails.
  with subprocess.Popen(['git', 'archive', 'HEAD'], stdout=subprocess.PIPE) as archive:  # noqa: S607 - from PATH
    subprocess.run(  # noqa: S603 - fixed command
      [  # noqa: S607 - from PATH
        'docker',
        'buildx',
        'build',
        '--platform',
        'linux/arm64',
        '--build-arg',
        f'GOVERNANCE_SHA={_run("git", "rev-parse", "HEAD:governance")}',
        '--build-arg',
        f'PORT={manifest["port"]}',
        '-t',
        image,
        '--load',
        '-',
      ],
      stdin=archive.stdout,
      check=True,
    )
  if archive.returncode:
    raise ContractError('git archive HEAD failed')
  return f'IMAGE={manifest["image"]}\nTAG={tag}\nMANIFEST={out}\n{skipped}'.rstrip()


if __name__ == '__main__':
  parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
  parser.add_argument('client', help='the agentic_infra client, as in clients/<client>/')
  try:
    sys.stdout.write(main(parser.parse_args().client) + '\n')
  except ContractError as error:
    sys.exit(f'package_agent: {error}')
  except subprocess.CalledProcessError as error:
    sys.exit(f'package_agent: {" ".join(error.cmd)} failed\n{error.stderr or ""}')
