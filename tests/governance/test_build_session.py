"""Spec 202612042212TW: the build-telemetry launcher turns telemetry on for one claude
process, keeps content out, shares a run label between sessions, and refuses to start
an unmeasured run by accident."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

LAUNCHER = Path(__file__).parent.parent.parent / 'scripts/build_session.sh'
EXPORTED = {
  'CLAUDE_CODE_ENABLE_TELEMETRY': '1',
  'OTEL_METRICS_EXPORTER': 'otlp',
  'OTEL_LOGS_EXPORTER': 'otlp',
  'OTEL_EXPORTER_OTLP_PROTOCOL': 'grpc',
  'OTEL_EXPORTER_OTLP_ENDPOINT': 'http://localhost:4317',
  'OTEL_EXPORTER_OTLP_METRICS_TEMPORALITY_PREFERENCE': 'cumulative',
  'OTEL_METRICS_INCLUDE_ACCOUNT_UUID': 'false',
}
CONTENT = [
  'OTEL_LOG_USER_PROMPTS',
  'OTEL_LOG_TOOL_DETAILS',
  'OTEL_LOG_TOOL_CONTENT',
  'OTEL_LOG_ASSISTANT_RESPONSES',
  'OTEL_LOG_RAW_API_BODIES',
]


@pytest.fixture
def repo(tmp_path):
  # A copy, so the launcher's run log lands in tmp_path and not in this repo.
  (tmp_path / 'scripts').mkdir()
  shutil.copy(LAUNCHER, tmp_path / 'scripts')
  bin_dir = tmp_path / 'bin'
  bin_dir.mkdir()
  (tmp_path / '.venv/bin').mkdir(parents=True)
  # Each stub logs its call, so the tests see the order: claude, sleep, then the report.
  for path, body in {
    bin_dir / 'claude': f'env >{tmp_path}/env\nprintf "%s\\n" "$@" >{tmp_path}/args\n'
    f'echo claude >>{tmp_path}/calls\nexit "${{CLAUDE_EXIT:-0}}"',
    bin_dir / 'curl': 'exit "${CURL_EXIT:-0}"',
    bin_dir / 'sleep': f'echo "sleep $*" >>{tmp_path}/calls',
    tmp_path / '.venv/bin/python': f'echo "python $*" >>{tmp_path}/calls\n'
    'exit "${REPORT_EXIT:-0}"',
  }.items():
    path.write_text(f'#!/bin/bash\n{body}\n')
    path.chmod(0o755)
  return tmp_path


def launch(repo, *args, curl_exit=0, claude_exit=0, report_exit=0):
  env = {
    **{k: v for k, v in os.environ.items() if not k.startswith('OTEL_')},
    **dict.fromkeys(CONTENT, 'true'),
    'PATH': f'{repo}/bin:{os.environ["PATH"]}',
    'CURL_EXIT': str(curl_exit),
    'CLAUDE_EXIT': str(claude_exit),
    'REPORT_EXIT': str(report_exit),
  }
  env.pop('BUILD_TELEMETRY_RUN', None)
  env.pop('CLAUDE_CODE_ENABLE_TELEMETRY', None)
  return subprocess.run(  # noqa: S603 - the launcher under test, with stub claude and curl
    [repo / 'scripts/build_session.sh', *args],
    text=True,
    capture_output=True,
    check=False,
    env=env,
  )


def claude_env(repo):
  return dict(line.split('=', 1) for line in (repo / 'env').read_text().splitlines() if '=' in line)


def runs(repo):
  log = repo / 'output/build-telemetry/runs.jsonl'
  return [json.loads(line) for line in log.read_text().splitlines()]


def test_it_exports_telemetry_and_keeps_content_out(repo):
  assert launch(repo, 'design').returncode == 0
  env = claude_env(repo)
  assert {k: env.get(k) for k in EXPORTED} == EXPORTED
  run = env['BUILD_TELEMETRY_RUN']
  assert re.fullmatch(r'run-\d{12}', run)
  assert env['OTEL_RESOURCE_ATTRIBUTES'] == f'build.run={run},build.session=design'
  assert not [k for k in CONTENT if k in env]


def test_a_build_session_reuses_the_design_sessions_run(repo):
  launch(repo, 'design', 'baseline')
  launch(repo, 'build')
  assert claude_env(repo)['OTEL_RESOURCE_ATTRIBUTES'] == 'build.run=baseline,build.session=build'
  assert [(r['run'], r['session']) for r in runs(repo)] == [
    ('baseline', 'design'),
    ('baseline', 'build'),
  ]


def test_a_design_session_starts_a_new_run(repo):
  launch(repo, 'design', 'baseline')
  launch(repo, 'design')
  assert claude_env(repo)['BUILD_TELEMETRY_RUN'] != 'baseline'


def test_claude_gets_the_remaining_arguments(repo):
  launch(repo, 'build', 'r1', '--model', 'x')
  assert (repo / 'args').read_text().split() == ['--model', 'x']
  launch(repo, 'build', '--resume')
  assert (repo / 'args').read_text().split() == ['--resume']
  assert claude_env(repo)['BUILD_TELEMETRY_RUN'] == 'r1'


def test_it_refuses_when_the_collector_is_down(repo):
  result = launch(repo, 'build', curl_exit=7)
  assert result.returncode != 0
  assert 'docker compose -f observability/compose.yaml up -d' in result.stderr
  assert not (repo / 'env').exists()


def test_no_collector_runs_unmeasured(repo):
  assert launch(repo, 'build', '--no-collector', '--resume', curl_exit=7).returncode == 0
  env = claude_env(repo)
  assert env['BUILD_TELEMETRY_RUN'] == 'none'
  assert not [k for k in env if k.startswith('OTEL_') or k == 'CLAUDE_CODE_ENABLE_TELEMETRY']
  assert (repo / 'args').read_text().split() == ['--resume']
  assert not (repo / 'output').exists()


def calls(repo):
  return (repo / 'calls').read_text().splitlines()


@pytest.mark.parametrize('claude_exit', [0, 3])
def test_a_measured_exit_writes_the_report_and_keeps_claudes_status(repo, claude_exit):
  result = launch(repo, 'build', 'r1', claude_exit=claude_exit)
  assert result.returncode == claude_exit
  assert calls(repo) == ['claude', 'sleep 10', 'python scripts/build_report.py r1']


def test_a_failed_report_says_how_to_rerun_it(repo):
  result = launch(repo, 'design', 'r1', report_exit=1)
  assert result.returncode == 0
  assert 'run: .venv/bin/python scripts/build_report.py r1' in result.stderr


def test_an_unmeasured_exit_writes_no_report(repo):
  assert launch(repo, 'build', '--no-collector', claude_exit=3).returncode == 3
  assert calls(repo) == ['claude']


def test_each_start_and_exit_names_the_runs_with_no_record_on_main(repo):
  for name in ('kept', 'lost', 'lost-post'):
    exported = repo / 'output/build-telemetry' / name
    exported.mkdir(parents=True)
    (exported / 'report.md').touch()
  record = repo / 'docs/records/builds/kept/README.md'
  record.parent.mkdir(parents=True)
  record.touch()
  for command in (
    ['init', '-q', '-b', 'main'],
    ['add', 'docs'],
    ['-c', 'user.name=t', '-c', 'user.email=t@example.com', 'commit', '-q', '-m', 'm'],
  ):
    subprocess.run(['git', *command], cwd=repo, check=True)  # noqa: S603, S607 - fixed git commands in a temporary repo
  archive = '-m scripts.archive_build'
  measured = launch(repo, 'build', 'r1').stderr
  assert re.findall(f'{archive} (\\S+)', measured) == ['lost', 'lost']
  unmeasured = launch(repo, 'build', '--no-collector').stderr
  assert re.findall(f'{archive} (\\S+)', unmeasured) == ['lost']


@pytest.mark.parametrize('args', [(), ('deploy',)])
def test_it_needs_a_session_kind(repo, args):
  result = launch(repo, *args)
  assert result.returncode == 2
  assert 'usage:' in result.stderr
