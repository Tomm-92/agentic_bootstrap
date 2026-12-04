import pytest
from conftest import call, say
from google.adk.runners import InMemoryRunner
from google.genai import types

from app import agent

ROLL_THEN_CHECK = "Roll a 6-sided die and check if it's prime."
FINAL = 'You rolled a 2, which is prime.'


async def run(fake_llm, monkeypatch, messages):
  """Runs each message through the governed app, and returns the last turn's events."""
  monkeypatch.setattr('app.agent.secrets.randbelow', lambda _: 1)
  fake_llm.script += [
    call('roll_agent', sides=6),
    call('roll_die', sides=6),
    say('Rolled a 2.'),
    call('prime_agent', nums=[2]),
    call('check_prime', nums=[2]),
    say('2 is prime.'),
    say(FINAL),
  ]
  runner = InMemoryRunner(app=agent.app)
  session = await runner.session_service.create_session(app_name=runner.app_name, user_id='u')
  for text in messages:
    msg = types.Content(role='user', parts=[types.Part(text=text)])
    events = [
      e async for e in runner.run_async(user_id='u', session_id=session.id, new_message=msg)
    ]
  return events


@pytest.mark.asyncio
async def test_roll_then_check_prime(fake_llm, monkeypatch):
  events = await run(fake_llm, monkeypatch, [ROLL_THEN_CHECK])
  responses = {r.name: r.response for e in events for r in e.get_function_responses()}
  assert set(responses) == {'roll_agent', 'roll_die', 'prime_agent', 'check_prime'}
  assert not any('TOOL-001' in str(r) for r in responses.values())
  assert responses['check_prime'] == {'status': 'success', 'primes': [2]}
  [check] = [c for e in events for c in e.get_function_calls() if c.name == 'check_prime']
  assert check.args == {'nums': [2]}
  reply = events[-1].content
  assert reply and reply.parts
  assert reply.parts[0].text == FINAL


@pytest.mark.asyncio
async def test_sub_agents_see_only_their_input(fake_llm, monkeypatch):
  earlier = 'My secret is banana.'
  fake_llm.script = [say('Noted.')]
  await run(fake_llm, monkeypatch, [earlier, ROLL_THEN_CHECK])
  inputs = {'roll_die': '{"sides": 6}', 'check_prime': '{"nums": [2]}'}
  sub_requests = [r for r in fake_llm.requests if set(r.tools_dict) & set(inputs)]
  assert len(sub_requests) == 4
  for request in sub_requests:
    [tool] = request.tools_dict
    texts = [p.text for c in request.contents for p in c.parts or [] if p.text]
    assert texts == [inputs[tool]]
  assert not any('transfer_to_agent' in r.tools_dict for r in fake_llm.requests)


@pytest.mark.parametrize('sides', [1, 2, 6, 20])
def test_roll_die(sides):
  for _ in range(50):
    result = agent.roll_die(sides)
    assert result['status'] == 'success'
    assert 1 <= int(result['roll']) <= sides


@pytest.mark.parametrize('sides', [0, -1])
def test_roll_die_rejects_fewer_than_one_side(sides):
  assert agent.roll_die(sides)['status'] == 'error'


def test_check_prime():
  assert agent.check_prime([0, 1, 2, 4, 7, 7, 9, 11]) == {'status': 'success', 'primes': [2, 7, 11]}
