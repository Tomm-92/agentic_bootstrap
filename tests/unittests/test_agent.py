"""SPEC-001: the intent-first workflow, run through the governed app with the fake model."""

import hashlib
import json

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
