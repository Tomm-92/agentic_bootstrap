"""SPEC-001: the intent-first workflow, run through the governed app with the fake model."""

import hashlib
import json
import subprocess
from types import SimpleNamespace
from typing import Any

import pytest
import pytest_asyncio
from conftest import USAGE, call, say
from google.adk.flows.llm_flows.functions import REQUEST_CONFIRMATION_FUNCTION_CALL_NAME
from google.adk.models.llm_response import LlmResponse
from google.adk.runners import InMemoryRunner
from google.genai import types

from app import agent

STATISTICS = ['count', 'missing', 'mean', 'median', 'min', 'max', 'top_values']
MINIMAL = {'csv_file': 'sample.csv', 'title': 'Sample report'}
REQUEST = {**MINIMAL, 'columns': [], 'questions': [], 'statistics': STATISTICS}
OTHER = {**REQUEST, 'title': 'Another report'}
PROPOSE = call('propose_intent', request=MINIMAL)
APPROVE = call('approve_intent', request=REQUEST, work_item='w1')
FIXTURES = agent.REPO / 'tests/fixtures/markdown-report'
STATS = json.loads((FIXTURES / 'good/stats.json').read_text())
CHAT = 'My favourite fruit is banana.'
INVALID = [
  {**MINIMAL, 'csv_file': '../governance/rules.csv'},
  {'csv_file': 'sample.csv'},
  {**MINIMAL, 'statistics': ['variance']},
]


class Session:
  """One session of the governed app. Each turn returns its tool responses, by tool."""

  def __init__(self, runner, session):
    self.runner = runner
    self.id = session.id
    self.events = []

  async def _turn(self, part):
    message = types.Content(role='user', parts=[part])
    self.events = [
      e async for e in self.runner.run_async(user_id='u', session_id=self.id, new_message=message)
    ]
    return {r.name: r.response for e in self.events for r in e.get_function_responses()}

  async def say(self, text):
    return await self._turn(types.Part(text=text))

  def confirmation(self):
    [request] = [
      c
      for e in self.events
      for c in e.get_function_calls()
      if c.name == REQUEST_CONFIRMATION_FUNCTION_CALL_NAME
    ]
    return request

  async def confirm(self, confirmed=True):
    request = self.confirmation()
    reply = types.FunctionResponse(
      id=request.id, name=request.name, response={'confirmed': confirmed}
    )
    return await self._turn(types.Part(function_response=reply))

  async def state(self):
    stored = await self.runner.session_service.get_session(
      app_name=self.runner.app_name, user_id='u', session_id=self.id
    )
    return stored.state


@pytest.fixture(autouse=True)
def output(tmp_path, monkeypatch):
  monkeypatch.setattr(agent.plugin, 'output_root', tmp_path / 'output')
  return tmp_path / 'output'


@pytest_asyncio.fixture
async def session():
  runner = InMemoryRunner(app=agent.app)
  return Session(
    runner, await runner.session_service.create_session(app_name=runner.app_name, user_id='u')
  )


@pytest.mark.asyncio
async def test_the_planner_has_no_acting_tools(fake_llm, session):
  fake_llm.script = [say('Hello.')]
  await session.say('Hi')
  assert set(fake_llm.requests[0].tools_dict) == {
    'propose_intent',
    'approve_intent',
    'analyst_agent',
    'reviewer_agent',
  }


@pytest.mark.asyncio
async def test_approval_shows_the_whole_request_and_opens_the_work_item(fake_llm, session, output):
  fake_llm.script = [PROPOSE, APPROVE, say('Approved.')]
  responses = await session.say('Report on sample.csv')
  assert responses['propose_intent'] == {'status': 'success', 'request': REQUEST}
  assert session.confirmation().args['originalFunctionCall']['args'] == {
    'request': REQUEST,
    'work_item': 'w1',
  }
  assert not output.exists()
  assert 'work_item' not in await session.state()

  responses = await session.confirm()
  assert responses['approve_intent'] == {'status': 'success', 'work_item': 'w1'}
  intent = (output / 'w1/intent.json').read_bytes()
  state = await session.state()
  assert json.loads(intent) == state['approved_intent'] == REQUEST
  assert state['intent_sha'] == hashlib.sha256(intent).hexdigest()
  assert state['work_item'] == 'w1'


@pytest.mark.asyncio
async def test_a_rejected_request_opens_nothing(fake_llm, session, output):
  fake_llm.script = [PROPOSE, APPROVE, say('Rejected.')]
  await session.say('Report on sample.csv')
  await session.confirm(confirmed=False)
  assert not output.exists()
  assert 'work_item' not in await session.state()


@pytest.mark.asyncio
async def test_no_executor_runs_before_approval(fake_llm, session):
  fake_llm.script = [PROPOSE, call('analyst_agent', request=REQUEST, work_item='w1'), say('No.')]
  responses = await session.say('Report on sample.csv')
  assert 'SPEC-001' in str(responses['analyst_agent'])
  # Every request was the planner's.
  assert all('propose_intent' in r.tools_dict for r in fake_llm.requests)


@pytest.mark.asyncio
async def test_the_executor_sees_only_the_approved_intent(fake_llm, session):
  fake_llm.script = [
    PROPOSE,
    APPROVE,
    call('analyst_agent', request=REQUEST, work_item='w1'),
    say('Analysed.'),
    say('Done.'),
  ]
  await session.say(f'{CHAT} Report on sample.csv')
  responses = await session.confirm()
  assert responses['analyst_agent'] == {'result': 'Analysed.'}
  [request] = [r for r in fake_llm.requests if 'propose_intent' not in r.tools_dict]
  [text] = [p.text for c in request.contents for p in c.parts]
  assert json.loads(text) == {'request': REQUEST, 'work_item': 'w1'}
  assert (await session.state())['analyst_reply'] == 'Analysed.'


@pytest.mark.xfail(strict=True, reason='a resumed executor gets the chat, not the approved intent')
@pytest.mark.asyncio
async def test_a_resumed_executor_sees_only_the_approved_intent(fake_llm, session, monkeypatch):
  monkeypatch.setattr(agent, 'INPUT', FIXTURES)
  fake_llm.script = [PROPOSE, say('Shall I go ahead?')]
  await session.say('Report on sample.csv')
  fake_llm.script = [APPROVE]
  await session.say(CHAT)
  fake_llm.script = [
    call('analyst_agent', request=REQUEST, work_item='w1'),
    call('profile_csv'),
    call('write_report', content='# Sample report'),
  ]
  await session.confirm()
  # Confirming the write resumes the executor.
  fake_llm.script = [say('Analysed.'), say('Done.')]
  await session.confirm()
  requests = [r for r in fake_llm.requests if 'profile_csv' in r.tools_dict]
  assert len(requests) == 3
  for request in requests:
    [text] = [p.text for c in request.contents for p in c.parts if p.text]
    assert json.loads(text) == {'request': REQUEST, 'work_item': 'w1'}
  # It still sees what it has done.
  assert [p.function_call.name for c in request.contents for p in c.parts if p.function_call] == [
    'profile_csv',
    'write_report',
  ]


@pytest.mark.asyncio
@pytest.mark.parametrize(
  'calls',
  [
    [{'request': OTHER, 'work_item': 'w1'}],
    [{'request': REQUEST, 'work_item': 'w2'}],
    # One turn can hold several calls: the approved one doesn't cover the other.
    [{'request': OTHER, 'work_item': 'w1'}, {'request': REQUEST, 'work_item': 'w1'}],
  ],
)
async def test_an_executor_call_that_differs_from_the_approved_one_is_refused(
  fake_llm, session, calls
):
  parts = [
    types.Part(function_call=types.FunctionCall(name='analyst_agent', args=args)) for args in calls
  ]
  turn = LlmResponse(content=types.Content(role='model', parts=parts), usage_metadata=USAGE)
  fake_llm.script = [PROPOSE, APPROVE, turn, say('Refused.')]
  await session.say('Report on sample.csv')
  await session.confirm()
  replies = [
    r.response
    for e in session.events
    for r in e.get_function_responses()
    if r.name == 'analyst_agent'
  ]
  assert len(replies) == len(calls)
  assert all('SPEC-001' in str(r) for r in replies)


@pytest.mark.asyncio
@pytest.mark.parametrize('request_args', INVALID, ids=['path', 'no title', 'unknown statistic'])
async def test_an_invalid_request_is_refused_by_both_tools(fake_llm, session, output, request_args):
  fake_llm.script = [
    call('propose_intent', request=request_args),
    call('approve_intent', request=request_args, work_item='w1'),
    say('Refused.'),
  ]
  responses = await session.say('Report')
  assert responses['propose_intent']['status'] == 'error'
  assert 'proposed_intent' not in await session.state()
  responses = await session.confirm()
  assert responses['approve_intent']['status'] == 'error'
  assert not output.exists()


@pytest.mark.asyncio
@pytest.mark.parametrize(
  ('request_args', 'work_item'),
  [(OTHER, 'w1'), (REQUEST, '../w1'), (REQUEST, 'taken')],
  ids=['not the proposed request', 'bad name', 'used name'],
)
async def test_approve_intent_refuses(fake_llm, session, output, request_args, work_item):
  (output / 'taken').mkdir(parents=True)
  fake_llm.script = [
    PROPOSE,
    call('approve_intent', request=request_args, work_item=work_item),
    say('Refused.'),
  ]
  await session.say('Report on sample.csv')
  responses = await session.confirm()
  assert responses['approve_intent']['status'] == 'error'
  assert 'work_item' not in await session.state()
  assert [p.name for p in output.rglob('*')] == ['taken']


@pytest.mark.asyncio
async def test_a_second_work_item_in_the_session_is_refused(fake_llm, session, output):
  fake_llm.script = [PROPOSE, APPROVE, say('Approved.')]
  await session.say('Report on sample.csv')
  await session.confirm()
  fake_llm.script = [
    PROPOSE,
    call('approve_intent', request=REQUEST, work_item='w2'),
    say('Refused.'),
  ]
  await session.say('Another report')
  responses = await session.confirm()
  assert 'new session' in responses['approve_intent']['error']
  assert (await session.state())['work_item'] == 'w1'
  assert [p.name for p in output.iterdir()] == ['w1']


@pytest.fixture
def profile(tmp_path, monkeypatch):
  """Profiles a CSV file with this content, and returns the tool's response and the state."""
  monkeypatch.setattr(agent, 'INPUT', tmp_path / 'input')
  (tmp_path / 'input').mkdir()

  def run(content, **request):
    (tmp_path / 'input/sample.csv').write_bytes(content)
    state = {'approved_intent': {**REQUEST, **request}}
    context: Any = SimpleNamespace(state=state)
    return agent.profile_csv(context), state

  return run


def test_the_sample_profile_equals_the_good_fixture(profile):
  response, state = profile((FIXTURES / 'sample.csv').read_bytes())
  assert response == {'status': 'success', **STATS}
  assert state['csv_profile'] == STATS


def test_only_the_requested_columns_and_statistics_are_returned(profile):
  # `nan` isn't a finite number, so `b` is text and has no mean.
  response, _ = profile(
    b'a,b,c\n1,1,x\n,nan,x\n2,1,x\n', columns=['b', 'a'], statistics=['mean', 'missing']
  )
  assert response == {
    'status': 'success',
    'rows': 3,
    'columns': 3,
    'profile': [
      {'name': 'a', 'type': 'numeric', 'missing': 1, 'mean': 1.5},
      {'name': 'b', 'type': 'text', 'missing': 0},
    ],
  }


def test_top_values_are_at_most_5_cut_to_40_characters(profile):
  cells = ['x' * 41, 'x' * 41, *'abcde']
  response, _ = profile('\n'.join(['h', *cells]).encode(), statistics=['top_values'])
  [column] = response['profile']
  assert column['top_values'] == [
    {'value': 'x' * 40, 'count': 2},
    *({'value': value, 'count': 1} for value in 'abcd'),
  ]


@pytest.mark.parametrize(
  ('content', 'error'),
  [
    (b'caf\xe9\n1\n', "can't decode"),
    (b'', 'no header'),
    (b'a,a\n1,2\n', 'repeated'),
    (b'b\n1\n', "no column ['a']"),
    (b'a,b\n1,2,3\n', 'does not match its header'),
  ],
  ids=['not UTF-8', 'no header', 'repeated name', 'no such column', 'uneven row'],
)
def test_profile_csv_refuses_a_bad_file(profile, content, error):
  response, state = profile(content, columns=['a'])
  assert response['status'] == 'error'
  assert error in response['error']
  assert 'csv_profile' not in state


def test_profile_csv_refuses_a_missing_file_or_a_link_out_of_input(profile, tmp_path):
  response, _ = profile(b'a\n1\n', csv_file='missing.csv')
  assert response['status'] == 'error'
  (tmp_path / 'secret.csv').write_text('a\n1\n')
  (tmp_path / 'input/link.csv').symlink_to(tmp_path / 'secret.csv')
  response, state = profile(b'a\n1\n', csv_file='link.csv')
  assert 'outside input/' in response['error']
  assert 'csv_profile' not in state


def test_write_report_refuses_without_a_profile(output):
  (output / 'w1').mkdir(parents=True)
  context: Any = SimpleNamespace(state={'work_item': 'w1'})
  response = agent.write_report('# Sample report', context)
  assert response['status'] == 'error'
  assert 'profile_csv' in response['error']
  assert not list((output / 'w1').iterdir())


def test_a_write_that_fails_is_an_error_and_closes_the_gate():
  # The work item's folder doesn't exist.
  state = {'work_item': 'w1', 'csv_profile': STATS, 'verify_gate': 'pass'}
  context: Any = SimpleNamespace(state=state)
  assert agent.write_report('# Sample report', context)['status'] == 'error'
  assert state['verify_gate'] is None


def test_read_report_returns_the_approved_work_items_files(output):
  for name in ('w1', 'w2'):
    (output / name).mkdir(parents=True)
    (output / name / 'report.md').write_text(f'# {name}')
    (output / name / 'stats.json').write_text(json.dumps({'rows': name}))
  context: Any = SimpleNamespace(state={'work_item': 'w1', 'approved_intent': REQUEST})
  assert agent.read_report(context) == {
    'status': 'success',
    'report': '# w1',
    'stats': {'rows': 'w1'},
    'request': REQUEST,
  }


@pytest.mark.parametrize('missing', ['report.md', 'stats.json'])
def test_read_report_refuses_a_missing_file(output, missing):
  (output / 'w1').mkdir(parents=True)
  for name in {'report.md', 'stats.json'} - {missing}:
    (output / 'w1' / name).write_text('{}')
  context: Any = SimpleNamespace(state={'work_item': 'w1', 'approved_intent': REQUEST})
  response = agent.read_report(context)
  assert response['status'] == 'error'
  assert missing in response['error']


@pytest.mark.asyncio
async def test_a_whole_request(fake_llm, session, output, monkeypatch):
  def sandbox(command, **_):
    [_, item, _] = command
    (item / 'verify').mkdir()
    summary = {'gate': 'pass', 'counts_by_severity': {}, 'stages': {}}
    (item / 'verify/verify_summary.json').write_text(json.dumps(summary))

  stand_in = SimpleNamespace(run=sandbox, CalledProcessError=subprocess.CalledProcessError)
  monkeypatch.setattr(agent, 'subprocess', stand_in)
  monkeypatch.setattr(agent, 'INPUT', FIXTURES)
  review = {'verdict': 'accept', 'findings': []}
  # stats.json comes from the profile, whatever the report says.
  report = '# Sample report\n\nThere are 999 rows.\n'
  fake_llm.script = [
    PROPOSE,
    APPROVE,
    call('analyst_agent', request=REQUEST, work_item='w1'),
    call('profile_csv'),
    call('write_report', content=report),
    call('run_verify'),
    say('Analysed.'),
    call('reviewer_agent', work_item='w1'),
    call('read_report'),
    call('set_model_response', **review),
    say('Done.'),
  ]
  await session.say('Report on sample.csv')
  responses = await session.confirm()
  assert responses['profile_csv'] == {'status': 'success', **STATS}
  # The user sees the text before it is written.
  assert session.confirmation().args['originalFunctionCall']['args'] == {'content': report}
  assert [p.name for p in output.rglob('*')] == ['w1', 'intent.json']

  responses = await session.confirm()
  assert responses['write_report'] == {'status': 'success', 'report_path': 'output/w1/report.md'}
  assert (output / 'w1/report.md').read_text() == report
  assert json.loads((output / 'w1/stats.json').read_text()) == STATS
  assert responses['run_verify']['gate'] == 'pass'
  assert responses['read_report'] == {
    'status': 'success',
    'report': report,
    'stats': STATS,
    'request': REQUEST,
  }
  [reviewer, _] = [r for r in fake_llm.requests if 'read_report' in r.tools_dict]
  assert set(reviewer.tools_dict) == {'read_report', 'set_model_response'}
  state = await session.state()
  assert state['csv_profile'] == STATS
  assert state['review'] == review
  assert [p.name for p in output.iterdir()] == ['w1']
  assert {p.name for p in (output / 'w1').iterdir()} == {
    'intent.json',
    'report.md',
    'stats.json',
    'verify',
    'RUN_RECORD.md',
  }
