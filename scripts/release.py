"""Builds the release image and the agentic_infra manifest from the committed tree.

Run `.venv/bin/python -m scripts.release`, an optional owner step. It never pushes: it
ends by printing the push commands and the manifest's path, for the owner.
"""

import fnmatch
import hashlib
import re
import subprocess
import sys
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

import jsonschema  # type: ignore[import-untyped]  # no stubs without types-jsonschema, an unapproved package
import yaml

ROOT = Path(__file__).parent.parent
SCHEMA = 'schemas/agent-manifest.schema.json'
PLACEHOLDER = re.compile(r'<[^<>]*>')
# The name becomes an image repository and a file name.
NAME = re.compile(r'[a-z0-9][a-z0-9-]*')


def _run(*args: str, stdin: bytes | None = None) -> bytes:
  try:
    result = subprocess.run(args, input=stdin, capture_output=True, check=True)  # noqa: S603 - fixed commands
  except FileNotFoundError as error:
    raise SystemExit(f'release: {args[0]} is not installed') from error
  except subprocess.CalledProcessError as error:
    detail = error.stderr.decode(errors='replace').strip()
    raise SystemExit(f'release: {args[0]} {args[1]} failed: {detail}') from error
  return result.stdout


def _git(*args: str) -> str:
  return _run('git', '-C', str(ROOT), *args).decode().strip()


def _strings(value: object) -> list[str]:
  if isinstance(value, dict):
    return [s for v in value.values() for s in _strings(v)]
  if isinstance(value, list):
    return [s for v in value for s in _strings(v)]
  return [value] if isinstance(value, str) else []


def check_deployment(deployment: dict[str, Any], patterns: list[str]) -> None:
  """Refuses placeholders, a wildcard origin, and endpoints outside deployment_services."""
  if any(PLACEHOLDER.search(s) for s in _strings(deployment)):
    raise SystemExit('release: deploy/deployment.yaml still holds a <placeholder>')
  if not NAME.fullmatch(deployment['name']):
    raise SystemExit('release: name must be lowercase letters, digits and hyphens')
  if any('*' in o or o.startswith('regex:') for o in deployment['allow_origins']):
    raise SystemExit('release: allow_origins must list exact origins, with no wildcard')
  issuer = urlsplit(deployment['oidc']['issuer']).hostname or ''
  for host in (issuer, deployment['session_store']['host']):
    if not any(fnmatch.fnmatchcase(host.lower(), pattern) for pattern in patterns):
      raise SystemExit(f'DATA-001: {host} matches no pattern in deployment_services')


def validate(manifest: dict[str, Any], contract: dict[str, str]) -> None:
  """Checks the manifest against infra's schema at the pinned tag, once its hash matches."""
  path = f'repos/{contract["repo"]}/contents/{SCHEMA}?ref={contract["tag"]}'
  schema = _run('gh', 'api', '-H', 'Accept: application/vnd.github.raw+json', path)
  if hashlib.sha256(schema).hexdigest() != contract['sha256']:
    raise SystemExit(f'release: {SCHEMA} at {contract["tag"]} does not match the pinned sha256')
  loaded = yaml.safe_load(schema)  # JSON is YAML.
  validator = jsonschema.validators.validator_for(loaded)
  validator.check_schema(loaded)
  errors = [error.message for error in validator(loaded).iter_errors(manifest)]
  if errors:
    raise SystemExit('release: the manifest fails the schema:\n  ' + '\n  '.join(errors))


def main() -> None:
  if _git('status', '--porcelain', '--untracked-files=no'):
    raise SystemExit('release: commit or stash the changes to tracked files first')
  deployment = yaml.safe_load((ROOT / 'deploy/deployment.yaml').read_text())
  services = yaml.safe_load((ROOT / 'governance/allowlists/services.yaml').read_text())
  check_deployment(deployment, services.get('deployment_services', []))
  commit = _git('rev-parse', 'HEAD')
  governance_sha = _git('rev-parse', 'HEAD:governance')
  name, contract = deployment['name'], deployment['contract']
  image = f'agents/{name}:{commit[:12]}'
  manifest = {
    **{key: value for key, value in deployment.items() if key != 'contract'},
    'image': image,
    'commit': commit,
    'governance_sha': governance_sha,
    'contract': contract['tag'],
  }
  validate(manifest, contract)
  archive = _run('git', '-C', str(ROOT), 'archive', '--format=tar', 'HEAD')
  _run(
    'docker',
    'buildx',
    'build',
    '--platform',
    'linux/arm64',
    '--load',
    '--build-arg',
    f'GOVERNANCE_SHA={governance_sha}',
    '--tag',
    image,
    '-',
    stdin=archive,
  )
  out = ROOT / 'dist' / f'{name}.yaml'
  out.parent.mkdir(exist_ok=True)
  out.write_text(yaml.safe_dump(manifest, sort_keys=False))
  sys.stdout.write(
    f'Built {image} and wrote {out.relative_to(ROOT)}.\n'
    'Push it, then open the agentic_infra pull request with the manifest:\n'
    f'  docker tag {image} <shared-services ECR>/{image}\n'
    f'  docker push <shared-services ECR>/{image}\n'
  )


if __name__ == '__main__':
  main()
