"""SBX-001 and VER-001: the stages, the gate, verify.sh's isolation, and what a gate allows."""

import json
import re
import shutil
import subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
import pytest_asyncio
import yaml
from conftest import call, say
from google.adk.runners import InMemoryRunner
from test_agent import REQUEST, Session
from test_telemetry import _metric

from app import agent
from scripts.sandbox import conformance, content, run_stages, secrets

FIXTURES = agent.REPO / 'tests/fixtures/markdown-report'
THRESHOLDS = (agent.REPO / 'governance/thresholds.yaml').read_text()
SEVERITY_GATE = yaml.safe_load(THRESHOLDS)['severity_gate']
VERIFY_SH = (agent.REPO / 'scripts/verify.sh').read_text()
# What gitleaks 8.30.1 printed, with --redact, for a file with a generated GitHub token.
LEAK = {
  'RuleID': 'github-pat',
  'StartLine': 17,
  'Match': 'REDACTED',
  'Secret': 'REDACTED',
}
HIGH = {'rule': 'r', 'severity': 'high', 'message': 'An email.', 'file': 'report.md', 'line': 3}
CRITICAL = {**HIGH, 'severity': 'critical', 'message': 'A secret.'}


# --- The stages ------------------------------------------------------------------------


@pytest.fixture
def gitleaks(monkeypatch):
  """Stands in for gitleaks: it finds the `secret` fixture's placeholder."""
  commands = []

  def run(command, **_):
    commands.append(command)
    item = Path(command[-1])
    found = '{SECRET}' in (item / 'report.md').read_text()
    leaks = [{**LEAK, 'File': str(item / 'report.md')}] if found else []
    return subprocess.CompletedProcess(command, 0, stdout=json.dumps(leaks))

  monkeypatch.setattr(secrets, 'subprocess', SimpleNamespace(run=run))
  return commands


def _intent(name):
  return json.loads((FIXTURES / name / 'intent.json').read_text())


@pytest.mark.parametrize('name', ['good', 'secret', 'pii', 'mismatch'])
def test_the_fixtures_have_only_the_required_fields(name):
  assert set(_intent(name)) == {'csv_file', 'title'}


@pytest.mark.usefixtures('gitleaks')
@pytest.mark.parametrize(
  ('stage', 'fixture', 'rules'),
  [
    (secrets, 'good', []),
    (secrets, 'secret', ['secrets/github-pat']),
    (conformance, 'good', []),
    (conformance, 'mismatch', ['conformance/title']),
    (content, 'good', []),
    (content, 'mismatch', []),
    (content, 'pii', ['content/personal-data']),
  ],
)
def test_each_stage_on_the_fixtures(stage, fixture, rules):
  findings = stage.check(FIXTURES / fixture, _intent(fixture))
  assert [f['rule'] for f in findings] == rules
  assert all(f['file'] == 'report.md' for f in findings)


def test_secrets_are_redacted_and_cannot_be_allowed_by_a_comment(gitleaks):
  secrets.check(FIXTURES / 'good', {})
  [command] = gitleaks
  assert {'--redact', '--ignore-gitleaks-allow'} < set(command)


def _item(tmp_path, report, stats=None):
  (tmp_path / 'report.md').write_text(report)
  (tmp_path / 'stats.json').write_text(json.dumps(stats))
  return tmp_path


@pytest.mark.parametrize(
  ('report', 'rules'),
  [
    ('', ['missing']),
    (' \n', ['missing']),
    ('# T\n' + 'x\n' * 199, []),
    ('# T\n' + 'x\n' * 200, ['length']),
    ('T\n', ['title']),
    ('Intro\n\n## T \n', []),
    ('# Other\n\n# T\n', ['title']),
  ],
)
def test_conformance_checks_length_and_title(tmp_path, report, rules):
  findings = conformance.check(_item(tmp_path, report), {'title': 'T'})
  assert [f['rule'] for f in findings] == [f'conformance/{rule}' for rule in rules]
  assert all(f['severity'] == 'critical' for f in findings)


def test_conformance_blocks_a_missing_report(tmp_path):
  assert [f['rule'] for f in conformance.check(tmp_path, {'title': 'T'})] == ['conformance/missing']


def test_conformance_checks_requested_columns_and_questions(tmp_path):
  item = _item(tmp_path, '# T\n\nThe unit_price rose. Which region\nsells most? North.\n')
  asked = {'title': 'T', 'columns': ['unit_price'], 'questions': ['Which region sells most?']}
  assert conformance.check(item, asked) == []
  # `unit` is only part of a word.
  asked = {'title': 'T', 'columns': ['unit'], 'questions': ['Why?']}
  assert [f['rule'] for f in conformance.check(item, asked)] == [
    'conformance/columns',
    'conformance/questions',
  ]


STATS = {'n': 1234, 'mean': 2.345, 'low': -0.5, 'half': 12.5, 'tiny': 1e-07, 's': 'due 2024-01-15'}


@pytest.mark.parametrize(
  'text',
  [
    '1234 and 1,234',
    'mean 2.345, 2.35 or 2.3',
    '-0.5 and \u22120.50',
    'half up to 13',
    '1e-07',
    '15 January 2024',
    'in Q1',
    '1. one\n2) two\n- three',
    '## 7. Seven\n### 7.1 More',
    '99 is in the title',
  ],
)
def test_a_grounded_or_unchecked_number_passes(tmp_path, text):
  assert content.check(_item(tmp_path, text, STATS), {'title': 'Top 99'}) == []


@pytest.mark.parametrize(
  'text',
  ['1235', '2.34', '0.5', '12', '50%', '- 500 rows', '## 500 rows', '_500_', '10k', '9' * 500],
)
def test_an_ungrounded_number_is_critical(tmp_path, text):
  [finding] = content.check(_item(tmp_path, text, STATS), {'title': 'T'})
  assert (finding['rule'], finding['severity']) == ('content/ungrounded-number', 'critical')
  assert text not in finding['message']


BRACKETS = pytest.mark.xfail(strict=True, reason='brackets hide a phone number')
TRAILING = pytest.mark.xfail(strict=True, reason='digits after a card number hide it')
FLOAT = pytest.mark.xfail(strict=True, reason="a numeric column's .0 hides a card number")


@pytest.mark.parametrize(
  ('text', 'kinds'),
  [
    ('Ask a.b+c@example.co.uk', ['email address']),
    ('Call +15551234567', ['phone number']),
    ('Call 555-123-4567', ['phone number']),
    ('Call 555.123.4567', ['phone number']),
    ('Card 4111 1111 1111 1111', ['card number']),
    ('Card 4111111111111111', ['card number']),
    ('Card 4111 1111 1111 1112', []),
    ('ID 5551234567', []),
    pytest.param('Call (555) 123-4567', ['phone number'], marks=BRACKETS),
    pytest.param('Call +1 (555) 123-4567', ['phone number'], marks=BRACKETS),
    pytest.param('Card 4111 1111 1111 1111 123', ['card number'], marks=TRAILING),
    pytest.param('Card 4111 1111 1111 1111 12/27', ['card number'], marks=TRAILING),
    pytest.param('Min 4111111111111111.0', ['card number'], marks=FLOAT),
    ('Mean 1234567890.0', []),
    ('Mean 2.9166666666666665 or 2.91666666666', []),
    ('On 2024-01-15', []),
  ],
)
def test_personal_data_is_high_and_never_repeated(tmp_path, text, kinds):
  # The text is its own source, so its numbers are grounded.
  findings = content.check(_item(tmp_path, text, [text]), {'title': 'T'})
  assert [f['message'].split(': ')[1] for f in findings] == [f'{kind}.' for kind in kinds]
  assert all(f['severity'] == 'high' for f in findings)
  assert all(text.split(' ', 1)[1] not in json.dumps(f) for f in findings)


# --- The gate --------------------------------------------------------------------------


def test_severity_gate_is_read_as_yaml_reads_it():
  assert run_stages.read_severity_gate(THRESHOLDS) == SEVERITY_GATE


@pytest.mark.parametrize(
  ('severities', 'gate'),
  [
    ([], 'pass'),
    (['medium', 'low'], 'pass'),
    (['high', 'low'], 'acknowledge'),
    (['high', 'critical'], 'block'),
    (['critical'], 'block'),
  ],
)
def test_the_gate_for_each_severity_mix(severities, gate):
  assert run_stages.gate(severities, SEVERITY_GATE) == gate


@pytest.mark.usefixtures('gitleaks')
@pytest.mark.parametrize(
  ('fixture', 'gate', 'counts'),
  [
    ('good', 'pass', {}),
    ('secret', 'block', {'critical': 1}),
    ('pii', 'acknowledge', {'high': 1}),
    ('mismatch', 'block', {'critical': 1}),
  ],
)
def test_run_stages_writes_the_summary_and_merged_sarif(tmp_path, fixture, gate, counts):
  shutil.copytree(FIXTURES / fixture, tmp_path / 'item')
  shutil.copy(FIXTURES / fixture / 'intent.json', tmp_path)
  (tmp_path / 'thresholds.yaml').write_text(THRESHOLDS)
  (tmp_path / 'results').mkdir()
  stages = ['secrets', 'conformance', 'content']
  run_stages.main(stages, tmp_path)
  summary = json.loads((tmp_path / 'results/verify_summary.json').read_text())
  assert summary['gate'] == gate
  assert summary['counts_by_severity'] == dict.fromkeys(SEVERITY_GATE, 0) | counts
  assert list(summary['stages']) == stages
  sarif = json.loads((tmp_path / 'results/verify.sarif').read_text())
  assert [run['tool']['driver']['name'] for run in sarif['runs']] == stages
  results = [r['properties']['severity'] for run in sarif['runs'] for r in run['results']]
  assert results == list(counts)


# --- verify.sh -------------------------------------------------------------------------


def test_the_sandbox_is_isolated():
  [block] = re.findall(r'^flags=\(\n(.*?)^\)$', VERIFY_SH, re.MULTILINE | re.DOTALL)
  flags = [line.strip() for line in block.splitlines()]
  assert {'--rm', '--network none', '--read-only', '--cap-drop ALL'} < set(flags)
  names = {flag.split()[0].split('=')[0] for flag in flags}
  assert not names & {'-t', '--tty', '-i', '--interactive', '-e', '--env', '--env-file'}
  assert not names & {'--privileged', '-v', '--volume', '-it', '-ti'}
  assert not re.search(r'docker\.sock|HOME|~|SSH', block)
  # Only the results folder is writable.
  mounts = [flag for flag in flags if flag.startswith('--mount')]
  assert [m for m in mounts if not m.endswith(',readonly"')] == [
    '--mount "type=bind,src=$item/verify,dst=/work/results"'
  ]
  assert re.findall(r'^docker run (.*)$', VERIFY_SH, re.MULTILINE) == [
    '"${flags[@]}" "$image" "${stages[@]}"'
  ]


def test_nothing_opens_a_shell_in_the_sandbox():
  # DATA-001.
  sources = [p for d in ('app', 'scripts') for p in (agent.REPO / d).rglob('*') if p.is_file()]
  assert not [p for p in sources if b'docker exec' in p.read_bytes()]


# --- run_verify, the reviewer and the run record ----------------------------------------


@pytest.fixture
def item(tmp_path, monkeypatch):
  monkeypatch.setattr(agent.plugin, 'output_root', tmp_path / 'output')
  (tmp_path / 'output/w1').mkdir(parents=True)
  return tmp_path / 'output/w1'


@pytest.fixture
def sandbox(monkeypatch, item):
  """Stands in for verify.sh. Each run takes the next result: the findings, an error to raise,
  the summary's raw text, or None for no summary."""
  results: list[object] = []

  def run(command, **_):
    assert command == [agent.REPO / 'scripts/verify.sh', item, item / 'intent.json']
    result = results.pop(0)
    if isinstance(result, Exception):
      raise result
    if isinstance(result, list):
      severities = [f['severity'] for f in result]
      summary = {
        'gate': run_stages.gate(severities, SEVERITY_GATE),
        'counts_by_severity': {s: severities.count(s) for s in SEVERITY_GATE},
        'stages': {'content': result},
      }
      result = json.dumps(summary)
    if result:
      (item / 'verify').mkdir(exist_ok=True)
      (item / 'verify/verify_summary.json').write_text(result)

  stand_in = SimpleNamespace(
    run=run,
    CalledProcessError=subprocess.CalledProcessError,
    TimeoutExpired=subprocess.TimeoutExpired,
  )
  monkeypatch.setattr(agent, 'subprocess', stand_in)
  return results


@pytest_asyncio.fixture
async def approved():
  """A session whose request is already approved."""
  runner = InMemoryRunner(app=agent.app)
  request = agent.AnalysisRequest.model_validate(REQUEST)
  state = {
    'approved_intent': REQUEST,
    'intent_sha': agent._sha(request),
    'work_item': 'w1',
    'csv_profile': STATS,
  }
  return Session(
    runner,
    await runner.session_service.create_session(app_name=runner.app_name, user_id='u', state=state),
  )


ANALYSE = call('analyst_agent', request=REQUEST, work_item='w1')
REVIEW = call('reviewer_agent', work_item='w1')
VERIFY = call('run_verify')
WRITE = call('write_report', content='# Sample report')


def _verify_responses(session):
  responses = [r for e in session.events for r in e.get_function_responses()]
  return [r.response for r in responses if r.name == 'run_verify']


@pytest.mark.asyncio
async def test_a_pass_needs_no_confirmation(fake_llm, sandbox, approved):
  sandbox.append([])
  fake_llm.script = [ANALYSE, VERIFY, say('Verified.'), say('Done.')]
  await approved.say('Go')
  assert _verify_responses(approved) == [
    {
      'status': 'success',
      'gate': 'pass',
      'counts': dict.fromkeys(SEVERITY_GATE, 0),
      'report_path': 'output/w1/verify/verify.sarif',
      'findings': [],
    }
  ]
  assert (await approved.state())['verify_gate'] == 'pass'


@pytest.mark.asyncio
@pytest.mark.parametrize(
  'failure',
  [subprocess.CalledProcessError(127, 'verify.sh'), FileNotFoundError('verify.sh'), None, '{'],
  ids=['non-zero exit', 'no script', 'no summary', 'bad summary'],
)
async def test_a_failed_sandbox_is_an_error_with_no_gate(
  fake_llm, sandbox, approved, telemetry, failure
):
  # The first run passes, so a stale gate would show.
  sandbox += [[], failure]
  fake_llm.script = [ANALYSE, VERIFY, VERIFY, say('Failed.'), say('Done.')]
  await approved.say('Go')
  assert [r['status'] for r in _verify_responses(approved)] == ['success', 'error']
  state = await approved.state()
  assert state['verify_gate'] is None
  assert state['verify_runs'] == 2
  spans = [s for s in telemetry[0].get_finished_spans() if s.name == 'execute_tool run_verify']
  assert spans[-1].attributes['failure.source'] == 'sandbox'


@pytest.mark.xfail(strict=True, reason='run_verify waits for ever on a sandbox that hangs')
def test_a_sandbox_that_hangs_is_an_error(item, monkeypatch):
  def hang(command, **options):
    raise subprocess.TimeoutExpired(command, options['timeout'])

  monkeypatch.setattr(subprocess, 'run', hang)
  state = {'work_item': item.name}
  context: Any = SimpleNamespace(state=state)
  assert agent.run_verify(context)['status'] == 'error'
  assert state['verify_gate'] is None


@pytest.mark.asyncio
async def test_every_attempt_counts_toward_the_cap(fake_llm, sandbox, approved):
  limit = 1 + yaml.safe_load(THRESHOLDS)['max_fix_iterations']
  sandbox += [[CRITICAL], None] * (limit // 2)
  fake_llm.script = [ANALYSE, *[VERIFY] * (limit + 1), say('Stopped.'), say('Done.')]
  await approved.say('Go')
  responses = _verify_responses(approved)
  assert len(responses) == limit + 1
  assert 'Stop' in responses[-1]['error']
  assert sandbox == []


def _runs(telemetry):
  points = _metric(telemetry, 'governance.verify.runs')
  return {(p.attributes['gate'], p.attributes['first_pass']): p.value for p in points}


@pytest.mark.asyncio
async def test_each_run_that_gives_a_gate_is_counted(fake_llm, sandbox, approved, telemetry):
  before = _runs(telemetry)
  sandbox += [[CRITICAL], None, []]
  fake_llm.script = [ANALYSE, *[VERIFY] * 3, say('Verified.'), say('Done.')]
  await approved.say('Go')
  after = _runs(telemetry)
  assert {k: n - before.get(k, 0) for k, n in after.items() if n != before.get(k)} == {
    ('block', True): 1,
    ('pass', False): 1,
  }


async def _ask_to_acknowledge(fake_llm, sandbox, approved):
  sandbox.append([HIGH])
  fake_llm.script = [ANALYSE, VERIFY, VERIFY]
  await approved.say('Go')
  assert (await approved.state())['pending_high'] == [HIGH]
  hint = approved.confirmation().args['toolConfirmation']['hint']
  assert 'report.md, line 3: An email.' in hint


@pytest.mark.asyncio
async def test_approved_high_findings_open_the_gate(fake_llm, sandbox, item, approved):
  await _ask_to_acknowledge(fake_llm, sandbox, approved)
  review = json.dumps({'verdict': 'accept', 'findings': ['Clear.']})
  fake_llm.script = [say('Assumed euros.'), REVIEW, say(review), say('Done.')]
  await approved.confirm()
  state = await approved.state()
  assert state['acknowledged'] is True
  assert state['pending_high'] == []
  assert state['verify_runs'] == 1
  assert state['review'] == {'verdict': 'accept', 'findings': ['Clear.']}

  record = (item / 'RUN_RECORD.md').read_text()
  sections = dict(s.split('\n\n', 1) for s in record.split('\n## ')[1:])
  assert state['intent_sha'] in sections['Approved intent']
  assert agent.plugin.sha in sections['Approved intent']
  assert '"title": "Sample report"' in sections['Approved intent']
  assert '> Assumed euros.' in sections['Assumptions and decisions']
  assert 'Gate: `acknowledge`' in sections['Verification']
  assert '1 high' in sections['Verification']
  assert '(verify/verify.sarif)' in sections['Verification']
  assert '`accept`' in sections['Review']
  assert 'Clear.' in sections['Review']
  assert 'An email.' in sections['Acknowledgements']
  assert 'An email.' in sections['Remaining risks']
  assert 'Clear.' not in sections['Remaining risks']


@pytest.mark.asyncio
async def test_rejected_high_findings_keep_the_gate_closed(fake_llm, sandbox, item, approved):
  await _ask_to_acknowledge(fake_llm, sandbox, approved)
  fake_llm.script = [say('Stopped.'), REVIEW, say('Done.')]
  responses = await approved.confirm(confirmed=False)
  assert not (await approved.state())['acknowledged']
  assert 'VER-001' in str(responses['reviewer_agent'])
  assert not (item / 'RUN_RECORD.md').exists()


@pytest.mark.xfail(strict=True, reason='an old confirmation accepts findings it never showed')
@pytest.mark.asyncio
async def test_an_old_confirmation_does_not_accept_newer_findings(fake_llm, sandbox, approved):
  await _ask_to_acknowledge(fake_llm, sandbox, approved)
  old = approved.events
  newer = {**HIGH, 'message': 'A phone number.'}
  sandbox.append([newer])
  fake_llm.script = [ANALYSE, WRITE]
  await approved.say('Change it')
  fake_llm.script = [VERIFY, VERIFY]
  await approved.confirm()
  assert 'A phone number.' in approved.confirmation().args['toolConfirmation']['hint']

  approved.events = old
  fake_llm.script = [say('Stopped.'), say('Done.')]
  responses = await approved.confirm()
  assert responses['run_verify']['status'] == 'error'
  state = await approved.state()
  assert state['acknowledged'] is False
  assert state['pending_high'] == [newer]


@pytest.mark.xfail(strict=True, reason="an empty review records the last review's verdict")
@pytest.mark.asyncio
async def test_an_empty_review_never_keeps_the_last_verdict(fake_llm, sandbox, item, approved):
  sandbox += [[], []]
  review = json.dumps({'verdict': 'accept', 'findings': ['Clear.']})
  fake_llm.script = [ANALYSE, VERIFY, say('Ok.'), REVIEW, say(review), say('Done.')]
  await approved.say('Go')
  fake_llm.script = [ANALYSE, WRITE]
  await approved.say('Change it')
  fake_llm.script = [VERIFY, say('Ok.'), REVIEW, say(''), say('Done.')]
  await approved.confirm()
  record = (item / 'RUN_RECORD.md').read_text()
  assert 'Verdict: `reject`' in record
  assert 'Clear.' not in record


@pytest.mark.asyncio
async def test_a_rejecting_review_is_a_remaining_risk(fake_llm, sandbox, item, approved):
  sandbox.append([])
  review = json.dumps({'verdict': 'reject', 'findings': ['Off topic.']})
  fake_llm.script = [ANALYSE, VERIFY, say('Ok.'), REVIEW, say(review), say('Done.')]
  await approved.say('Go')
  record = (item / 'RUN_RECORD.md').read_text()
  assert 'Off topic.' in record.split('## Remaining risks')[1]
  assert '## Acknowledgements\n\nNone.' in record


@pytest.mark.asyncio
@pytest.mark.parametrize(
  'findings', [None, [CRITICAL], [HIGH]], ids=['no gate', 'block', 'unacknowledged']
)
async def test_the_reviewer_is_refused(fake_llm, sandbox, item, approved, findings):
  verify = []
  if findings:
    sandbox.append(findings)
    verify = [ANALYSE, VERIFY, say('Stopped.')]
  fake_llm.script = [*verify, REVIEW, say('Done.')]
  responses = await approved.say('Go')
  review = agent.Review.model_validate(responses['reviewer_agent'])
  assert review.verdict == 'reject'
  assert 'VER-001' in review.findings[0]
  assert not (item / 'RUN_RECORD.md').exists()


@pytest.mark.asyncio
@pytest.mark.parametrize('findings', [[], [HIGH]], ids=['pass', 'acknowledged'])
async def test_a_write_closes_the_gate(fake_llm, sandbox, item, approved, findings):
  sandbox.append(findings)
  if findings:
    fake_llm.script = [ANALYSE, VERIFY, VERIFY]
    await approved.say('Go')
    fake_llm.script = [WRITE]
    await approved.confirm()
    assert (await approved.state())['acknowledged'] is True
  else:
    fake_llm.script = [ANALYSE, VERIFY, WRITE]
    await approved.say('Go')
  # Asking to write changes nothing.
  assert (await approved.state())['verify_gate']

  fake_llm.script = [say('Rewritten.'), REVIEW, say('Done.')]
  responses = await approved.confirm()
  assert (item / 'report.md').read_text() == '# Sample report'
  state = await approved.state()
  assert state['verify_gate'] is None
  assert state['acknowledged'] is False
  assert state['pending_high'] == []
  assert state['verify_counts'] == {}
  assert state['verify_runs'] == 1
  assert 'VER-001' in str(responses['reviewer_agent'])


@pytest.mark.asyncio
async def test_the_fix_loop_stops_at_max_fix_iterations(fake_llm, sandbox, item, approved):
  fixes = yaml.safe_load(THRESHOLDS)['max_fix_iterations']
  fake_llm.script = [ANALYSE, WRITE]
  await approved.say('Go')
  for _ in range(1 + fixes):
    sandbox.append([CRITICAL])
    fake_llm.script = [VERIFY, WRITE]
    responses = await approved.confirm()
    assert responses['run_verify']['gate'] == 'block'
  # The sandbox has no result left, so another run would fail the test.
  fake_llm.script = [VERIFY, say('Stopped.'), REVIEW, say('Done.')]
  responses = await approved.confirm()
  assert 'Stop' in responses['run_verify']['error']
  assert 'VER-001' in str(responses['reviewer_agent'])
  assert not (item / 'RUN_RECORD.md').exists()
